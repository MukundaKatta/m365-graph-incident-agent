"""IncidentAgent: walk Microsoft Graph to triage an incident.

Flow:

  1. Extract keywords and stack signals from the input.
  2. Build a small set of Graph search queries.
  3. Search Teams, SharePoint and Outlook through the injected provider.
  4. Score and dedupe the results.
  5. Resolve people from Teams channel membership and Outlook participants.
  6. Render an IncidentReport plus a recommended action.

Every Graph call and every retrieved item is recorded in the AuditLog so the
on call engineer can see exactly what the agent looked at.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .audit import AuditLog
from .extractors import build_search_queries
from .graph import (
    Document,
    GraphProvider,
    OutlookThread,
    Person,
    TeamsMessage,
)
from .report import (
    AffectedPerson,
    IncidentReport,
    PriorIncident,
    RunbookRef,
    TeamsHit,
)


class _NullLLM:
    """Tiny placeholder LLM used when none is provided.

    The agent does not require an LLM. If one is passed in, the agent will
    use its summarize method to produce a one line recommended action; if
    not, this stub produces a deterministic fallback string.
    """

    def summarize(self, prompt: str) -> str:  # noqa: ARG002 - signature matches real LLMs
        return ""


# Keep the public alias predictable for callers that want to inject a real
# LLM later without having to import a private name.
FakeLLM = _NullLLM


@dataclass
class IncidentAgent:
    """Triage an incident by walking Microsoft Graph.

    Inject a GraphProvider (FakeGraphProvider for demos, MicrosoftGraphProvider
    in production) and optionally an LLM. The agent never reaches out to the
    network on its own; everything goes through the provider.
    """

    graph: GraphProvider
    llm: Any = field(default_factory=_NullLLM)
    max_queries: int = 5
    per_query_limit: int = 10
    audit: AuditLog = field(default_factory=AuditLog)

    # ------------------------------------------------------------------ API

    def triage(self, summary: str, stack_trace: str = "") -> IncidentReport:
        """Run the full triage flow and return a structured report."""
        queries = build_search_queries(summary, stack_trace, max_queries=self.max_queries)

        teams_hits = self._search_teams(queries)
        docs = self._search_documents(queries)
        threads = self._search_threads(queries)

        affected = self._resolve_affected_team(teams_hits, threads)
        runbooks = self._select_runbooks(docs)
        prior = self._select_prior_incidents(threads)
        recommended = self._recommend_action(summary, affected, runbooks)

        return IncidentReport(
            summary=summary,
            queries=queries,
            affected_team=affected,
            runbooks=runbooks,
            prior_incidents=prior,
            teams_hits=[
                TeamsHit(
                    channel=h.channel_name,
                    text=h.text,
                    author=self._author_name(h.author_id),
                    ts=h.ts,
                )
                for h in teams_hits[:5]
            ],
            recommended_action=recommended,
        )

    # ----------------------------------------------------------- internals

    def _search_teams(self, queries: list[str]) -> list[TeamsMessage]:
        seen: set[str] = set()
        out: list[TeamsMessage] = []
        for q in queries:
            self.audit.record_call("teams", q)
            hits = self.graph.search_teams_messages(q, limit=self.per_query_limit)
            for h in hits:
                if h.id in seen:
                    continue
                seen.add(h.id)
                self.audit.record_item(
                    "teams",
                    h.id,
                    title=h.text[:80],
                    channel=h.channel_name,
                    author=h.author_id,
                )
                out.append(h)
        return out

    def _search_documents(self, queries: list[str]) -> list[Document]:
        seen: set[str] = set()
        out: list[Document] = []
        for q in queries:
            self.audit.record_call("sharepoint", q)
            hits = self.graph.search_sharepoint_documents(q, limit=self.per_query_limit)
            for d in hits:
                if d.id in seen:
                    continue
                seen.add(d.id)
                self.audit.record_item(
                    "sharepoint",
                    d.id,
                    title=d.title,
                    site=d.site,
                    url=d.url,
                )
                out.append(d)
        return out

    def _search_threads(self, queries: list[str]) -> list[OutlookThread]:
        seen: set[str] = set()
        out: list[OutlookThread] = []
        for q in queries:
            self.audit.record_call("outlook", q)
            hits = self.graph.search_outlook_threads(q, limit=self.per_query_limit)
            for t in hits:
                if t.id in seen:
                    continue
                seen.add(t.id)
                self.audit.record_item(
                    "outlook",
                    t.id,
                    title=t.subject,
                )
                out.append(t)
        return out

    def _author_name(self, person_id: str) -> str:
        p = self.graph.get_person(person_id)
        return p.name if p else person_id

    def _resolve_affected_team(
        self,
        teams_hits: list[TeamsMessage],
        threads: list[OutlookThread],
    ) -> list[AffectedPerson]:
        """Resolve the most relevant people.

        Strategy: prefer authors of the top Teams hits, then participants of
        the top Outlook threads. Dedupe and cap so the on call engineer is
        not handed a wall of names.
        """
        chosen: list[AffectedPerson] = []
        seen_ids: set[str] = set()

        def _add(person: Optional[Person], channel: str = "") -> None:
            if not person or person.id in seen_ids:
                return
            seen_ids.add(person.id)
            chosen.append(
                AffectedPerson(
                    name=person.name,
                    title=person.title,
                    email=person.email,
                    channel=channel,
                )
            )

        for hit in teams_hits[:5]:
            _add(self.graph.get_person(hit.author_id), channel=hit.channel_name)

        for thr in threads[:5]:
            for pid in thr.participants:
                _add(self.graph.get_person(pid))

        # Cap at 6 names. More than that is not a triage, it is a roll call.
        return chosen[:6]

    def _select_runbooks(self, docs: list[Document]) -> list[RunbookRef]:
        """Filter SharePoint hits down to the runbooks worth following.

        A document is treated as a runbook if it has the 'runbook' tag or
        the word 'runbook' in its title. We keep at most 3 to stay actionable.
        """
        runbooks: list[RunbookRef] = []
        for d in docs:
            is_runbook = "runbook" in [t.lower() for t in d.tags] or "runbook" in d.title.lower()
            if not is_runbook:
                continue
            steps = self._steps_from_summary(d.summary)
            runbooks.append(RunbookRef(title=d.title, url=d.url, key_steps=steps))
            if len(runbooks) >= 3:
                break
        return runbooks

    @staticmethod
    def _steps_from_summary(summary: str) -> list[str]:
        """Pull numbered steps out of a runbook summary if present.

        Looks for patterns like '1)' or '2.' followed by text. If none are
        present, returns an empty list rather than guessing.
        """
        import re

        # Match '1)', '1.', or '1:' at start of a step.
        parts = re.split(r"\s*\d+[\.\)\:]\s+", summary)
        steps = [p.strip(" .") for p in parts[1:] if p.strip()]
        return steps[:6]

    def _select_prior_incidents(self, threads: list[OutlookThread]) -> list[PriorIncident]:
        """Filter Outlook threads down to ones that look like postmortems."""
        out: list[PriorIncident] = []
        for t in threads:
            subj_low = t.subject.lower()
            if "postmortem" not in subj_low and "rca" not in subj_low and "inc-" not in subj_low:
                continue
            date = self._date_from_snippet(t.snippet)
            resolution = self._resolution_from_snippet(t.snippet)
            out.append(PriorIncident(date=date, subject=t.subject, resolution=resolution))
            if len(out) >= 5:
                break
        return out

    @staticmethod
    def _date_from_snippet(snippet: str) -> str:
        import re

        m = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", snippet)
        return m.group(1) if m else ""

    @staticmethod
    def _resolution_from_snippet(snippet: str) -> str:
        # Look for the phrase 'Resolution:' which is the convention in the
        # seeded fixtures and a common style in real postmortems.
        marker = "Resolution:"
        idx = snippet.find(marker)
        if idx == -1:
            return snippet.strip()
        return snippet[idx + len(marker) :].strip().rstrip(".")

    def _recommend_action(
        self,
        summary: str,
        affected: list[AffectedPerson],
        runbooks: list[RunbookRef],
    ) -> str:
        """Compose a one line recommended action.

        Prefers an LLM produced summary if the injected LLM returns one,
        otherwise builds a deterministic 'Page X, follow runbook Y' string
        so the demo is reproducible.
        """
        llm_out = ""
        if self.llm is not None:
            try:
                prompt = (
                    f"Incident: {summary}\n"
                    f"Affected people: {[a.name for a in affected]}\n"
                    f"Runbooks: {[r.title for r in runbooks]}\n"
                    "Write one short sentence: who to page and which runbook to follow."
                )
                llm_out = (self.llm.summarize(prompt) or "").strip()
            except Exception:  # noqa: BLE001 - LLM failure should not block triage
                llm_out = ""

        if llm_out:
            return llm_out

        if not affected and not runbooks:
            return "No clear owner or runbook found. Escalate to the on call commander."

        who = affected[0].name if affected else "the on call commander"
        if runbooks:
            return f"Page {who}, follow {runbooks[0].title} starting at the first applicable step."
        return f"Page {who} and open an incident channel."
