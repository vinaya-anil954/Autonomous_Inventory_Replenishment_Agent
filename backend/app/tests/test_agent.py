"""
app/tests/test_agent.py
Owner: Member 4 (AI Agent Core)

These tests are intentionally DB-free for now, since conftest.py has
no test database fixture set up yet. They cover:
  1. The request/response schemas (schemas/agent.py)
  2. The pure calculation functions used inside the 8-step loop
     (agent_service.py) — no database, no network, just the formulas.
  3. rag_client.py's failure handling, using a mock instead of a real
     database/vector store — Member 5's vector DB is not ready yet,
     so we simulate both the success and failure paths.

Once a shared test DB fixture exists, add integration tests that
exercise execute_scan() end-to-end against real tables.
"""

import uuid
from unittest.mock import patch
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
    apply_policy_minimum,
    calculate_projected_stock,
    is_stockout_risk,
    calculate_recommended_qty,
)
from app.integrations import rag_client
from app.services import rationale_generator
from app.services import policy_rules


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

    def test_report_response_accepts_populated_errors_list(self):
        from datetime import datetime, timezone

        report = AgentRunReportResponse(
            run_id=uuid.uuid4(),
            scope=RunScope.ALL,
            trigger_type=TriggerType.SCHEDULED,
            status=RunStatus.COMPLETED,
            products_scanned=97,
            risks_detected=12,
            notifications_created=12,
            started_at=datetime.now(timezone.utc),
            errors=[
                AgentRunErrorEntry(sku_id=uuid.uuid4(), reason="No demand trend data available"),
                AgentRunErrorEntry(sku_id=uuid.uuid4(), reason="RAG retrieval timed out"),
            ],
        )
        assert len(report.errors) == 2
        assert report.errors[0].reason == "No demand trend data available"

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

    def test_builds_correctly_from_orm_style_dict_errors(self):
        # Simulates what happens with from_attributes=True when reading
        # a real AgentRun row: errors comes back as a JSON column full
        # of plain dicts (sku_id as a string), not AgentRunErrorEntry
        # objects. Pydantic should coerce this automatically.
        class FakeAgentRunRow:
            def __init__(self):
                from datetime import datetime, timezone
                self.run_id = uuid.uuid4()
                self.scope = RunScope.ALL
                self.trigger_type = TriggerType.SCHEDULED
                self.status = RunStatus.COMPLETED
                self.products_scanned = 5
                self.risks_detected = 1
                self.notifications_created = 1
                self.started_at = datetime.now(timezone.utc)
                self.completed_at = datetime.now(timezone.utc)
                self.errors = [{"sku_id": str(uuid.uuid4()), "reason": "test failure"}]

        result = AgentRunReportResponse.model_validate(FakeAgentRunRow())
        assert len(result.errors) == 1
        assert result.errors[0].reason == "test failure"
        assert isinstance(result.errors[0].sku_id, uuid.UUID)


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
        result = resolve_effective_safe_stock(
            system_safe_stock=50,
            company_override_safe_stock=None,
            override_active=True,
        )
        assert result == 50


class TestProjectedStock:

    def test_basic_calculation(self):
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
        assert is_stockout_risk(projected_stock=50, effective_safe_stock=50) is True

    def test_flags_risk_when_projected_below_safe_stock(self):
        assert is_stockout_risk(projected_stock=30, effective_safe_stock=50) is True

    def test_healthy_when_projected_above_safe_stock(self):
        assert is_stockout_risk(projected_stock=80, effective_safe_stock=50) is False


class TestRecommendedQty:

    def test_basic_calculation(self):
        result = calculate_recommended_qty(
            avg_daily_demand=5,
            lead_time_days=4,
            review_cycle_days=7,
            effective_safe_stock=50,
            current_stock=20,
        )
        assert result == 85

    def test_never_returns_negative(self):
        result = calculate_recommended_qty(
            avg_daily_demand=1,
            lead_time_days=1,
            review_cycle_days=1,
            effective_safe_stock=5,
            current_stock=1000,
        )
        assert result == 0


