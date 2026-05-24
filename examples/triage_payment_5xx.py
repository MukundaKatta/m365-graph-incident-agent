"""Triage a payment 5xx incident end to end, fully offline.

Run with:

    python examples/triage_payment_5xx.py

This uses FakeGraphProvider, so no Microsoft 365 credentials are needed.
"""

from __future__ import annotations

from m365_graph_incident_agent import FakeGraphProvider, FakeLLM, IncidentAgent


def main() -> None:
    agent = IncidentAgent(graph=FakeGraphProvider(), llm=FakeLLM())

    summary = "Payment service returning 502 on POST /charge for the last 15 minutes"
    stack_trace = (
        "Traceback (most recent call last):\n"
        "  File \"app/payments.py\", line 187, in charge\n"
        "    resp = self.gateway.post('/charge', payload)\n"
        "  File \"app/http.py\", line 64, in post\n"
        "    raise PaymentGatewayTimeout('upstream slow')\n"
        "PaymentGatewayTimeout: upstream slow after 8000 ms\n"
    )

    report = agent.triage(summary=summary, stack_trace=stack_trace)

    print(report.as_markdown())
    print("---")
    print("Audit log (every Graph call and every retrieved item):")
    print(agent.audit.to_markdown())


if __name__ == "__main__":
    main()
