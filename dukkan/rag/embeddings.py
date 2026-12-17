"""Turn text into vectors with a multilingual embedding model.

The model runs on your laptop (no API key, no per-call cost). It is
downloaded from Hugging Face the first time and cached after that; run
python scripts/check_session2.py once before class to download it.

E5 models expect a prefix: "query: " for questions and "passage: " for the
chunks being searched. Without it, retrieval gets noticeably worse.
"""
from __future__ import annotations

from typing import Protocol

from dukkan import config


class Embedder(Protocol):
    name: str
    dimension: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # imported here: slow to load

        self.name = model_name
        self._model = SentenceTransformer(model_name)
        self.dimension = self._model.get_sentence_embedding_dimension()
        is_e5 = "e5" in model_name.lower()
        self._query_prefix = "query: " if is_e5 else ""
        self._doc_prefix = "passage: " if is_e5 else ""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, prompt=self._doc_prefix, normalize_embeddings=True, batch_size=16)
        return [v.tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        return self._model.encode([text], prompt=self._query_prefix, normalize_embeddings=True)[0].tolist()


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    """The embedder for this process, loaded once (the model takes seconds to load)."""
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformerEmbedder(config.EMBEDDING_MODEL)
    return _embedder


def set_embedder(embedder: Embedder | None) -> None:
    """Replace the embedder, e.g. with a small fake one in tests."""
    global _embedder
    _embedder = embedder
