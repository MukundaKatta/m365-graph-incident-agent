"""Keyword and query extraction from an incident summary plus stack trace.

The extractors are deliberately small and deterministic. The agent leans on
them to turn free text into a few high quality Graph search queries instead
of asking an LLM to re plan on every step. That keeps the audit log readable
and makes the behavior reproducible during a demo.
"""

from __future__ import annotations

import re
from collections import Counter

# Hand picked stopword list. Kept short on purpose: every word added here is
# a word the agent will refuse to consider as a Graph search term.
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "from",
        "with",
        "that",
        "this",
        "was",
        "are",
        "but",
        "not",
        "you",
        "your",
        "have",
        "has",
        "will",
        "into",
        "out",
        "off",
        "all",
        "any",
        "can",
        "via",
        "per",
        "see",
        "use",
        "get",
        "got",
        "had",
        "his",
        "her",
        "him",
        "she",
        "they",
        "them",
        "then",
        "than",
        "when",
        "what",
        "which",
        "who",
        "how",
        "why",
        "where",
        "while",
        "about",
        "after",
        "before",
        "again",
        "also",
        "been",
        "being",
        "below",
        "between",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "only",
        "own",
        "same",
        "so",
        "too",
        "very",
        "just",
        "now",
        "here",
        "there",
        "should",
        "could",
        "would",
        "may",
        "might",
        "must",
        "shall",
    }
)

# Tokens that look like noise in a stack trace. These are not Graph search
# terms even though they appear in source files.
_STACK_NOISE = frozenset(
    {
        "self",
        "cls",
        "args",
        "kwargs",
        "return",
        "import",
        "from",
        "def",
        "class",
        "true",
        "false",
        "none",
        "null",
        "exception",
        "error",
        "traceback",
        "file",
        "line",
        "module",
    }
)


def _tokenize(text: str) -> list[str]:
    """Split text into lowercased word tokens. Keeps CamelCase tokens intact
    because exception class names like PaymentGatewayTimeout are valuable
    search terms.
    """
    # Capture either CamelCase identifiers (kept as is) or plain word runs.
    raw = re.findall(r"[A-Z][a-zA-Z0-9]+|[a-zA-Z][a-zA-Z0-9_]+", text)
    return raw


def extract_keywords(text: str, *, max_keywords: int = 8) -> list[str]:
    """Pull a small set of high signal keywords from an incident summary.

    Returns at most max_keywords tokens in frequency order. CamelCase tokens
    are preserved because exception types and service names are CamelCase by
    convention.
    """
    if not text:
        return []
    tokens = _tokenize(text)
    keep: list[str] = []
    for tok in tokens:
        # Keep CamelCase identifiers verbatim, they are usually very specific.
        if re.match(r"[A-Z][a-z]+[A-Z]", tok):
            keep.append(tok)
            continue
        low = tok.lower()
        if len(low) < 3:
            continue
        if low in _STOPWORDS:
            continue
        keep.append(low)
    counts = Counter(keep)
    # Sort by frequency desc, then by first occurrence to keep it deterministic.
    order_index: dict[str, int] = {}
    for i, t in enumerate(keep):
        order_index.setdefault(t, i)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], order_index[kv[0]]))
    return [t for t, _ in ranked[:max_keywords]]


def extract_stack_signals(stack_trace: str) -> list[str]:
    """Pull exception type names and module names from a stack trace.

    Returns CamelCase exception type names first because they are the most
    discriminating Graph search terms, followed by lowercased module name
    leaves.
    """
    if not stack_trace:
        return []
    signals: list[str] = []
    seen: set[str] = set()

    # Exception class names, conventionally CamelCase and often ending in
    # Error / Exception / Timeout / Failure but we do not require the suffix.
    for match in re.findall(r"\b([A-Z][a-zA-Z0-9]*[A-Z][a-zA-Z0-9]*)\b", stack_trace):
        if match in seen:
            continue
        if match.lower() in _STACK_NOISE:
            continue
        seen.add(match)
        signals.append(match)

    # Module name leaves from "from x.y.z import foo" or "x/y/z.py".
    for path in re.findall(r"([a-zA-Z_][a-zA-Z0-9_]+)\.py", stack_trace):
        leaf = path.lower()
        if leaf in _STACK_NOISE or leaf in seen:
            continue
        seen.add(leaf)
        signals.append(leaf)

    return signals


def build_search_queries(summary: str, stack_trace: str, *, max_queries: int = 5) -> list[str]:
    """Combine summary keywords and stack signals into Graph search queries.

    The first query is always the strongest stack signal if present, then a
    summary led query, then narrower combinations. Order matters because the
    agent stops at max_queries.
    """
    keywords = extract_keywords(summary)
    stack = extract_stack_signals(stack_trace)

    queries: list[str] = []
    seen_q: set[str] = set()

    def _push(q: str) -> None:
        q = q.strip()
        if not q or q in seen_q:
            return
        seen_q.add(q)
        queries.append(q)

    if stack:
        _push(stack[0])
    if keywords:
        _push(" ".join(keywords[:3]))
    if stack and keywords:
        _push(f"{stack[0]} {keywords[0]}")
    for s in stack[1:3]:
        _push(s)
    for k in keywords[3:5]:
        _push(k)

    return queries[:max_queries]
