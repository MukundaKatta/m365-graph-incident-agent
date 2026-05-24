# 90 second demo script

This is the script for the MS Agents League judging panel. The whole demo
runs from a single Python file and does not need any Microsoft 365
credentials.

---

## Setup (do this before the demo)

```bash
git clone https://github.com/MukundaKatta/m365-graph-incident-agent
cd m365-graph-incident-agent
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

Run the test suite once to show the panel everything works offline:

```bash
pytest
# 37 passed in under a second
```

---

## The demo (90 seconds)

### 0:00 - The setup

> "An on call engineer just got paged. Payment service is returning 502s.
> They paste the summary and the stack trace into the agent."

Run:

```bash
python examples/triage_payment_5xx.py
```

### 0:15 - The triage report

Point at the `Who to page` section:

> "The agent walked Microsoft Graph. It found Alice Nakamura, the
> Payments TL, and Bob Lin, the Payments SRE, by looking at who was
> active in the `#payments-oncall` Teams channel right now."

Point at the `Runbooks to follow` section:

> "It pulled the Payment service 5xx runbook out of the SRE SharePoint
> site, parsed the numbered steps, and surfaced them inline so the
> engineer does not have to open another tab."

Point at the `Prior similar incidents` section:

> "It pulled three prior postmortem threads out of Outlook. The most
> recent one, INC-2041, was bumping the connection pool size from 50 to
> 200. That is exactly the same failure mode."

### 0:45 - The recommended next action

> "The agent's one line recommendation: page Alice, follow the Payment
> service 5xx runbook. That is the cited, structured form of what
> Microsoft 365 Copilot would have answered, but with full retrieval
> transparency."

### 1:00 - Transparency by default

Scroll down to the audit log:

> "And here is what every Copilot style agent should but does not give
> you. The audit log. Every Graph call the agent made, every item it
> retrieved, in order. If the engineer thinks the agent is wrong, they
> can see exactly why in five seconds."

### 1:15 - The second scenario

Run the data quality example:

```bash
python examples/triage_data_quality.py
```

> "Different incident, same agent. Nightly ETL failure with a
> SchemaMismatchError. Different team, different runbook, different
> prior incidents. The transparency layer is the same."

### 1:30 - Wrap

> "Same agent, same interface, two production scenarios. Live deployment
> is a one line provider swap to `MicrosoftGraphProvider` plus an Entra
> app registration. The consent flow is in `DEPLOY.md`."

---

## What to point at if asked questions

| Question                                          | File to open                                                |
|---------------------------------------------------|-------------------------------------------------------------|
| How does the agent integrate with M365?           | `src/m365_graph_incident_agent/graph.py` MicrosoftGraphProvider |
| What does the audit log capture?                  | `src/m365_graph_incident_agent/audit.py`                    |
| How do you build the Graph search queries?        | `src/m365_graph_incident_agent/extractors.py`               |
| How do I deploy this in my tenant?                | `DEPLOY.md`                                                 |
| How do you handle live HTTP calls in tests?       | "We do not, by design. See the bottom of `DEPLOY.md`."      |
