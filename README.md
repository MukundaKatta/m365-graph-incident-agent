# m365-graph-incident-agent

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-37%20passing-brightgreen.svg)](tests/)
[![MS Agents League 2026](https://img.shields.io/badge/MS%20Agents%20League%202026-Enterprise%20Agents-blue.svg)](SUBMISSION.md)

A Python agent that triages an incident by walking Microsoft Graph
(Teams + SharePoint + Outlook) for the people, files, and threads involved.

The agent wraps the same retrieval pattern Microsoft 365 Copilot uses, but
with one big difference: every Graph call the agent makes, and every item
it brings back, is recorded in an audit log that the on call engineer can
read. No mystery answers, no hidden retrieval.

---

## What it does

You paste in an incident summary plus a stack trace. The agent walks Graph
to find:

- The Teams channels that recently mentioned related keywords
- The SharePoint docs that match (runbooks, RCA templates)
- The Outlook threads from the people on the affected team

It returns a structured triage report:

- Who to page (resolved from Teams + Outlook membership)
- Which runbook to follow (and its key numbered steps)
- Prior similar incidents (parsed from postmortem threads)
- One line recommended next action

Plus the full audit log of every Graph call and every retrieved item.

---

## Quickstart

```bash
pip install -e .
python examples/triage_payment_5xx.py
```

That runs end to end against the bundled `FakeGraphProvider`, so no
Microsoft 365 credentials are needed.

Programmatic use:

```python
from m365_graph_incident_agent import IncidentAgent, FakeGraphProvider, FakeLLM

agent = IncidentAgent(graph=FakeGraphProvider(), llm=FakeLLM())
report = agent.triage(
    summary="Payment service returning 502 on POST /charge",
    stack_trace="PaymentGatewayTimeout: upstream slow",
)

print(report.recommended_action)
# Page Alice Nakamura, follow Payment service 5xx runbook starting at the first applicable step.

print(report.as_markdown())   # render the full triage report
print(agent.audit.to_markdown())  # render every Graph call + every retrieved item
```

---

## Transparency by default

Microsoft 365 Copilot is great at retrieving from Teams, SharePoint, and
Outlook on your behalf. The trade off is that the user sees a polished
answer with citations, but not the full retrieval trace: which queries
ran, in what order, against which surface, and what came back that the
model decided not to cite.

For an incident triage agent that has to recommend who to page and which
runbook to follow, that opacity is the wrong default. If the agent is
wrong, the on call engineer needs to be able to see why, fast.

This agent puts retrieval on the table:

1. The queries it built from the summary and stack trace are part of the
   structured report (`report.queries`).
2. Every Graph call is recorded in `agent.audit` with surface and query.
3. Every retrieved item is recorded with id, title, and source metadata,
   not just the ones that ended up in the final answer.
4. `agent.audit.to_markdown()` renders the whole log as a table you can
   paste into the incident channel for review.

You get the Copilot style "agent searches your workspace for you"
experience, with the receipts.

---

## Architecture

```
+-----------------------+        +--------------------+
|   IncidentAgent       |        |   AuditLog         |
|                       |        |                    |
|  extractors -> graph -+------->|  graph_call rows   |
|              |        |        |  retrieved_item    |
|              v        |        |  rows              |
|         report.as_md  |        +--------------------+
+-----------------------+
            ^
            |
     +------+------+
     | GraphProvider|     (abstract)
     +------+------+
            |
   +--------+---------+
   |                  |
   v                  v
FakeGraph         MicrosoftGraph
Provider          Provider
(JSON fixture)    (msal + requests)
```

Providers:

- `FakeGraphProvider` reads a seeded synthetic workspace (10 people, 5
  channels, 30 SharePoint docs, 50 Outlook threads). Used in every test
  and in both example scripts. No network.
- `MicrosoftGraphProvider` is a documented MSAL plus requests adapter
  for `graph.microsoft.com`. The call shapes are spelled out in the
  source and in `DEPLOY.md`. The live HTTP calls are intentionally not
  exercised in this repo because the goal is a reproducible offline
  demo for the MS Agents League submission.

---

## Tests

```bash
pip install -e ".[dev]"
pytest
```

37 tests cover extractors, the fake Graph provider, the triage flow end
to end, the report renderer, and the audit log. None of them hit the
network. None of them require Microsoft 365 credentials.

---

## License

MIT, see `LICENSE`.
