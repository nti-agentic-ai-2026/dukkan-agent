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
    # Franco-Arabic and mixed messages: search both languages.
    "franco": None, "mixed": None,
}


def doc_language(language: str) -> str | None:
    """'egyptian' -> 'ar', 'english' -> 'en', 'franco' -> None (search both)."""
    return LANGUAGE_TO_DOC.get((language or "").strip().lower())


def search_policies(query: str, language: str) -> dict:
    """Search Dukkan's returns, shipping and warranty policies.

    Use this for every question about returns, refunds, exchanges, shipping
    fees, delivery times or warranty. Answer only from the results.

    query: the customer's question, in their own words.
    language: the customer's language: english, arabic, egyptian, franco or mixed.

    Returns up to 5 results, each with the policy text, the file ("doc") and
    the section, for example doc "returns.en.md" and section "§2.1". Cite every
    answer as [doc section], e.g. [returns.en.md §2.1]. If "results" is empty,
    the policies don't cover the question: say so, and offer a ticket.
    """
    
    # 1. Map the customer's language to the documents' language
    lang = doc_language(language)          # "en", "ar", or None

    # 2. Filter only when we know the language
    query_filter = None
    if lang:
        query_filter = models.Filter(must=[models.FieldCondition(
            key="language", match=models.MatchValue(value=lang))])

    # 3. Embed + search, with errors returned as data
    try:
        hits = get_client().query_points(
            collection_name=config.QDRANT_COLLECTION,
            query=get_embedder().embed_query(query),
            query_filter=query_filter,
            limit=config.RAG_TOP_K,
            with_payload=True,
        ).points
    except Exception as e:
        return {"error": f"Policy search failed: {e}"}

    # 4. Nothing good enough? Say so honestly
    if not hits or hits[0].score < config.RAG_SCORE_THRESHOLD:
        return {"results": [], "note": "no relevant policy found"}

    # 5. Keep only the hits above the threshold
    return {"results": [
        {
            "text": h.payload["text"],
            "doc": h.payload["doc"],
            "section": h.payload["section"],
            "score": round(h.score, 3),
        }
        for h in hits
        if h.score >= 0.2
    ]}

