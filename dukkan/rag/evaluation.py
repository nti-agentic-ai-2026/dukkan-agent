"""Shared helpers for scoring retrieval: reading evaluation sets and matching sources.

A question's "source" names the policy sections that contain its answer:
    "returns.en.md §6.2"
    "returns.en.md §2.3; returns.en.md §3"     (answer needs two sections)
    ""                                         (not in the policies)
The language part of the file name is ignored when matching, so an Arabic
chunk of returns §6.2 counts for an expected "returns.en.md §6.2".
A section also matches its parent or child: §2 contains §2.1 and the other way round,
so the scores stay comparable when you change the chunking.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SOURCE_RE = re.compile(r"(returns|shipping|warranty)(?:\.(?:en|ar))?(?:\.md)?\s*§\s*(\d+(?:\.\d+)*)", re.I)
BARE_SECTION_RE = re.compile(r"§\s*(\d+(?:\.\d+)*)")
NOT_IN_POLICIES = "not in the policies"


def load_questions(path: Path) -> list[dict]:
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise SystemExit(f"{path}, line {n}: not valid JSON ({e.msg}). One JSON object per line.")
        missing = {"id", "question", "language"} - set(row)
        if missing:
            raise SystemExit(f"{path}, line {n}: missing {', '.join(sorted(missing))}")
        rows.append(row)
    return rows


def parse_sources(source: str) -> list[tuple[str, str]]:
    """'returns.en.md §2.3; returns.en.md §3' -> [('returns', '2.3'), ('returns', '3')].

    A bare '§3' after a file name belongs to that file: 'returns.en.md §2.3 and §3'.
    """
    out: list[tuple[str, str]] = []
    topic = None
    for token in re.split(r"[;,]|\band\b|\+", source or ""):
        m = SOURCE_RE.search(token)
        if m:
            topic = m.group(1).lower()
            out.append((topic, m.group(2)))
            continue
        b = BARE_SECTION_RE.search(token)
        if b and topic:
            out.append((topic, b.group(1)))
    return out


def is_unanswerable(question: dict) -> bool:
    return (question.get("expected_answer", "").strip().lower() == NOT_IN_POLICIES) or not parse_sources(
        question.get("source", "")
    )


def sections_match(a: str, b: str) -> bool:
    a, b = a.lstrip("§"), b.lstrip("§")
    return a == b or a.startswith(b + ".") or b.startswith(a + ".")


def matches(result: dict, expected: tuple[str, str]) -> bool:
    """Does one search result (doc + section) match one expected (topic, section)?"""
    topic = result.get("topic") or result.get("doc", "").split(".")[0]
    return topic == expected[0] and sections_match(result.get("section", ""), expected[1])


def retrieval_scores(results: list[dict], expected: list[tuple[str, str]], k: int = 5) -> dict:
    """Hit rate at k (all expected sections in the top k) and reciprocal rank of the first hit."""
    top = results[:k]
    found = [any(matches(r, e) for r in top) for e in expected]
    first = next((i + 1 for i, r in enumerate(results) if any(matches(r, e) for e in expected)), None)
    return {
        "hit": all(found) if expected else None,
        "found": sum(found),
        "expected": len(expected),
        "rr": (1.0 / first) if first else 0.0,
        "rank": first,
    }


CITATION_RE = re.compile(r"\[([^\]]*§[^\]]*)\]")


def parse_citations(answer: str) -> list[tuple[str, str]]:
    """Every [returns.en.md §2.1]-style citation in an answer, as (topic, section) pairs."""
    out = []
    for inside in CITATION_RE.findall(answer or ""):
        out.extend(parse_sources(inside))
    return out
