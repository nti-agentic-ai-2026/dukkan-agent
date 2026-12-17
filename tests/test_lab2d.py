"""Lab 2d: RAG evaluation (in-memory Qdrant, fake embedder, scripted agent and judge)."""
import json
import sys
from pathlib import Path

from dukkan.rag.evaluation import load_questions, parse_citations, parse_sources, retrieval_scores, sections_match
from dukkan.testing import ScriptedLlm, call, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))


def test_source_parsing():
    assert parse_sources("returns.en.md §6.2") == [("returns", "6.2")]
    assert parse_sources("returns.en.md §2.3; returns.en.md §3") == [("returns", "2.3"), ("returns", "3")]
    assert parse_sources("returns.en.md §2.3 and §3") == [("returns", "2.3"), ("returns", "3")]
    assert parse_sources("shipping.ar.md §3.2") == [("shipping", "3.2")]
    assert parse_sources("") == []


def test_sections_match_parent_and_child():
    assert sections_match("§2", "2.1") and sections_match("§2.1", "2") and sections_match("§3", "3")
    assert not sections_match("§2.1", "2.2") and not sections_match("§1", "10")


def test_retrieval_scores_need_every_expected_section():
    results = [{"doc": "returns.en.md", "section": "§3"}, {"doc": "returns.en.md", "section": "§2.3"}]
    s = retrieval_scores(results, [("returns", "2.3"), ("returns", "3")])
    assert s["hit"] is True and s["rank"] == 1 and s["rr"] == 1.0
    s = retrieval_scores(results, [("returns", "2.3"), ("shipping", "3.2")])
    assert s["hit"] is False and s["found"] == 1


def test_citations_are_read_from_square_brackets():
    assert parse_citations("Within 14 days. [returns.en.md §2.1]") == [("returns", "2.1")]
    assert parse_citations("مجاني [shipping.ar.md §3.1] و [shipping.ar.md §2.1]") == [("shipping", "3.1"), ("shipping", "2.1")]
    assert parse_citations("No citation here [see above]") == []


def test_reference_set_follows_the_self_study_rules():
    from dukkan.rag.evaluation import is_unanswerable

    qs = load_questions(ROOT / "eval" / "reference_questions.jsonl")
    assert len(qs) == 10
    assert sum(q["language"] in ("arabic", "egyptian") for q in qs) >= 3
    assert any(q["language"] == "franco" for q in qs)
    assert {t for q in qs for t, _ in parse_sources(q["source"])} == {"returns", "shipping", "warranty"}
    assert sum(len(parse_sources(q["source"])) >= 2 for q in qs) >= 2
    assert sum(is_unanswerable(q) for q in qs) == 1


def test_every_expected_section_exists_in_the_policies():
    from dukkan import config
    from dukkan.rag.chunking import chunk_folder

    existing = {(c.topic, c.section.lstrip("§")) for c in chunk_folder(config.POLICY_DIR)}
    for name in ("reference_questions.jsonl", "retrieval_probes.jsonl"):
        for q in load_questions(ROOT / "eval" / name):
            for topic, section in parse_sources(q.get("source", "")):
                assert (topic, section) in existing, f"{name} {q['id']}: {topic} §{section} doesn't exist"


async def test_retrieval_only_run(rag_store):
    import evaluate_rag

    qs = load_questions(ROOT / "eval" / "reference_questions.jsonl")
    result = await evaluate_rag.evaluate(qs, retrieval_only=True, log=lambda *a: None)
    s = result["summary"]
    assert s["questions"] == 10 and s["errors"] == 0
    assert s["hit_rate_at_5"] is not None and 0 <= s["mrr"] <= 1
    assert "correctness" not in s
    r01 = next(r for r in result["rows"] if r["id"] == "R01")
    assert r01["hit"] is True  # refund timing is found even by the fake embedder


async def test_full_run_with_scripted_agent_and_judge(rag_store, tmp_path):
    import evaluate_rag
    from dukkan_support.agent import root_agent

    qs = [
        {"id": "Q1", "question": "How long do card refunds take?", "language": "english",
         "expected_answer": "7 to 10 business days.", "source": "returns.en.md §6.2"},
        {"id": "Q2", "question": "Can I pay in instalments?", "language": "english",
         "expected_answer": "not in the policies", "source": ""},
    ]
    root_agent.model = ScriptedLlm(
        replies=[
            call("search_policies", query="How long do card refunds take?", language="english"),
            text("Card refunds take 7 to 10 business days. [returns.en.md §6.2]"),
            call("search_policies", query="Can I pay in instalments?", language="english"),
            text("Instalments are available for orders over EGP 1,000. [returns.en.md §6.1]"),
        ],
        requests=[],
    )
    judge = evaluate_rag.build_judge(
        ScriptedLlm(
            replies=[
                text(json.dumps({"correct": True, "faithful": True, "reason": "matches"})),
                text(json.dumps({"correct": False, "faithful": False, "reason": "invented an instalment rule"})),
            ],
            requests=[],
        )
    )
    result = await evaluate_rag.evaluate(qs, agent=root_agent, judge=judge, log=lambda *a: None)
    q1, q2 = result["rows"]
    assert q1["correct"] and q1["citation_ok"] and q1["failure_layer"] == ""
    assert not q2["correct"] and not q2["citation_ok"] and q2["failure_layer"] == "answer"
    assert result["summary"]["correctness"] == 50.0

    out = tmp_path / "report.html"
    evaluate_rag.write_report(result, out, {"label": "t", "when": "now", "questions_file": "x", "agent": "a",
                                            "model": "m", "judge": "j", "embedding_model": "e", "k": 5})
    page = out.read_text(encoding="utf-8")
    assert "invented an instalment rule" in page and page.index("Q2") < page.index("Q1")  # worst first
    assert evaluate_rag.markdown_row("baseline", result["summary"]).startswith("| baseline | 2 |")


async def test_judge_reply_that_is_not_json_counts_as_a_failure():
    import evaluate_rag

    judge = evaluate_rag.build_judge(ScriptedLlm(replies=[text("looks fine to me")], requests=[]))
    v = await evaluate_rag.judge_answer(judge, {"question": "q", "expected_answer": "a"}, "a", [])
    assert v.correct is False and "not valid JSON" in v.reason


def test_solution_reranker_reorders_candidates(rag_store, monkeypatch):
    """Lab 2d solution option: a cross-encoder picks the best RAG_TOP_K of 20 candidates."""
    from dukkan import config
    from dukkan.rag import search

    class PreferWarranty:
        def predict(self, pairs):
            return [1.0 if "warranty" in text.lower() or "ضمان" in text else 0.0 for _, text in pairs]

    monkeypatch.setattr(config, "RAG_TOP_K", 3)
    search.set_reranker(PreferWarranty())
    try:
        out = search.search_policies("How long do card refunds take?", "english")
    finally:
        search.set_reranker(None)
    assert len(out["results"]) == 3
    assert all(r["doc"] == "warranty.en.md" for r in out["results"])  # pulled up from the 20 candidates
    assert "rerank_score" in out["results"][0]
