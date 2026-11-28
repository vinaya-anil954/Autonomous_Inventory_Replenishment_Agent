import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.agent_run import AgentRun, RunStatus, TriggerType, RunScope
from app.models.product import Product
from app.models.sku_master import SKUMaster
from app.models.inventory import Inventory
from app.models.demand_trend import DemandTrend
from app.models.supplier import Supplier
from app.models.replenishment_notification import (
    ReplenishmentNotification,
    NotificationStatus,
)
from app.schemas.agent import AgentRunCreateRequest
from app.integrations import rag_client
from app.services import rationale_generator
from app.services import policy_rules  # NEW — reads policy text, extracts safe-stock rules
from app.database import SessionLocal

logger = logging.getLogger("app.services.agent_service")


# Fixed constant for now — how many days ahead a "review cycle" covers.
# Not stored in the DB; revisit if the team decides this should be configurable.
REVIEW_CYCLE_DAYS = 7


# ---------------------------------------------------------------------
# Pure calculation helpers — no database access, easy to unit test.
# These are the actual formulas from steps 4, 5, 6, and 7 of the loop.
# ---------------------------------------------------------------------

def resolve_effective_safe_stock(
    system_safe_stock: float | None,
    company_override_safe_stock: float | None,
    override_active: bool,
) -> float | None:
    """
    Step 4a: pick between the two existing DB values.
    - If a company override is active, use that.
    - Otherwise, use the system-calculated value (from Member 3's job).
    """
    if override_active and company_override_safe_stock is not None:
        return company_override_safe_stock
    return system_safe_stock


def apply_policy_minimum(
    effective_safe_stock: float | None,
    policy_minimum: float | None,
) -> int | None:
    """
    Step 4b: NEW — apply any policy-derived minimum on top of the
    override/system value from step 4a.

    Company policy documents can say things like "never let electronics
    safe stock fall below 50 units." If Member 5's RAG retrieval found a
    relevant policy AND we successfully extracted a minimum number from
    it (see policy_rules.py), the final effective safe stock should never
    go below that minimum — even if the override/system value is lower.

    If no policy minimum was found, this just returns the original value
    unchanged, so nothing breaks when there's no relevant policy.

    Always returns a whole number (or None) — effective_safe_stock feeds
    directly into an Integer database column (ReplenishmentNotification),
    so we round here rather than risk inserting a float like 80.0.
    """
    if policy_minimum is None or effective_safe_stock is None:
        return round(effective_safe_stock) if effective_safe_stock is not None else None
    return round(max(effective_safe_stock, policy_minimum))


def calculate_projected_stock(
    current_stock: float,
    avg_daily_demand: float,
    lead_time_days: int,
) -> float:
    """Step 5: projectedStock = currentStock - (avgDailyDemand * leadTimeDays)"""
    return current_stock - (avg_daily_demand * lead_time_days)


def is_stockout_risk(projected_stock: float, effective_safe_stock: float) -> bool:
    """Step 6: STOCKOUT_RISK if projectedStock <= effectiveSafeStock"""
    return projected_stock <= effective_safe_stock


def calculate_recommended_qty(
    avg_daily_demand: float,
    lead_time_days: int,
    review_cycle_days: int,
    effective_safe_stock: float,
    current_stock: float,
) -> int:
    """
    Step 7: recommendedQty = (avgDailyDemand * (leadTime + reviewCycle))
                              + safeStock - currentStock
    Never returns a negative quantity.
    """
    raw_qty = (
        avg_daily_demand * (lead_time_days + review_cycle_days)
        + effective_safe_stock
        - current_stock
    )
    return max(0, round(raw_qty))


# ---------------------------------------------------------------------
# Run lifecycle — used directly by the router
# ---------------------------------------------------------------------

def create_run_record(
    db: Session,
    request: AgentRunCreateRequest,
    triggered_by: uuid.UUID | None,
) -> AgentRun:
    """
    Create the agent_run row immediately, status=RUNNING.
    This is the fast, synchronous part — called before the 202 response.
    """
    trigger_type = TriggerType.MANUAL if triggered_by else TriggerType.SCHEDULED

    logger.info(f"Creating new agent run. scope={request.scope}, trigger_type={trigger_type}")

    new_run = AgentRun(
        scope=request.scope,
        triggered_by=triggered_by,
        trigger_type=trigger_type,
        status=RunStatus.RUNNING,
        started_at=datetime.now(timezone.utc),
    )

    db.add(new_run)
    db.commit()
    db.refresh(new_run)

    logger.info(f"Agent run created with run_id={new_run.run_id}")

    return new_run


def get_run_by_id(db: Session, run_id: uuid.UUID) -> AgentRun | None:
    """Simple lookup used by GET /agent/run/{run_id}."""
    logger.info(f"Fetching agent run report for run_id={run_id}")
    return db.query(AgentRun).filter(AgentRun.run_id == run_id).first()


# ---------------------------------------------------------------------
# Scope resolution — figures out which SKUs to scan
# ---------------------------------------------------------------------

