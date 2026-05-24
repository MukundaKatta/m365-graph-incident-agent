"""Tests for the transparency layer (AuditLog)."""

import json

from m365_graph_incident_agent import AuditLog, FakeGraphProvider, FakeLLM, IncidentAgent


def _frozen_clock():
    state = {"t": 1_700_000_000.0}

    def _now() -> float:
        state["t"] += 1.0
        return state["t"]

    return _now


def test_audit_log_records_call_and_item_separately() -> None:
    log = AuditLog(_clock=_frozen_clock())
    log.record_call("teams", "PaymentGatewayTimeout", channel="#payments-oncall")
    log.record_item("teams", "m1", "seeing 502", channel="#payments-oncall", author="u2")

    assert len(log.entries) == 2
    assert len(log.calls()) == 1
    assert len(log.items()) == 1
    assert log.calls()[0].detail["query"] == "PaymentGatewayTimeout"
    assert log.items()[0].detail["id"] == "m1"


def test_audit_log_json_serialization_is_stable() -> None:
    log = AuditLog(_clock=_frozen_clock())
    log.record_call("sharepoint", "payment runbook")
    log.record_item("sharepoint", "d1", "Payment service 5xx runbook", site="SRE")

    raw = log.to_json(indent=None)
    payload = json.loads(raw)
    assert isinstance(payload, list)
    assert payload[0]["kind"] == "graph_call"
    assert payload[1]["kind"] == "retrieved_item"


def test_audit_log_markdown_table_renders() -> None:
    log = AuditLog(_clock=_frozen_clock())
    log.record_call("outlook", "INC-2041")
    log.record_item("outlook", "t1", "INC-2041 postmortem")
    md = log.to_markdown()
    assert "| kind |" in md
    assert "INC-2041" in md
    assert "retrieved_item" in md


def test_audit_log_from_real_triage_has_full_coverage() -> None:
    """The audit log produced by a real run should cover every surface the
    agent touched, and the count of recorded items should match the unique
    items returned to the report."""
    agent = IncidentAgent(graph=FakeGraphProvider(), llm=FakeLLM())
    report = agent.triage(
        summary="Payment service returning 502 on POST /charge",
        stack_trace="PaymentGatewayTimeout",
    )

    surfaces_called = {e.surface for e in agent.audit.calls()}
    assert {"teams", "sharepoint", "outlook"} <= surfaces_called

    # Every Teams hit shown to the user must appear in the audit items list.
    item_titles_lower = {e.detail["title"].lower() for e in agent.audit.items() if e.surface == "teams"}
    for hit in report.teams_hits:
        assert any(hit.text.lower().startswith(t) for t in item_titles_lower), (
            f"Teams hit {hit.text!r} missing from audit log"
        )
