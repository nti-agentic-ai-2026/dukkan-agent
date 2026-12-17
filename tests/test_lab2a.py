"""Lab 2a: chunking, ingestion and the search_policies tool (no Docker, no keys)."""
from pathlib import Path

from dukkan import config
from dukkan.rag.chunking import chunk_file, chunk_folder
from dukkan.testing import ScriptedLlm, call, run_turns, text


def test_chunks_carry_metadata_for_filtering_and_citing():
    chunks = chunk_file(config.POLICY_DIR / "returns.en.md")
    by_section = {c.section: c for c in chunks}
    assert {"§1", "§2.1", "§2.2", "§2.3", "§3", "§6.2"} <= set(by_section)
    c = by_section["§6.2"]
    assert (c.doc, c.topic, c.language) == ("returns.en.md", "returns", "en")
    assert c.citation == "returns.en.md §6.2"
    assert "7 to 10 business days" in c.text
    assert "Refunds" in c.text  # the heading path is kept in the chunk text


def test_document_title_and_empty_parent_headings_are_skipped():
    chunks = chunk_file(config.POLICY_DIR / "returns.en.md")
    assert all(c.section for c in chunks)
    assert "§2" not in {c.section for c in chunks}  # "2. Time limits" has no text of its own


def test_section_strategy_makes_fewer_bigger_chunks():
    heading = chunk_folder(config.POLICY_DIR, "heading")
    section = chunk_folder(config.POLICY_DIR, "section")
    assert len(section) < len(heading)
    s2 = next(c for c in section if c.doc == "returns.en.md" and c.section == "§2")
    assert "14 days" in s2.text and "30 days" in s2.text


def test_both_languages_are_ingested(rag_store):
    assert rag_store["by_language"]["en"] == rag_store["by_language"]["ar"]
    assert rag_store["count"] == sum(rag_store["by_doc"].values())


def test_search_filters_by_language(rag_store):
    from dukkan.rag.search import search_policies

    en = search_policies("How long do card refunds take?", "english")
    assert en["results"] and all(r["doc"].endswith(".en.md") for r in en["results"])
    assert en["results"][0]["doc"] == "returns.en.md" and en["results"][0]["section"] == "§6.2"

    ar = search_policies("هل الشحن مجاني للإسكندرية؟", "egyptian")
    assert ar["results"] and all(r["doc"].endswith(".ar.md") for r in ar["results"])


def test_franco_searches_both_languages():
    from dukkan.rag.search import doc_language

    assert doc_language("franco") is None and doc_language("mixed") is None
    assert doc_language("egyptian") == "ar" and doc_language("english") == "en"


def test_low_scores_mean_no_result(rag_store, monkeypatch):
    from dukkan.rag.search import search_policies

    monkeypatch.setattr(config, "RAG_SCORE_THRESHOLD", 0.99)
    assert search_policies("Do you sell iPhones in Saudi Arabia?", "english") == {
        "results": [],
        "note": "no relevant policy found",
    }


def test_search_returns_error_dict_when_qdrant_is_missing(monkeypatch):
    from qdrant_client import QdrantClient

    from dukkan.rag import embeddings, store
    from dukkan.rag.search import search_policies
    from dukkan.testing import FakeEmbedder

    store.set_client(QdrantClient(":memory:"))  # empty: no collection
    embeddings.set_embedder(FakeEmbedder())
    try:
        assert "error" in search_policies("refund", "english")
    finally:
        store.set_client(None)
        embeddings.set_embedder(None)


def _tool_responses(events, name):
    return [
        p.function_response.response
        for ev in events
        for p in (ev.content.parts if ev.content else []) or []
        if p.function_response and p.function_response.name == name
    ]


async def test_agent_uses_search_policies_not_the_old_tool(rag_store):
    from dukkan_support.agent import root_agent

    names = [getattr(t, "name", getattr(t, "__name__", "")) for t in root_agent.tools]
    assert "search_policies" in names and "get_return_policy" not in names

    root_agent.model = ScriptedLlm(
        replies=[
            call("search_policies", query="How long does a refund take to reach my card?", language="english"),
            text("Card refunds take 7 to 10 business days. [returns.en.md §6.2]"),
        ],
        requests=[],
    )
    events, _, _ = await run_turns(root_agent, ["How long does a refund take to reach my card?"])
    results = _tool_responses(events, "search_policies")[0]["results"]
    assert results[0]["section"] == "§6.2"


async def test_stretch_order_is_remembered_in_session_state(rag_store):
    from dukkan_support.agent import root_agent

    llm = ScriptedLlm(
        replies=[call("get_order_status", order_id="dk 10490"), text("Delivered."), text("Yes, within 14 days.")],
        requests=[],
    )
    root_agent.model = llm
    events, sid, service = await run_turns(root_agent, ["Where is DK 10490?", "and can I return it?"])
    session = await service.get_session(app_name="test", user_id="u1", session_id=sid)
    assert session.state["current_order"] == "DK-10490"
    # The second turn's instruction now names the order, so the model can use it.
    assert "DK-10490" in llm.requests[-1].config.system_instruction


def test_local_mode_keeps_data_between_programs(tmp_path, monkeypatch):
    """USE_QDRANT_MEMORY=true: ingest in one program, search from another (adk web)."""
    from dukkan.rag import embeddings, store
    from dukkan.rag.ingest import ingest
    from dukkan.testing import FakeEmbedder

    monkeypatch.setattr(config, "USE_QDRANT_MEMORY", True)
    monkeypatch.setattr(config, "QDRANT_LOCAL_PATH", tmp_path / "qdrant_local")
    embeddings.set_embedder(FakeEmbedder())
    store.set_client(None)
    try:
        n = ingest(quiet=True)["count"]
        store.get_client().close()
        store.set_client(None)  # a new program opens the same folder
        assert store.get_client().count(config.QDRANT_COLLECTION).count == n
    finally:
        store.get_client().close()
        store.set_client(None)
        embeddings.set_embedder(None)