def _resolve_skus_for_scope(db: Session, request: AgentRunCreateRequest) -> list[SKUMaster]:
    """
    Translate the requested scope (ALL / CATEGORY / PRODUCT) into an
    actual list of SKUMaster rows to scan.

    NOTE: scope=PRODUCT filters by product_id, then expands to every
    SKU under that product (a product can have multiple SKUs).
    """
    query = db.query(SKUMaster).join(Product, SKUMaster.product_id == Product.product_id)

    if request.scope == RunScope.CATEGORY:
        query = query.filter(Product.category == request.category)
    elif request.scope == RunScope.PRODUCT:
        query = query.filter(Product.product_id == request.product_id)
    # RunScope.ALL -> no extra filter, scan everything

    skus = query.all()
    logger.info(f"Resolved scope={request.scope} to {len(skus)} SKU(s) to scan")
    return skus


# ---------------------------------------------------------------------
# The 8-step decision loop — runs once per SKU
# ---------------------------------------------------------------------

def _evaluate_sku(db: Session, sku: SKUMaster, run_id: uuid.UUID) -> dict:
    """
    Runs the decision loop for a single SKU.
    Returns a small result dict so the caller can tally counts and errors.

    Possible outcomes:
      {"status": "healthy"}
      {"status": "risk_flagged"}
      {"status": "error", "reason": "..."}
    """

    # --- Step 1: current stock + product metadata ---
    inventory = db.query(Inventory).filter(Inventory.sku_id == sku.sku_id).first()
    if inventory is None:
        logger.warning(f"sku_id={sku.sku_id}: no inventory record found, skipping")
        return {"status": "error", "reason": "No inventory record found for this SKU"}

    product = db.query(Product).filter(Product.product_id == sku.product_id).first()
    if product is None:
        logger.warning(f"sku_id={sku.sku_id}: no product record found, skipping")
        return {"status": "error", "reason": "No product record found for this SKU"}

    # --- Step 2: demand trend data ---
    demand = db.query(DemandTrend).filter(DemandTrend.sku_id == sku.sku_id).first()
    if demand is None or demand.avg_daily_demand is None:
        logger.warning(f"sku_id={sku.sku_id}: no demand trend data available, skipping")
        return {"status": "error", "reason": "No demand trend data available"}

    # --- Step 3: RAG policy retrieval (Member 5's interface) ---
    # Returns a list of dicts: {chunk_id, text, score, source_policy_id}
    # NOTE: Member 5's vector database is still being set up as of this
    # writing — failures here are expected and handled inside rag_client
    # itself. This call safely returns [] until that's ready.
    policy_chunks = rag_client.retrieve_policy_chunks(
        db=db,
        category=product.category,
        supplier_id=product.supplier_id,
    )

    # --- Step 4a: pick override-or-system safe stock (existing logic) ---
    base_safe_stock = resolve_effective_safe_stock(
        system_safe_stock=inventory.system_safe_stock,
        company_override_safe_stock=inventory.company_override_safe_stock,
        override_active=inventory.override_active,
    )

    if base_safe_stock is None:
        logger.warning(f"sku_id={sku.sku_id}: no safe stock value available, skipping")
        return {"status": "error", "reason": "No safe stock value available"}

    # --- Step 4b: NEW — read the policy chunks, extract any minimum ---
    # This is the part that actually needs an LLM: the policy text is
    # free-form human writing (e.g. "never let electronics drop below
    # 50 units"). We ask Gemini to read it and pull out a single number,
    # if one applies. If nothing relevant is found, or the LLM call
    # fails, this safely returns None and changes nothing.
    policy_minimum = policy_rules.extract_safe_stock_minimum(
        policy_chunks=policy_chunks,
        category=product.category,
    )

    # The actual adjustment is a plain, deterministic comparison —
    # the LLM only ever supplies a number; it never makes the final
    # decision itself. This keeps the result reproducible.
    effective_safe_stock = apply_policy_minimum(
        effective_safe_stock=base_safe_stock,
        policy_minimum=policy_minimum,
    )

    if policy_minimum is not None:
        logger.info(
            f"sku_id={sku.sku_id}: policy minimum {policy_minimum} applied "
            f"(base was {base_safe_stock}, effective is now {effective_safe_stock})"
        )

    # --- Lead time (needed for steps 5 and 7) ---
    supplier = db.query(Supplier).filter(Supplier.supplier_id == product.supplier_id).first()
    if supplier is None:
        logger.warning(f"sku_id={sku.sku_id}: no supplier found, skipping")
        return {"status": "error", "reason": "No supplier found for this product"}

    lead_time_days = supplier.lead_time_days
    avg_daily_demand = float(demand.avg_daily_demand)

    # --- Step 5: projected stock ---
    projected_stock = calculate_projected_stock(
        current_stock=inventory.current_stock,
        avg_daily_demand=avg_daily_demand,
        lead_time_days=lead_time_days,
    )

    # --- Step 6: risk classification ---
    if not is_stockout_risk(projected_stock, effective_safe_stock):
        logger.info(
            f"sku_id={sku.sku_id}: HEALTHY "
            f"(projected={projected_stock}, safe_stock={effective_safe_stock})"
        )
        return {"status": "healthy"}

    logger.info(
        f"sku_id={sku.sku_id}: STOCKOUT_RISK detected "
        f"(projected={projected_stock}, safe_stock={effective_safe_stock})"
    )

    # --- Step 7: recommended quantity (only reached if STOCKOUT_RISK) ---
    recommended_qty = calculate_recommended_qty(
        avg_daily_demand=avg_daily_demand,
        lead_time_days=lead_time_days,
        review_cycle_days=REVIEW_CYCLE_DAYS,
        effective_safe_stock=effective_safe_stock,
        current_stock=inventory.current_stock,
    )

    # --- Step 8: write the notification ---
    # Rationale text is generated by an LLM (Gemini), using the same
    # numbers we already calculated above plus the RAG policy context.
    # If the LLM call fails, this falls back to a plain template
    # internally — it never blocks the notification from being created.
    rationale = rationale_generator.generate_rationale(
        current_stock=inventory.current_stock,
        avg_daily_demand=avg_daily_demand,
        lead_time_days=lead_time_days,
        effective_safe_stock=effective_safe_stock,
        projected_stock=projected_stock,
        recommended_qty=recommended_qty,
        policy_chunks=policy_chunks,
    )

    notification = ReplenishmentNotification(
        run_id=run_id,
        sku_id=sku.sku_id,
        supplier_id=product.supplier_id,
        current_stock=inventory.current_stock,
        effective_safe_stock=effective_safe_stock,
        agent_recommended_qty=recommended_qty,
        agent_rationale=rationale,
        status=NotificationStatus.PENDING,
    )
    db.add(notification)

    logger.info(f"sku_id={sku.sku_id}: notification created, recommended_qty={recommended_qty}")

    return {"status": "risk_flagged"}


