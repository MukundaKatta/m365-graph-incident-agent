"""m365_graph_incident_agent: transparent incident triage over Microsoft Graph.

Public surface (kept small on purpose):

  IncidentAgent           - orchestrates the triage flow
  FakeGraphProvider       - seeded synthetic Teams + SharePoint + Outlook
  MicrosoftGraphProvider  - documented MSAL + requests adapter (no live calls in tests)
  GraphProvider           - abstract provider interface
  IncidentReport          - structured output, with as_markdown()
  AuditLog                - append only log of every Graph call and item
  FakeLLM                 - drop in LLM stub used in demos
"""

from .audit import AuditEntry, AuditLog
from .graph import (
    Document,
    FakeGraphProvider,
    GraphProvider,
    MicrosoftGraphProvider,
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
from .triage import FakeLLM, IncidentAgent

__version__ = "0.1.0"

__all__ = [
    "AffectedPerson",
    "AuditEntry",
    "AuditLog",
    "Document",
    "FakeGraphProvider",
    "FakeLLM",
    "GraphProvider",
    "IncidentAgent",
    "IncidentReport",
    "MicrosoftGraphProvider",
    "OutlookThread",
    "Person",
    "PriorIncident",
    "RunbookRef",
    "TeamsHit",
    "TeamsMessage",
    "__version__",
]
