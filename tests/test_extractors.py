"""Tests for keyword and query extraction."""

from m365_graph_incident_agent.extractors import (
    build_search_queries,
    extract_keywords,
    extract_stack_signals,
)


def test_extract_keywords_returns_camelcase_terms() -> None:
    summary = "Payment service returning PaymentGatewayTimeout on POST /charge"
    out = extract_keywords(summary)
    assert "PaymentGatewayTimeout" in out


def test_extract_keywords_filters_stopwords_and_short_tokens() -> None:
    out = extract_keywords("The service is down and the team is angry")
    # 'the', 'is', 'and' are stopwords or too short to keep.
    assert "the" not in out
    assert "is" not in out
    assert "and" not in out


def test_extract_keywords_respects_max_keywords_cap() -> None:
    text = " ".join([f"alpha{i}" for i in range(50)])
    out = extract_keywords(text, max_keywords=4)
    assert len(out) == 4


def test_extract_keywords_handles_empty_input() -> None:
    assert extract_keywords("") == []


def test_extract_stack_signals_pulls_exception_class_name() -> None:
    trace = (
        "Traceback (most recent call last):\n"
        "  File \"app/payments.py\", line 42, in charge\n"
        "    raise PaymentGatewayTimeout('upstream slow')\n"
        "PaymentGatewayTimeout: upstream slow\n"
    )
    out = extract_stack_signals(trace)
    assert "PaymentGatewayTimeout" in out
    # Module leaves should also appear, lowercased.
    assert "payments" in out


def test_extract_stack_signals_empty_when_no_stack() -> None:
    assert extract_stack_signals("") == []


def test_build_search_queries_prefers_stack_signal_first() -> None:
    summary = "Payment service is dropping requests"
    trace = "PaymentGatewayTimeout: upstream slow"
    qs = build_search_queries(summary, trace)
    assert qs[0] == "PaymentGatewayTimeout"


def test_build_search_queries_dedupes_and_caps() -> None:
    summary = "payment payment payment"
    trace = "PaymentGatewayTimeout"
    qs = build_search_queries(summary, trace, max_queries=3)
    assert len(qs) <= 3
    assert len(set(qs)) == len(qs)


def test_build_search_queries_works_with_only_summary() -> None:
    qs = build_search_queries("ETL nightly_orders SchemaMismatchError on purchase_amount", "")
    assert qs, "expected at least one query"
    # Should have surfaced the CamelCase signal from the summary itself.
    assert any("SchemaMismatch" in q for q in qs)
