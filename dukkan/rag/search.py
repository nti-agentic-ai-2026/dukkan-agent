"""Lab 2a: search the policy chunks in Qdrant.

search_policies is an ADK tool: the agent calls it with the customer's
question and language, and answers only from what it returns.
"""
from __future__ import annotations

from qdrant_client import models

from dukkan import config
from dukkan.rag.embeddings import get_embedder
from dukkan.rag.store import get_client

# The Lab 1b extractor labels a message's language as english, arabic,
# egyptian, franco or mixed. The policy files exist in "en" and "ar".
LANGUAGE_TO_DOC = {
    "en": "en", "english": "en",
    "ar": "ar", "arabic": "ar", "egyptian": "ar",
    "egyptian dialect": "ar", "egyptian arabic": "ar",
    # Franco-Arabic and mixed messages: search both languages.
    "franco": None, "franco-arabic": None, "mixed": None,
}


_reranker = None


def get_reranker():
    """Lab 2d: the cross-encoder, loaded once. Tests replace it with set_reranker()."""
    global _reranker
    if _reranker is None and config.RAG_RERANK_MODEL:
        from sentence_transformers import CrossEncoder

        _reranker = CrossEncoder(config.RAG_RERANK_MODEL)
    return _reranker


def set_reranker(reranker) -> None:
    global _reranker
    _reranker = reranker


def doc_language(language: str) -> str | None:
    """'egyptian' -> 'ar', 'english' -> 'en', 'franco' -> None (search both)."""
    return LANGUAGE_TO_DOC.get((language or "").strip().lower())


def search_policies(query: str, language: str) -> dict:
    """Search Dukkan's returns, shipping, warranty, and promotions/retention policies.

    Use this for every question about returns, refunds, exchanges, shipping
    fees, delivery times, warranty, loyalty tiers (Standard/VIP), promos, or
    retention discount vouchers for late/delayed orders. Answer only from the results.

    query: the customer's question, in their own words.
    language: the customer's language: english, arabic, egyptian, franco or mixed.

    Returns up to 5 results, each with the policy text, the file ("doc") and
    the section, for example doc "returns.en.md" or "promotions.en.md" and
    section "§2.1". Cite every answer as [doc section], e.g. [returns.en.md §2.1]
    or [promotions.en.md §3.2]. If "results" is empty, the policies don't cover
    the question: say so, and offer a ticket.
    """
    lang = doc_language(language)
    query_filter = None
    if lang:
        query_filter = models.Filter(must=[models.FieldCondition(key="language", match=models.MatchValue(value=lang))])

    reranker = get_reranker()
    try:
        hits = get_client().query_points(
            collection_name=config.QDRANT_COLLECTION,
            query=get_embedder().embed_query(query),
            query_filter=query_filter,
            # With a reranker, fetch more candidates and let it choose the best few.
            limit=max(config.RAG_RERANK_CANDIDATES, config.RAG_TOP_K) if reranker else config.RAG_TOP_K,
            with_payload=True,
        ).points
    except Exception as e:  # errors as data: the agent can tell the customer something went wrong
        return {"error": f"policy search is unavailable ({type(e).__name__}). Run the ingest step and check Qdrant."}

    # The "is anything relevant?" check stays on the vector score of the best hit.
    if not hits or hits[0].score < config.RAG_SCORE_THRESHOLD:
        return {"results": [], "note": "no relevant policy found"}

    results = [
        {"text": h.payload["text"], "doc": h.payload["doc"], "section": h.payload["section"], "score": round(h.score, 3)}
        for h in hits
        if h.score >= config.RAG_SCORE_THRESHOLD
    ]
    if reranker:
        rerank_scores = reranker.predict([(query, r["text"]) for r in results])
        for r, s in zip(results, rerank_scores):
            r["rerank_score"] = round(float(s), 3)
        results.sort(key=lambda r: r["rerank_score"], reverse=True)
    return {"results": results[: config.RAG_TOP_K]}
