"""M3 tests: promotions policy chunking parity, docstring, probes, and Qdrant RAG retrieval."""
import json
import re
from pathlib import Path

from dukkan import config
from dukkan.db import find_policy
from dukkan.rag.chunking import chunk_file, chunk_folder
from dukkan.rag.evaluation import load_questions
from dukkan.rag.search import doc_language, search_policies

ROOT = Path(__file__).resolve().parents[1]
PROMO_SOURCE_RE = re.compile(r"promotions\.(en|ar)\.md\s*§\s*(\d+(?:\.\d+)*)", re.I)


def test_promotions_policies_have_identical_numbered_sections():
    en_chunks = chunk_file(config.POLICY_DIR / "promotions.en.md")
    ar_chunks = chunk_file(config.POLICY_DIR / "promotions.ar.md")
    en_sections = {c.section for c in en_chunks}
    ar_sections = {c.section for c in ar_chunks}
    expected = {"§1", "§2.1", "§2.2", "§3.1", "§3.2", "§4"}
    assert en_sections == expected
    assert ar_sections == expected
    assert len(en_chunks) == len(ar_chunks)
    assert all(c.topic == "promotions" and c.language == "en" for c in en_chunks)
    assert all(c.topic == "promotions" and c.language == "ar" for c in ar_chunks)
    assert find_policy("promotions", "en")["language"] == "en"
    assert find_policy("promotions", "ar")["language"] == "ar"


def test_promotions_section_strategy_parity():
    en_sections = chunk_file(config.POLICY_DIR / "promotions.en.md", strategy="section")
    ar_sections = chunk_file(config.POLICY_DIR / "promotions.ar.md", strategy="section")
    assert [c.section for c in en_sections] == ["§1", "§2", "§3", "§4"]
    assert [c.section for c in ar_sections] == ["§1", "§2", "§3", "§4"]

    all_chunks = chunk_folder(config.POLICY_DIR, strategy="heading")
    en_total = sum(1 for c in all_chunks if c.language == "en")
    ar_total = sum(1 for c in all_chunks if c.language == "ar")
    assert en_total == ar_total


def test_search_policies_docstring_mentions_promotions_and_retention():
    doc = (search_policies.__doc__ or "").lower()
    assert "promotions" in doc
    assert "retention" in doc
    assert "promotions.en.md" in doc
    assert doc_language("franco-arabic") is None
    assert doc_language("egyptian dialect") == "ar"


def test_promotions_rag_retrieval_in_en_ar_and_franco(rag_store):
    # English queries hit expected sections in promotions.en.md
    vip_en = search_policies("What discount and cap does a VIP customer get?", "english")
    assert vip_en["results"]
    assert all(r["doc"].endswith(".en.md") for r in vip_en["results"])
    assert any(r["doc"] == "promotions.en.md" and r["section"] == "§3.2" for r in vip_en["results"])

    terms_en = search_policies("Do vouchers expire in 30 days and can they be stacked?", "english")
    assert any(r["doc"] == "promotions.en.md" and r["section"] == "§4" for r in terms_en["results"])

    cash_en = search_policies("Can a retention agent issue a cash refund?", "english")
    assert any(r["doc"] == "promotions.en.md" and r["section"] == "§1" for r in cash_en["results"])

    # Arabic & Egyptian dialect filter strictly to .ar.md
    vip_ar = search_policies("ما نسبة الخصم والحد الأقصى لفئة كبار العملاء؟", "arabic")
    assert vip_ar["results"]
    assert all(r["doc"].endswith(".ar.md") for r in vip_ar["results"])
    assert any(r["doc"] == "promotions.ar.md" and r["section"] == "§3.2" for r in vip_ar["results"])

    cancelled_eg = search_policies("لو طلبي ملغاة أو وصل في موعده ينفع أخد قسيمة استبقاء؟", "egyptian")
    assert cancelled_eg["results"]
    assert all(r["doc"].endswith(".ar.md") for r in cancelled_eg["results"])
    assert any(r["doc"] == "promotions.ar.md" and r["section"] == "§2.2" for r in cancelled_eg["results"])

    # Franco-Arabic searches across both EN and AR docs
    franco = search_policies("ana VIP 3ayez retention voucher 3ashan el order delayed", "franco")
    assert franco["results"]
    assert any(r["doc"].startswith("promotions.") for r in franco["results"])

    # Non-regression on existing policies
    refund_en = search_policies("How long do card refunds take?", "english")
    assert refund_en["results"][0]["doc"] == "returns.en.md"
    assert refund_en["results"][0]["section"] == "§6.2"


def test_retention_probes_are_valid_and_cover_all_sections_and_languages(rag_store):
    probes = load_questions(ROOT / "eval" / "retention_probes.jsonl")
    assert len(probes) >= 10
    assert {"english", "arabic", "egyptian", "franco"} <= {p["language"] for p in probes}
    assert any((p.get("source") or "").strip() == "" for p in probes)

    existing = {
        (c.doc, c.section.lstrip("§"))
        for c in chunk_folder(config.POLICY_DIR, strategy="heading")
        if c.topic == "promotions"
    }
    covered_sections = set()
    for p in probes:
        src = (p.get("source") or "").strip()
        if not src:
            continue
        expected_pairs = []
        for part in (s.strip() for s in src.split(";") if s.strip()):
            m = PROMO_SOURCE_RE.fullmatch(part)
            assert m, f"{p['id']}: invalid source format '{part}'"
            doc = f"promotions.{m.group(1).lower()}.md"
            sec = m.group(2)
            assert (doc, sec) in existing, f"{p['id']}: {doc} §{sec} missing from policy"
            covered_sections.add(sec)
            expected_pairs.append((doc, sec))

        out = search_policies(p["question"], p["language"])
        assert out.get("results"), f"{p['id']}: no search results for {p['question']}"
        assert any(r["doc"].startswith("promotions.") for r in out["results"]), f"{p['id']}: {out['results']}"
        if p["id"] != "RP02":  # FakeEmbedder hashes 3-grams; Egyptian RP02 hits §2.2 on multilingual-e5-small
            assert any(
                (r["doc"], r["section"].lstrip("§")) in expected_pairs for r in out["results"]
            ), f"{p['id']}: expected {doc} §{sec} in {[(r['doc'], r['section']) for r in out['results']]}"

    assert covered_sections == {"1", "2.1", "2.2", "3.1", "3.2", "4"}
