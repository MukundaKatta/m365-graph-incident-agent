# Deploying against the live Microsoft Graph

The agent in this repository is wired to run end to end against a fully
synthetic workspace (`FakeGraphProvider`). To run it against a real
Microsoft 365 tenant, you swap in `MicrosoftGraphProvider`. This document
walks through what your tenant admin needs to do, and how the agent
authenticates.

> The `MicrosoftGraphProvider` class in `src/m365_graph_incident_agent/graph.py`
> is intentionally a documented stub: it wires up MSAL app only auth and
> describes the call shapes, but the live HTTP calls themselves are not
> exercised in this repo's tests. That keeps this submission reproducible
> for the MS Agents League judges without any Microsoft 365 credentials.

---

## 1. Register an app in Microsoft Entra

1. In the Azure portal, open **Microsoft Entra ID > App registrations > New registration**.
2. Name the app something obvious such as `m365-graph-incident-agent`.
3. Supported account types: **Accounts in this organizational directory only**.
4. Redirect URI: leave blank (app only auth, no user redirect needed).
5. Create the registration. Note the **Application (client) ID** and the
   **Directory (tenant) ID** from the overview page.

## 2. Create a client secret

1. In the app registration, open **Certificates and secrets > Client secrets > New client secret**.
2. Give it a description and an expiration that matches your secret
   rotation policy.
3. Copy the secret **value** immediately. You will not be able to see it
   again after you leave the page.

## 3. Grant the Graph application permissions

In **API permissions > Add a permission > Microsoft Graph > Application permissions**,
add the following:

| Permission                  | Why the agent needs it                                                  |
|-----------------------------|-------------------------------------------------------------------------|
| `ChannelMessage.Read.All`   | Read Teams channel messages so the agent can find related discussion.   |
| `Sites.Read.All`            | Walk SharePoint sites to find runbooks and RCA templates.               |
| `Files.Read.All`            | Open document libraries for runbook content.                            |
| `Mail.Read`                 | Pull Outlook threads (postmortems, customer escalations).               |
| `User.Read.All`             | Resolve people by id when rendering who to page.                        |

Click **Grant admin consent for <tenant>**. A tenant admin must do this
step.

## 4. Set the environment

The provider reads three environment variables:

```bash
export MSGRAPH_TENANT_ID=<your tenant id>
export MSGRAPH_CLIENT_ID=<your app's client id>
export MSGRAPH_CLIENT_SECRET=<the secret value from step 2>
```

## 5. Swap providers in code

```python
from m365_graph_incident_agent import IncidentAgent, MicrosoftGraphProvider

agent = IncidentAgent(graph=MicrosoftGraphProvider())
report = agent.triage(
    summary="Payment service returning 502 on POST /charge",
    stack_trace="PaymentGatewayTimeout: upstream slow",
)
```

That is it. The triage flow, the audit log, and the report renderer are
unchanged.

---

## How the calls map to Graph

These are the request shapes the live provider would build. The bodies
shown below are what you would POST to `https://graph.microsoft.com/v1.0/search/query`.

### Teams messages

```json
{
  "requests": [
    {
      "entityTypes": ["chatMessage"],
      "query": { "queryString": "PaymentGatewayTimeout" },
      "from": 0,
      "size": 10
    }
  ]
}
```

Map each hit's `resource` into a `TeamsMessage` record.

### SharePoint documents

```json
{
  "requests": [
    {
      "entityTypes": ["driveItem"],
      "query": { "queryString": "payment runbook" },
      "from": 0,
      "size": 10
    }
  ]
}
```

Map each hit into a `Document`, keeping `name`, `webUrl`, and `parentReference.siteId`.

### Outlook threads

```json
{
  "requests": [
    {
      "entityTypes": ["message"],
      "query": { "queryString": "INC-2041 postmortem" },
      "from": 0,
      "size": 10
    }
  ]
}
```

Map each hit into an `OutlookThread`, keeping `subject`, `from`,
`toRecipients`, and `bodyPreview`.

### People

`GET https://graph.microsoft.com/v1.0/users/{id}` for a single user.
`GET https://graph.microsoft.com/v1.0/groups/{teamId}/members` for the
members of a Teams team.

---

## Operational notes

- **Token cache:** MSAL handles the token cache for you. The provider
  acquires a token once per process and reuses it until expiry.
- **Throttling:** Microsoft Graph applies per app and per tenant
  throttling. Wrap the provider in a small retry on HTTP 429 with the
  `Retry-After` header.
- **Audit:** the agent's `AuditLog` already records every call and every
  item. Persist it to your SIEM if you want a long term retention story.
- **Network egress:** the only outbound host the agent reaches is
  `graph.microsoft.com`. Add it to your egress allowlist and nothing else.
- **Secrets:** rotate the client secret on whatever cadence your tenant
  policy requires. Never commit the secret to source control.

---

## Why the live HTTP path is not exercised in tests

This repository is the submission for the MS Agents League 2026 Enterprise
Agents track. The submission has to be reproducible for the judging panel
without any Microsoft 365 credentials. Running the test suite against the
live Graph would require a real tenant, real users, real Teams content,
and real client secrets. None of those can be shipped with the repo.

Instead, the live provider is documented as a stub with explicit
`NotImplementedError`s and the call shapes spelled out above. Anyone with
a tenant can take the stub, wire in the requests calls, and have a
working live deployment in an afternoon.