# ---------------------------------------------------------------------
# rag_client tests — using mocks, since Member 5's vector DB isn't
# ready yet. We simulate both a successful call and a failure, to
# prove our side handles both gracefully.
# ---------------------------------------------------------------------

class TestRagClient:

    def test_returns_chunks_on_success(self):
        fake_chunks = [
            {"chunk_id": uuid.uuid4(), "text": "Reorder policy text", "score": 0.91, "source_policy_id": uuid.uuid4()}
        ]
        with patch(
            "app.integrations.rag_client.PolicyService.retrieve_relevant_chunks",
            return_value=fake_chunks,
        ):
            result = rag_client.retrieve_policy_chunks(
                db=None,  # not used by the mock
                category="GROCERY",
                supplier_id=uuid.uuid4(),
            )
        assert result == fake_chunks

    def test_returns_empty_list_when_retrieval_raises(self):
        # Simulates the current real-world situation: Member 5's
        # vector DB / table doesn't exist yet, so this call fails.
        with patch(
            "app.integrations.rag_client.PolicyService.retrieve_relevant_chunks",
            side_effect=Exception("relation 'policy_chunk' does not exist"),
        ):
            result = rag_client.retrieve_policy_chunks(
                db=None,
                category="GROCERY",
                supplier_id=uuid.uuid4(),
            )
        assert result == []


# ---------------------------------------------------------------------
# rationale_generator tests — mocking the LLM call itself, since we
# don't want real tests to depend on a live Gemini API key or network.
# ---------------------------------------------------------------------

class TestRationaleGenerator:

    def test_returns_llm_text_on_success(self):
        fake_response = type("FakeResponse", (), {"content": "  Stock is low, reorder soon.  "})()

        with patch.object(rationale_generator, "_get_llm") as mock_get_llm:
            mock_chain = type("FakeChain", (), {"invoke": lambda self, _: fake_response})()
            mock_llm = type("FakeLLM", (), {"__or__": lambda self, other: mock_chain})()
            mock_get_llm.return_value = mock_llm

            result = rationale_generator.generate_rationale(
                current_stock=20,
                avg_daily_demand=5,
                lead_time_days=4,
                effective_safe_stock=50,
                projected_stock=0,
                recommended_qty=85,
                policy_chunks=[],
            )

        assert result == "Stock is low, reorder soon."

    def test_falls_back_to_template_when_llm_call_fails(self):
        with patch.object(
            rationale_generator, "_get_llm", side_effect=Exception("API key missing")
        ):
            result = rationale_generator.generate_rationale(
                current_stock=20,
                avg_daily_demand=5,
                lead_time_days=4,
                effective_safe_stock=50,
                projected_stock=0,
                recommended_qty=85,
                policy_chunks=[],
            )

        # Should fall back to the plain template, not raise, not return empty
        assert "85" in result
        assert "50" in result

    def test_handles_empty_policy_chunks_gracefully(self):
        with patch.object(
            rationale_generator, "_get_llm", side_effect=Exception("simulated failure")
        ):
            result = rationale_generator.generate_rationale(
                current_stock=10,
                avg_daily_demand=2,
                lead_time_days=3,
                effective_safe_stock=20,
                projected_stock=4,
                recommended_qty=30,
                policy_chunks=[],
            )

        assert isinstance(result, str)
        assert len(result) > 0


# ---------------------------------------------------------------------
# apply_policy_minimum tests — the plain, deterministic comparison
# that uses whatever number the LLM extracted (if any).
# ---------------------------------------------------------------------

