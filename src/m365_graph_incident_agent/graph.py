"""Microsoft Graph provider interface plus a fake and a stub real provider.

Layout follows the same pattern used in this user's other agent repos: a
small abstract surface, a Fake provider for offline demos and tests, and a
Microsoft Graph backed provider that is documented but never hit during
tests.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

# Path to the seeded synthetic workspace. Resolved at import time so tests do
# not have to know about it.
_DEFAULT_FIXTURE = (
    Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures" / "synthetic_workspace.json"
)


# Lightweight typed records. These intentionally mirror the shape the rest of
# the agent expects regardless of which provider produced them.


@dataclass
class Person:
    id: str
    name: str
    email: str
    title: str
    team: str


@dataclass
class TeamsMessage:
    id: str
    channel_id: str
    channel_name: str
    author_id: str
    ts: str
    text: str


@dataclass
class Document:
    id: str
    title: str
    site: str
    url: str
    tags: list[str]
    summary: str


@dataclass
class OutlookThread:
    id: str
    subject: str
    participants: list[str]
    snippet: str


class GraphProvider(ABC):
    """Abstract surface that the IncidentAgent talks to.

    Implementations should be deterministic for a given input so the audit
    log stays useful. Live providers may add jitter due to the network; that
    is unavoidable but everything they return must still flow through the
    audit log in the agent.
    """

    @abstractmethod
    def search_teams_messages(self, query: str, *, limit: int = 10) -> list[TeamsMessage]: ...

    @abstractmethod
    def search_sharepoint_documents(self, query: str, *, limit: int = 10) -> list[Document]: ...

    @abstractmethod
    def search_outlook_threads(self, query: str, *, limit: int = 10) -> list[OutlookThread]: ...

    @abstractmethod
    def get_person(self, person_id: str) -> Optional[Person]: ...

    @abstractmethod
    def list_people_in_team(self, team: str) -> list[Person]: ...


@dataclass
class FakeGraphProvider(GraphProvider):
    """Offline provider seeded from tests/fixtures/synthetic_workspace.json.

    All searches do simple case insensitive substring matching across the
    seeded content. That is intentionally simple so the demo behavior is
    predictable and a reviewer can re run the examples without keys.
    """

    fixture_path: Optional[Path] = None
    _data: dict[str, Any] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        path = Path(self.fixture_path) if self.fixture_path else _DEFAULT_FIXTURE
        with open(path, "r", encoding="utf-8") as f:
            self._data = json.load(f)

    # Internal helpers -----------------------------------------------------

    def _person_by_id(self, person_id: str) -> Optional[Person]:
        for p in self._data.get("people", []):
            if p["id"] == person_id:
                return Person(**p)
        return None

    @staticmethod
    def _haystack_match(query: str, haystacks: Iterable[str]) -> bool:
        # Match if every whitespace separated query token appears in any of
        # the haystacks. Case insensitive.
        if not query:
            return False
        tokens = [t.lower() for t in query.split() if t]
        joined = " ".join(h.lower() for h in haystacks if h)
        return all(tok in joined for tok in tokens)

    # GraphProvider implementation ----------------------------------------

    def search_teams_messages(self, query: str, *, limit: int = 10) -> list[TeamsMessage]:
        out: list[TeamsMessage] = []
        for ch in self._data.get("channels", []):
            for msg in ch.get("recent_messages", []):
                if self._haystack_match(query, [msg["text"], ch["name"]]):
                    out.append(
                        TeamsMessage(
                            id=msg["id"],
                            channel_id=ch["id"],
                            channel_name=ch["name"],
                            author_id=msg["from"],
                            ts=msg["ts"],
                            text=msg["text"],
                        )
                    )
                    if len(out) >= limit:
                        return out
        return out

    def search_sharepoint_documents(self, query: str, *, limit: int = 10) -> list[Document]:
        out: list[Document] = []
        for d in self._data.get("documents", []):
            tags = " ".join(d.get("tags", []))
            if self._haystack_match(query, [d["title"], d.get("summary", ""), tags]):
                out.append(
                    Document(
                        id=d["id"],
                        title=d["title"],
                        site=d["site"],
                        url=d["url"],
                        tags=list(d.get("tags", [])),
                        summary=d.get("summary", ""),
                    )
                )
                if len(out) >= limit:
                    return out
        return out

    def search_outlook_threads(self, query: str, *, limit: int = 10) -> list[OutlookThread]:
        out: list[OutlookThread] = []
        for t in self._data.get("threads", []):
            if self._haystack_match(query, [t["subject"], t.get("snippet", "")]):
                out.append(
                    OutlookThread(
                        id=t["id"],
                        subject=t["subject"],
                        participants=list(t.get("participants", [])),
                        snippet=t.get("snippet", ""),
                    )
                )
                if len(out) >= limit:
                    return out
        return out

    def get_person(self, person_id: str) -> Optional[Person]:
        return self._person_by_id(person_id)

    def list_people_in_team(self, team: str) -> list[Person]:
        return [Person(**p) for p in self._data.get("people", []) if p.get("team") == team]


# ---------------------------------------------------------------------------
# Real Microsoft Graph adapter (stub)
# ---------------------------------------------------------------------------


class MicrosoftGraphProvider(GraphProvider):
    """Microsoft Graph backed provider using MSAL for app only auth.

    This class is a documented stub. It wires up the auth flow and the call
    shapes a real deployment would use, but the actual HTTP calls are not
    exercised in tests because we do not want this repo to depend on live
    Microsoft 365 credentials. See DEPLOY.md for the consent flow.

    Required environment:
      MSGRAPH_TENANT_ID
      MSGRAPH_CLIENT_ID
      MSGRAPH_CLIENT_SECRET

    Required Microsoft Graph application permissions, granted by an admin:
      ChannelMessage.Read.All
      Sites.Read.All
      Files.Read.All
      Mail.Read
      User.Read.All
    """

    BASE_URL = "https://graph.microsoft.com/v1.0"

    def __init__(
        self,
        *,
        tenant_id: Optional[str] = None,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        session: Any = None,
        msal_app: Any = None,
    ) -> None:
        self.tenant_id = tenant_id or os.environ.get("MSGRAPH_TENANT_ID", "")
        self.client_id = client_id or os.environ.get("MSGRAPH_CLIENT_ID", "")
        self.client_secret = client_secret or os.environ.get("MSGRAPH_CLIENT_SECRET", "")
        self._session = session  # injected requests.Session in production
        self._msal_app = msal_app  # injected msal.ConfidentialClientApplication
        self._token: Optional[str] = None

    # Auth -----------------------------------------------------------------

    def _ensure_msal_app(self) -> Any:
        if self._msal_app is not None:
            return self._msal_app
        # Imported lazily so test environments never need msal.
        import msal  # type: ignore

        if not (self.tenant_id and self.client_id and self.client_secret):
            raise RuntimeError(
                "MicrosoftGraphProvider requires MSGRAPH_TENANT_ID, MSGRAPH_CLIENT_ID, "
                "and MSGRAPH_CLIENT_SECRET in the environment."
            )
        authority = f"https://login.microsoftonline.com/{self.tenant_id}"
        self._msal_app = msal.ConfidentialClientApplication(
            client_id=self.client_id,
            client_credential=self.client_secret,
            authority=authority,
        )
        return self._msal_app

    def _acquire_token(self) -> str:
        if self._token:
            return self._token
        app = self._ensure_msal_app()
        result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
        if not isinstance(result, dict) or "access_token" not in result:
            raise RuntimeError(f"Failed to acquire Graph token: {result!r}")
        self._token = str(result["access_token"])
        return self._token

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._acquire_token()}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _session_or_default(self) -> Any:
        if self._session is not None:
            return self._session
        import requests  # type: ignore

        self._session = requests.Session()
        return self._session

    # GraphProvider implementation ----------------------------------------
    #
    # These methods describe the call shape but do not exercise the network.
    # A live deployment would post to /search/query with the appropriate
    # entityTypes. See DEPLOY.md for the full URL templates.

    def search_teams_messages(self, query: str, *, limit: int = 10) -> list[TeamsMessage]:  # pragma: no cover
        raise NotImplementedError(
            "Live Microsoft Graph calls are disabled in this repo. "
            "Wire this method to POST {BASE}/search/query with entityTypes=[chatMessage] "
            "and map the response into TeamsMessage records. See DEPLOY.md."
        )

    def search_sharepoint_documents(self, query: str, *, limit: int = 10) -> list[Document]:  # pragma: no cover
        raise NotImplementedError(
            "Live Microsoft Graph calls are disabled in this repo. "
            "Wire this method to POST {BASE}/search/query with entityTypes=[driveItem] "
            "and map the response into Document records. See DEPLOY.md."
        )

    def search_outlook_threads(self, query: str, *, limit: int = 10) -> list[OutlookThread]:  # pragma: no cover
        raise NotImplementedError(
            "Live Microsoft Graph calls are disabled in this repo. "
            "Wire this method to POST {BASE}/search/query with entityTypes=[message] "
            "and map the response into OutlookThread records. See DEPLOY.md."
        )

    def get_person(self, person_id: str) -> Optional[Person]:  # pragma: no cover
        raise NotImplementedError(
            "Live Microsoft Graph calls are disabled in this repo. "
            "Wire this method to GET {BASE}/users/{person_id}. See DEPLOY.md."
        )

    def list_people_in_team(self, team: str) -> list[Person]:  # pragma: no cover
        raise NotImplementedError(
            "Live Microsoft Graph calls are disabled in this repo. "
            "Wire this method to GET {BASE}/groups/{team_id}/members. See DEPLOY.md."
        )
