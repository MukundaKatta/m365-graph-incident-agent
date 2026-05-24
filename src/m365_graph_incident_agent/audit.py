"""Append only audit log of every Graph call and every retrieved item.

The audit log is the transparency layer of the agent. Every call the agent
makes to Microsoft Graph, and every item that comes back, is recorded here
in order. Callers can render the log to show the on call engineer exactly
what the agent looked at before producing a triage report.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class AuditEntry:
    """One row in the audit log.

    kind is a small closed set: "graph_call" for an outbound request the agent
    made, and "retrieved_item" for each item the agent kept from the response.
    """

    kind: str
    ts: float
    surface: str
    detail: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditLog:
    """In memory append only audit log."""

    entries: list[AuditEntry] = field(default_factory=list)
    _clock: Any = field(default=time.time, repr=False)

    def record_call(self, surface: str, query: str, **extra: Any) -> None:
        """Record an outbound Graph call.

        surface is one of "teams", "sharepoint", "outlook". query is the
        search string the agent built. extra is anything else worth keeping,
        for example the channel id being read.
        """
        detail: dict[str, Any] = {"query": query}
        detail.update(extra)
        self.entries.append(
            AuditEntry(
                kind="graph_call",
                ts=self._clock(),
                surface=surface,
                detail=detail,
            )
        )

    def record_item(self, surface: str, item_id: str, title: str, **extra: Any) -> None:
        """Record one item retrieved from a Graph call."""
        detail: dict[str, Any] = {"id": item_id, "title": title}
        detail.update(extra)
        self.entries.append(
            AuditEntry(
                kind="retrieved_item",
                ts=self._clock(),
                surface=surface,
                detail=detail,
            )
        )

    def calls(self) -> list[AuditEntry]:
        return [e for e in self.entries if e.kind == "graph_call"]

    def items(self) -> list[AuditEntry]:
        return [e for e in self.entries if e.kind == "retrieved_item"]

    def to_json(self, indent: int | None = 2) -> str:
        return json.dumps([e.to_dict() for e in self.entries], indent=indent, sort_keys=True)

    def to_markdown(self) -> str:
        """Render the audit log as a markdown table for end user transparency."""
        lines = [
            "| # | kind | surface | detail |",
            "|---|------|---------|--------|",
        ]
        for i, e in enumerate(self.entries, 1):
            detail = ", ".join(f"{k}={v}" for k, v in e.detail.items())
            lines.append(f"| {i} | {e.kind} | {e.surface} | {detail} |")
        return "\n".join(lines)
