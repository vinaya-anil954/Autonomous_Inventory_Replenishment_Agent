"""
app/tests/test_agent.py
Owner: Member 4 (AI Agent Core)

These tests are intentionally DB-free for now, since no shared
conftest.py / test database fixture exists yet on the team's repo.
They cover:
  1. The request/response schemas (schemas/agent.py)
  2. The pure calculation functions used inside the 8-step loop
     (agent_service.py) — no database, no network, just the formulas.

Once a shared test DB fixture exists, add a second file (or a new
section here) for tests that exercise execute_scan() end-to-end.
"""

import uuid
import pytest

from app.schemas.agent import (
    AgentRunCreateRequest,
    AgentRunInitiatedResponse,
    AgentRunReportResponse,
    AgentRunErrorEntry,
)
from app.models.agent_run import RunScope, TriggerType, RunStatus
from app.services.agent_service import (
    resolve_effective_safe_stock,
    calculate_projected_stock,
    is_stockout_risk,
    calculate_recommended_qty,
)


# ---------------------------------------------------------------------
# Schema tests
# ---------------------------------------------------------------------

class TestAgentRunCreateRequest:

    def test_defaults_to_scope_all_when_nothing_sent(self):
        parsed = AgentRunCreateRequest.model_validate({})
        assert parsed.scope == RunScope.ALL

    def test_accepts_camelcase_product_id(self):
        product_id = str(uuid.uuid4())
        parsed = AgentRunCreateRequest.model_validate(
            {"scope": "PRODUCT", "productId": product_id}
        )
        assert str(parsed.product_id) == product_id

    def test_rejects_invalid_scope(self):
        with pytest.raises(Exception):
            AgentRunCreateRequest.model_validate({"scope": "EVERYTHING"})


class TestAgentRunResponses:

    def test_initiated_response_serializes_to_camelcase(self):
        from datetime import datetime, timezone

        response = AgentRunInitiatedResponse(
            run_id=uuid.uuid4(),
            scope=RunScope.ALL,
            trigger_type=TriggerType.MANUAL,
            status=RunStatus.RUNNING,
            started_at=datetime.now(timezone.utc),
        )
        dumped = response.model_dump(by_alias=True, mode="json")

        assert "runId" in dumped
        assert "triggerType" in dumped
        assert "run_id" not in dumped  # should NOT leak the snake_case name

    def test_report_response_defaults_errors_to_empty_list(self):
        from datetime import datetime, timezone

        report = AgentRunReportResponse(
            run_id=uuid.uuid4(),
            scope=RunScope.ALL,
            trigger_type=TriggerType.SCHEDULED,
            status=RunStatus.COMPLETED,
            products_scanned=10,
            risks_detected=2,
            notifications_created=2,
            started_at=datetime.now(timezone.utc),
        )
        assert report.errors == []

    def test_error_entries_are_independent_between_instances(self):
        # Guards against the classic Python mutable-default-argument bug.
        from datetime import datetime, timezone

        kwargs = dict(
            run_id=uuid.uuid4(),
            scope=RunScope.ALL,
            trigger_type=TriggerType.MANUAL,
            status=RunStatus.COMPLETED,
            products_scanned=1,
            risks_detected=0,
            notifications_created=0,
            started_at=datetime.now(timezone.utc),
        )
        report_a = AgentRunReportResponse(**kwargs)
        report_b = AgentRunReportResponse(**kwargs)

        report_a.errors.append(
            AgentRunErrorEntry(sku_id=uuid.uuid4(), reason="test reason")
        )

        assert len(report_a.errors) == 1
        assert len(report_b.errors) == 0


# ---------------------------------------------------------------------
# Pure calculation logic tests — the actual 8-step loop formulas
# ---------------------------------------------------------------------

class TestResolveEffectiveSafeStock:

    def test_uses_override_when_active(self):
        result = resolve_effective_safe_stock(
            system_safe_stock=50,
            company_override_safe_stock=80,
            override_active=True,
        )
        assert result == 80

    def test_uses_system_value_when_override_inactive(self):
        result = resolve_effective_safe_stock(
            system_safe_stock=50,
            company_override_safe_stock=80,
            override_active=False,
        )
        assert result == 50

    def test_falls_back_to_system_value_if_override_is_none(self):
        # override_active=True but no override value actually set
        result = resolve_effective_safe_stock(
            system_safe_stock=50,
            company_override_safe_stock=None,
            override_active=True,
        )
        assert result == 50


class TestProjectedStock:

    def test_basic_calculation(self):
        # currentStock=100, avgDailyDemand=5, leadTimeDays=4
        # expected: 100 - (5 * 4) = 80
        result = calculate_projected_stock(
            current_stock=100, avg_daily_demand=5, lead_time_days=4
        )
        assert result == 80

    def test_zero_demand_means_no_depletion(self):
        result = calculate_projected_stock(
            current_stock=100, avg_daily_demand=0, lead_time_days=10
        )
        assert result == 100


class TestStockoutRisk:

    def test_flags_risk_when_projected_equals_safe_stock(self):
        # spec says "<=" triggers risk, so equal should count as risk
        assert is_stockout_risk(projected_stock=50, effective_safe_stock=50) is True

    def test_flags_risk_when_projected_below_safe_stock(self):
        assert is_stockout_risk(projected_stock=30, effective_safe_stock=50) is True

    def test_healthy_when_projected_above_safe_stock(self):
        assert is_stockout_risk(projected_stock=80, effective_safe_stock=50) is False


class TestRecommendedQty:

    def test_basic_calculation(self):
        # avgDailyDemand=5, leadTime=4, reviewCycle=7, safeStock=50, currentStock=20
        # expected: (5 * (4+7)) + 50 - 20 = 55 + 50 - 20 = 85
        result = calculate_recommended_qty(
            avg_daily_demand=5,
            lead_time_days=4,
            review_cycle_days=7,
            effective_safe_stock=50,
            current_stock=20,
        )
        assert result == 85

    def test_never_returns_negative(self):
        # If current stock is already very high, the raw formula could
        # go negative — we should clamp it to 0, not recommend a
        # negative reorder quantity.
        result = calculate_recommended_qty(
            avg_daily_demand=1,
            lead_time_days=1,
            review_cycle_days=1,
            effective_safe_stock=5,
            current_stock=1000,
        )
        assert result == 0