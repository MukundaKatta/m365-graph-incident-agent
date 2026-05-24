# MS Agents League 2026 - Enterprise Agents track submission

**Project:** m365-graph-incident-agent
**Author:** Mukunda Katta (mukunda.vjcs6@gmail.com)
**Repository:** https://github.com/MukundaKatta/m365-graph-incident-agent
**License:** MIT
**Submission deadline:** June 14, 2026
**Track:** Enterprise Agents - "Build knowledge agents that integrate with Microsoft 365 Copilot and learn how businesses are deploying AI today."

## What the agent does

`m365-graph-incident-agent` is a Python agent that triages a production
incident by walking Microsoft Graph. The on call engineer pastes in a one
line incident summary plus a stack trace, and the agent walks Teams,
SharePoint, and Outlook to assemble a structured triage report: who to
page, which runbook to follow, what prior similar incidents looked like,
and a one line recommended next action.

It is built around the same Microsoft 365 Copilot retrieval surfaces
enterprises are deploying today: chat messages, files in document
libraries, and mail threads. The provider abstraction means the same
agent can run against the live Graph in production (`MicrosoftGraphProvider`
using MSAL app only auth) or against a fully seeded offline workspace
(`FakeGraphProvider`) for tests, demos, and disaster recovery dry runs.

## Why this fits the Enterprise Agents track

The track asks for knowledge agents that integrate with Microsoft 365
Copilot and address how businesses are actually deploying AI. Incident
response is one of the highest impact, lowest hype enterprise use cases
for AI right now. Every minute of MTTR (mean time to resolve) maps to
real customer impact and dollars. SRE teams already keep their tribal
knowledge in exactly the three Microsoft 365 surfaces this agent walks:
runbooks in SharePoint, ongoing discussion in Teams, postmortems in
Outlook threads.

The integration story is direct: the agent uses the same Graph endpoints
Copilot uses (`/search/query` with `chatMessage`, `driveItem`, and
`message` entity types) and the same app only MSAL flow that real
enterprise tenants use. The provider interface is small enough that a
production team can subclass `MicrosoftGraphProvider`, plug in their own
caching or ranking, and ship.

## What is different from Microsoft 365 Copilot, and why that matters

Copilot is excellent at returning a polished answer with citations.
For an incident triage agent that is recommending who to page and which
runbook to follow, that abstraction layer is the wrong default. If the
agent recommends paging the wrong person, the on call engineer has to be
able to see why in under a minute.

This agent ships a `transparency by default` posture:

1. Every Graph search query the agent built from the summary plus stack
   trace is part of the structured report.
2. Every outbound Graph call is recorded in an append only audit log
   with the surface and the query.
3. Every retrieved item is recorded with its id, title, and source
   metadata, not just the ones that ended up cited in the final answer.
4. `agent.audit.to_markdown()` produces a paste ready table for the
   incident channel.

So you get the Copilot style "agent searches your workspace for you"
experience, plus the receipts an incident commander needs.

## How a business would deploy this today

The realistic deployment path is the one walked in `DEPLOY.md`:

1. Register an app in Microsoft Entra (formerly Azure AD).
2. Add the Graph application permissions the agent needs
   (`ChannelMessage.Read.All`, `Sites.Read.All`, `Files.Read.All`,
   `Mail.Read`, `User.Read.All`).
3. Have a tenant admin grant consent.
4. Drop the client id, tenant id, and client secret into environment
   variables, instantiate `MicrosoftGraphProvider` instead of
   `FakeGraphProvider`, and wire the agent into the pager workflow.

The agent itself is intentionally a small Python library, not a SaaS
product. That matches how most enterprises are actually deploying AI
today: they want a building block they can run inside their own VPC and
audit themselves, not another inbound integration to review.

## What is in the repository

- `src/m365_graph_incident_agent/` - the agent itself
  (`triage.py`, `graph.py`, `extractors.py`, `report.py`, `audit.py`)
- `tests/` - 37 tests, all offline, covering extractors, the fake Graph
  provider, the triage flow end to end, the report renderer, and the
  audit log
- `examples/` - two runnable end to end scenarios (payment 5xx and a
  data quality ETL failure)
- `DEPLOY.md` - the consent flow and the call shapes for the live Graph
- `DEMO_SCRIPT.md` - a 90 second walkthrough for the judging panel

## What would change for v2

- Stream the audit log into the incident channel as the agent works,
  not only at the end.
- Add a richer ranker that uses the org chart in SharePoint to weight
  results, instead of straight substring matching in the fake provider.
- Add a "no answer" branch that escalates to the on call commander when
  signal density is too low, with the same audit log.

Word count: approximately 600.
