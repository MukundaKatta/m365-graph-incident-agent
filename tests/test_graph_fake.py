"""Tests for the offline FakeGraphProvider."""

from m365_graph_incident_agent import FakeGraphProvider


def _provider() -> FakeGraphProvider:
    return FakeGraphProvider()


def test_fake_provider_loads_fixture() -> None:
    p = _provider()
    # The seeded workspace has at least 5 channels, 30 docs and 50 threads.
    assert len(p._data["channels"]) >= 5
    assert len(p._data["documents"]) >= 30
    assert len(p._data["threads"]) >= 50


def test_search_teams_messages_finds_payment_thread() -> None:
    p = _provider()
    hits = p.search_teams_messages("PaymentGatewayTimeout")
    assert any("PaymentGatewayTimeout" in h.text for h in hits)
    assert all(h.channel_name.startswith("#") for h in hits)


def test_search_teams_messages_respects_limit() -> None:
    p = _provider()
    hits = p.search_teams_messages("payment", limit=1)
    assert len(hits) <= 1


def test_search_sharepoint_documents_finds_runbook() -> None:
    p = _provider()
    docs = p.search_sharepoint_documents("payment runbook")
    titles = [d.title for d in docs]
    assert "Payment service 5xx runbook" in titles


def test_search_outlook_threads_finds_postmortems() -> None:
    p = _provider()
    threads = p.search_outlook_threads("postmortem")
    subjects = [t.subject for t in threads]
    assert any("postmortem" in s.lower() for s in subjects)


def test_get_person_returns_known_user() -> None:
    p = _provider()
    person = p.get_person("u1")
    assert person is not None
    assert person.name == "Alice Nakamura"
    assert person.team == "payments"


def test_get_person_returns_none_for_unknown_id() -> None:
    assert _provider().get_person("does-not-exist") is None


def test_list_people_in_team_filters_correctly() -> None:
    payments = _provider().list_people_in_team("payments")
    assert {p.name for p in payments} == {"Alice Nakamura", "Bob Lin"}


def test_haystack_match_requires_all_tokens() -> None:
    # 'payment runbook' should match the runbook doc, 'payment xenon' should not.
    p = _provider()
    assert p.search_sharepoint_documents("payment runbook")
    assert p.search_sharepoint_documents("payment xenon") == []
