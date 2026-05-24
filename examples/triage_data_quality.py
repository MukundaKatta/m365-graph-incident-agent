"""Triage a data quality incident end to end, fully offline.

Run with:

    python examples/triage_data_quality.py

This uses FakeGraphProvider, so no Microsoft 365 credentials are needed.
"""

from __future__ import annotations

from m365_graph_incident_agent import FakeGraphProvider, FakeLLM, IncidentAgent


def main() -> None:
    agent = IncidentAgent(graph=FakeGraphProvider(), llm=FakeLLM())

    summary = (
        "Nightly ETL job nightly_orders failed with SchemaMismatchError on column purchase_amount"
    )
    stack_trace = (
        "Traceback (most recent call last):\n"
        "  File \"etl/nightly_orders.py\", line 92, in run\n"
        "    df = self.mapper.apply(raw)\n"
        "  File \"etl/mapper.py\", line 33, in apply\n"
        "    raise SchemaMismatchError('purchase_amount expected DECIMAL, got STRING')\n"
        "SchemaMismatchError: purchase_amount expected DECIMAL, got STRING\n"
    )

    report = agent.triage(summary=summary, stack_trace=stack_trace)

    print(report.as_markdown())
    print("---")
    print("Audit log (every Graph call and every retrieved item):")
    print(agent.audit.to_markdown())


if __name__ == "__main__":
    main()
