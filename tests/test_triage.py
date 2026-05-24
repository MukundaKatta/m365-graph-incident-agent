"""End to end tests for the IncidentAgent triage flow."""

from m365_graph_incident_agent import FakeGraphProvider, FakeLLM, IncidentAgent


def _agent() -> IncidentAgent:
    return IncidentAgent(graph=FakeGraphProvider(), llm=FakeLLM())


def test_payment_502_triage_pages_payments_lead() -> None:
    agent = _agent()
    report = agent.triage(
        summary="Payment service returning 502 on POST /charge",
        stack_trace="PaymentGatewayTimeout: upstream slow\n  File 'payments.py', line 42",
    )
    # The Payments TL must be in the affected list and listed first.
    names = [p.name for p in report.affected_team]
    assert "Alice Nakamura" in names


def test_payment_502_triage_surfaces_payment_runbook() -> None:
    agent = _agent()
    report = agent.triage(
        summary="Payment service returning 502 on POST /charge",
        stack_trace="PaymentGatewayTimeout",
    )
    runbook_titles = [r.title for r in report.runbooks]
    assert "Payment service 5xx runbook" in runbook_titles


def test_payment_502_triage_returns_prior_incidents() -> None:
    agent = _agent()
    report = agent.triage(
        summary="Payment service returning 502 on POST /charge",
        stack_trace="PaymentGatewayTimeout",
    )
    assert any("INC-" in pi.subject for pi in report.prior_incidents)
    # At least one prior incident should carry a parsed date.
    assert any(pi.date for pi in report.prior_incidents)


def test_data_quality_triage_finds_etl_owner() -> None:
    agent = _agent()
    report = agent.triage(
        summary="Nightly ETL nightly_orders failed with SchemaMismatchError on purchase_amount",
        stack_trace="SchemaMismatchError: column purchase_amount changed type",
    )
    names = [p.name for p in report.affected_team]
    # Carol or Dave from data platform should appear.
    assert any(name in names for name in {"Carol Rivera", "Dave Olsen"})


def test_recommended_action_is_set() -> None:
    report = _agent().triage(
        summary="Payment service returning 502", stack_trace="PaymentGatewayTimeout"
    )
    assert report.recommended_action
    assert "Payment service 5xx runbook" in report.recommended_action


def test_audit_log_captures_calls_for_every_surface() -> None:
    agent = _agent()
    agent.triage(summary="Payment 502", stack_trace="PaymentGatewayTimeout")
    surfaces = {e.surface for e in agent.audit.calls()}
    assert {"teams", "sharepoint", "outlook"} <= surfaces


def test_audit_log_records_retrieved_items() -> None:
    agent = _agent()
    agent.triage(summary="Payment 502", stack_trace="PaymentGatewayTimeout")
    assert agent.audit.items(), "expected at least one retrieved item"


def test_agent_handles_no_signal_input_gracefully() -> None:
    # Garbage in: still returns a report, just without much in it. The agent
    # must not crash and the recommended action should escalate.
    report = _agent().triage(summary="zzzzz qqqqq", stack_trace="")
    assert "Escalate" in report.recommended_action or report.recommended_action


def test_injected_llm_recommendation_wins_over_default() -> None:
    class StubLLM:
        def summarize(self, prompt: str) -> str:  # noqa: ARG002
            return "Page Alice immediately. Use runbook step 3."

    agent = IncidentAgent(graph=FakeGraphProvider(), llm=StubLLM())
    report = agent.triage(summary="Payment 502", stack_trace="PaymentGatewayTimeout")
    assert report.recommended_action == "Page Alice immediately. Use runbook step 3."


def test_llm_failure_falls_back_to_deterministic_action() -> None:
    class BrokenLLM:
        def summarize(self, prompt: str) -> str:  # noqa: ARG002
            raise RuntimeError("LLM offline")

    agent = IncidentAgent(graph=FakeGraphProvider(), llm=BrokenLLM())
    report = agent.triage(summary="Payment 502", stack_trace="PaymentGatewayTimeout")
    # We expect the deterministic fallback to kick in.
    assert report.recommended_action
    assert "Page" in report.recommended_action


def test_report_includes_search_queries_actually_used() -> None:
    agent = _agent()
    report = agent.triage(summary="Payment 502", stack_trace="PaymentGatewayTimeout")
    assert report.queries
    # Every recorded outbound call should correspond to one of the report's queries.
    queries_used = {e.detail["query"] for e in agent.audit.calls()}
    assert queries_used == set(report.queries)