class TestApplyPolicyMinimum:

    def test_raises_base_value_when_policy_minimum_is_higher(self):
        result = apply_policy_minimum(effective_safe_stock=40, policy_minimum=50)
        assert result == 50

    def test_keeps_base_value_when_policy_minimum_is_lower(self):
        result = apply_policy_minimum(effective_safe_stock=60, policy_minimum=50)
        assert result == 60

    def test_returns_base_value_unchanged_when_no_policy_minimum(self):
        result = apply_policy_minimum(effective_safe_stock=40, policy_minimum=None)
        assert result == 40

    def test_returns_none_if_base_value_is_none(self):
        # Shouldn't happen in practice (we check for None earlier in
        # the loop), but guard against it anyway.
        result = apply_policy_minimum(effective_safe_stock=None, policy_minimum=50)
        assert result is None

    def test_always_returns_int_even_with_float_inputs(self):
        # effective_safe_stock feeds into an Integer DB column
        # (ReplenishmentNotification.effective_safe_stock), so this
        # must never silently produce a float like 80.0.
        result = apply_policy_minimum(effective_safe_stock=50, policy_minimum=80.0)
        assert result == 80
        assert isinstance(result, int)


# ---------------------------------------------------------------------
# policy_rules.extract_safe_stock_minimum tests — mocking the LLM,
# since this depends on a real Gemini API key and we want fast,
# reliable, offline tests.
# ---------------------------------------------------------------------

class TestExtractSafeStockMinimum:

    def test_returns_none_when_no_chunks_given(self):
        result = policy_rules.extract_safe_stock_minimum(
            policy_chunks=[], category="ELECTRONICS"
        )
        assert result is None

    def test_extracts_number_when_llm_finds_a_rule(self):
        fake_response = type(
            "FakeResponse", (), {"content": '{"minimum_safe_stock": 50}'}
        )()

        with patch.object(policy_rules, "_get_llm") as mock_get_llm:
            mock_chain = type("FakeChain", (), {"invoke": lambda self, _: fake_response})()
            mock_llm = type("FakeLLM", (), {"__or__": lambda self, other: mock_chain})()
            mock_get_llm.return_value = mock_llm

            result = policy_rules.extract_safe_stock_minimum(
                policy_chunks=[{"text": "Never let electronics drop below 50 units."}],
                category="ELECTRONICS",
            )

        assert result == 50.0

    def test_returns_none_when_llm_finds_no_rule(self):
        fake_response = type(
            "FakeResponse", (), {"content": '{"minimum_safe_stock": null}'}
        )()

        with patch.object(policy_rules, "_get_llm") as mock_get_llm:
            mock_chain = type("FakeChain", (), {"invoke": lambda self, _: fake_response})()
            mock_llm = type("FakeLLM", (), {"__or__": lambda self, other: mock_chain})()
            mock_get_llm.return_value = mock_llm

            result = policy_rules.extract_safe_stock_minimum(
                policy_chunks=[{"text": "Suppliers must ship within 5 business days."}],
                category="ELECTRONICS",
            )

        assert result is None

    def test_returns_none_when_llm_call_fails(self):
        with patch.object(
            policy_rules, "_get_llm", side_effect=Exception("API key missing")
        ):
            result = policy_rules.extract_safe_stock_minimum(
                policy_chunks=[{"text": "Some policy text."}],
                category="ELECTRONICS",
            )
        assert result is None

    def test_returns_none_when_llm_response_is_malformed_json(self):
        fake_response = type(
            "FakeResponse", (), {"content": "this is not valid json at all"}
        )()

        with patch.object(policy_rules, "_get_llm") as mock_get_llm:
            mock_chain = type("FakeChain", (), {"invoke": lambda self, _: fake_response})()
            mock_llm = type("FakeLLM", (), {"__or__": lambda self, other: mock_chain})()
            mock_get_llm.return_value = mock_llm

            result = policy_rules.extract_safe_stock_minimum(
                policy_chunks=[{"text": "Some policy text."}],
                category="ELECTRONICS",
            )

        assert result is None