"""Structured incident triage report and markdown renderer."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class AffectedPerson:
    name: str
    title: str
    email: str
    channel: str = ""


@dataclass
class RunbookRef:
    title: str
    url: str
    key_steps: list[str] = field(default_factory=list)


@dataclass
class PriorIncident:
    date: str
    subject: str
    resolution: str


@dataclass
class TeamsHit:
    channel: str
    text: str
    author: str
    ts: str


@dataclass
class IncidentReport:
    """The end product of a triage run."""

    summary: str
    queries: list[str] = field(default_factory=list)
    affected_team: list[AffectedPerson] = field(default_factory=list)
    runbooks: list[RunbookRef] = field(default_factory=list)
    prior_incidents: list[PriorIncident] = field(default_factory=list)
    teams_hits: list[TeamsHit] = field(default_factory=list)
    recommended_action: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def as_markdown(self) -> str:
        """Render the report as a markdown block suitable for posting back to
        the on call channel or pasting into a postmortem."""
        lines: list[str] = []
        lines.append("# Incident triage report")
        lines.append("")
        lines.append(f"**Incident summary:** {self.summary}")
        lines.append("")

        if self.queries:
            lines.append("## Graph search queries used")
            for q in self.queries:
                lines.append(f"- `{q}`")
            lines.append("")

        if self.affected_team:
            lines.append("## Who to page")
            for p in self.affected_team:
                ch = f" (channel {p.channel})" if p.channel else ""
                lines.append(f"- **{p.name}**, {p.title}{ch} - {p.email}")
            lines.append("")

        if self.runbooks:
            lines.append("## Runbooks to follow")
            for rb in self.runbooks:
                lines.append(f"- [{rb.title}]({rb.url})")
                for step in rb.key_steps:
                    lines.append(f"  - {step}")
            lines.append("")

        if self.prior_incidents:
            lines.append("## Prior similar incidents")
            for pi in self.prior_incidents:
                lines.append(f"- **{pi.date} - {pi.subject}**: {pi.resolution}")
            lines.append("")

        if self.teams_hits:
            lines.append("## Relevant Teams messages")
            for h in self.teams_hits:
                lines.append(f"- {h.channel} ({h.ts}) {h.author}: {h.text}")
            lines.append("")

        if self.recommended_action:
            lines.append("## Recommended next action")
            lines.append(self.recommended_action)
            lines.append("")

        return "\n".join(lines).rstrip() + "\n"