# ---------------------------------------------------------------------
# The scan orchestrator — called as a background task by the router
# ---------------------------------------------------------------------

def execute_scan(run_id: uuid.UUID, request: AgentRunCreateRequest) -> None:
    """
    Runs the full scan for a given run_id. This executes in the
    background, AFTER the 202 response has already been sent.

    Opens its own DB session since the request-scoped session from the
    router is already closed by the time this runs.

    Commit strategy: each SKU is committed independently.  That way a
    crash (or unexpected exception) on SKU N does not roll back the
    notifications already written for SKUs 1..N-1.  The outer try/except
    only catches errors in the run-record finalisation itself.
    """
    logger.info(f"Starting scan for run_id={run_id}, scope={request.scope}")

    db = SessionLocal()
    try:
        run = db.query(AgentRun).filter(AgentRun.run_id == run_id).first()
        if run is None:
            logger.error(f"run_id={run_id} not found at scan start — aborting")
            return  # should not happen, but guard against it

        skus = _resolve_skus_for_scope(db, request)

        products_scanned = 0
        risks_detected = 0
        notifications_created = 0
        errors: list[dict] = []

        for sku in skus:
            # ── Per-SKU isolation ──────────────────────────────────────────
            # Each SKU is evaluated, committed, and counted independently.
            # An unexpected exception on one SKU rolls back only that SKU's
            # staged work and records the failure; the scan continues with
            # the remaining SKUs.
            try:
                result = _evaluate_sku(db, sku, run_id)

                # Flush + commit this SKU's notification (if any) right now.
                # This persists the row even if a later SKU crashes the loop.
                db.commit()

            except Exception as sku_exc:
                logger.exception(
                    f"sku_id={sku.sku_id}: unexpected error during evaluation — "
                    f"rolling back this SKU and continuing"
                )
                db.rollback()
                errors.append({
                    "sku_id": str(sku.sku_id),
                    "reason": f"Unexpected error: {type(sku_exc).__name__}: {sku_exc}",
                })
                continue

            # Count outcomes (result is a plain dict, no DB state to worry about)
            if result["status"] == "error":
                errors.append({"sku_id": str(sku.sku_id), "reason": result["reason"]})
                continue

            products_scanned += 1

            if result["status"] == "risk_flagged":
                risks_detected += 1
                notifications_created += 1

        # ── Finalise the run record ────────────────────────────────────────
        # All notifications are already committed above; this commit only
        # writes the summary fields on the agent_run row.
        run.products_scanned = products_scanned
        run.risks_detected = risks_detected
        run.notifications_created = notifications_created
        run.status = RunStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)
        run.errors = errors

        db.commit()

        logger.info(
            f"Scan complete for run_id={run_id}: "
            f"scanned={products_scanned}, risks={risks_detected}, "
            f"notifications={notifications_created}, errors={len(errors)}"
        )

    except Exception:
        # Only reached if something fails in the finalisation block above
        # (e.g. the run-record update itself).  Individual SKU failures are
        # caught and handled inside the loop above and never reach here.
        logger.exception(f"Scan finalisation for run_id={run_id} failed unexpectedly")
        db.rollback()
        run = db.query(AgentRun).filter(AgentRun.run_id == run_id).first()
        if run is not None:
            run.status = RunStatus.FAILED
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
        raise

    finally:
        db.close()