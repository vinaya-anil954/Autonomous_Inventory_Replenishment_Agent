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
    """Step 4: override value if active, else the system-calculated value."""
    if override_active and company_override_safe_stock is not None:
        return company_override_safe_stock
    return system_safe_stock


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
    Runs the 8-step decision loop for a single SKU.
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
    # NOTE: Member 5's vector database is still being set up as of this
    # writing — failures here are expected and handled inside rag_client
    # itself. This call will safely return [] until that's ready.
    policy_chunks = rag_client.retrieve_policy_chunks(
        db=db,
        category=product.category,
        supplier_id=product.supplier_id,
    )

    # --- Step 4: effective safe stock ---
    effective_safe_stock = resolve_effective_safe_stock(
        system_safe_stock=inventory.system_safe_stock,
        company_override_safe_stock=inventory.company_override_safe_stock,
        override_active=inventory.override_active,
    )

    if effective_safe_stock is None:
        logger.warning(f"sku_id={sku.sku_id}: no safe stock value available, skipping")
        return {"status": "error", "reason": "No safe stock value available"}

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
        logger.info(f"sku_id={sku.sku_id}: HEALTHY (projected={projected_stock}, safe_stock={effective_safe_stock})")
        return {"status": "healthy"}

    logger.info(f"sku_id={sku.sku_id}: STOCKOUT_RISK detected (projected={projected_stock}, safe_stock={effective_safe_stock})")

    # --- Step 7: recommended quantity (only reached if STOCKOUT_RISK) ---
    recommended_qty = calculate_recommended_qty(
        avg_daily_demand=avg_daily_demand,
        lead_time_days=lead_time_days,
        review_cycle_days=REVIEW_CYCLE_DAYS,
        effective_safe_stock=effective_safe_stock,
        current_stock=inventory.current_stock,
    )

    # --- Step 8: write the notification ---
    rationale_parts = [
        f"Projected stock ({round(projected_stock)}) is at or below "
        f"effective safe stock ({effective_safe_stock})."
    ]
    if policy_chunks:
        # policy_chunks is a list of dicts: {chunk_id, text, score, source_policy_id}
        rationale_parts.append(f"Considered {len(policy_chunks)} relevant policy chunk(s).")

    notification = ReplenishmentNotification(
        run_id=run_id,
        sku_id=sku.sku_id,
        supplier_id=product.supplier_id,
        current_stock=inventory.current_stock,
        effective_safe_stock=effective_safe_stock,
        agent_recommended_qty=recommended_qty,
        agent_rationale=" ".join(rationale_parts),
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
            result = _evaluate_sku(db, sku, run_id)

            if result["status"] == "error":
                errors.append({"sku_id": str(sku.sku_id), "reason": result["reason"]})
                continue  # skip this SKU, keep scanning the rest

            products_scanned += 1

            if result["status"] == "risk_flagged":
                risks_detected += 1
                notifications_created += 1

        # Update the run record with final counts
        run.products_scanned = products_scanned
        run.risks_detected = risks_detected
        run.notifications_created = notifications_created
        run.status = RunStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)

        db.commit()

        logger.info(
            f"Scan complete for run_id={run_id}: "
            f"scanned={products_scanned}, risks={risks_detected}, errors={len(errors)}"
        )

    except Exception:
        # If anything unexpected blows up the whole run, mark it FAILED
        # rather than leaving it stuck on RUNNING forever.
        logger.exception(f"Scan for run_id={run_id} failed unexpectedly")
        db.rollback()
        run = db.query(AgentRun).filter(AgentRun.run_id == run_id).first()
        if run is not None:
            run.status = RunStatus.FAILED
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
        raise

    finally:
        db.close()