"""Tests for IncidentReport and its markdown renderer."""

from m365_graph_incident_agent import (
    AffectedPerson,
    FakeGraphProvider,
    FakeLLM,
    IncidentAgent,
    IncidentReport,
    PriorIncident,
    RunbookRef,
    TeamsHit,
)


def test_empty_report_renders_minimal_markdown() -> None:
    md = IncidentReport(summary="Service down").as_markdown()
    assert "# Incident triage report" in md
    assert "Service down" in md


def test_full_report_renders_all_sections() -> None:
    report = IncidentReport(
        summary="Payment service returning 502",
        queries=["PaymentGatewayTimeout", "payment 502"],
        affected_team=[
            AffectedPerson(name="Alice", title="Payments TL", email="a@x.com", channel="#payments-oncall"),
        ],
        runbooks=[
            RunbookRef(title="Payment 5xx runbook", url="https://x/y", key_steps=["Check gateway", "Restart pool"]),
        ],
        prior_incidents=[
            PriorIncident(date="2026-04-15", subject="INC-2041 postmortem", resolution="bumped pool size"),
        ],
        teams_hits=[
            TeamsHit(channel="#payments-oncall", text="seeing 502s", author="Bob", ts="2026-05-20T14:02:00Z"),
        ],
        recommended_action="Page Alice and follow the Payment 5xx runbook.",
    )
    md = report.as_markdown()
    for token in [
        "Graph search queries used",
        "Who to page",
        "Runbooks to follow",
        "Prior similar incidents",
        "Relevant Teams messages",
        "Recommended next action",
        "Payment 5xx runbook",
        "Alice",
        "INC-2041 postmortem",
    ]:
        assert token in md, f"missing {token} in rendered markdown"


def test_to_dict_round_trip_keeps_structure() -> None:
    report = IncidentReport(summary="x")
    d = report.to_dict()
    assert d["summary"] == "x"
    assert d["queries"] == []
    assert d["affected_team"] == []


def test_real_agent_report_has_actionable_markdown() -> None:
    agent = IncidentAgent(graph=FakeGraphProvider(), llm=FakeLLM())
    report = agent.triage(
        summary="Payment service returning 502 on POST /charge",
        stack_trace="PaymentGatewayTimeout",
    )
    md = report.as_markdown()
    assert "Payment service 5xx runbook" in md
    assert "Alice Nakamura" in md
