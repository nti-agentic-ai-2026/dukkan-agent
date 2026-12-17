import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agents"))


@pytest.fixture
def ticket_dir(tmp_path, monkeypatch):
    """Send tickets to a temporary folder so tests never touch data/tickets/."""
    import dukkan.db as db

    monkeypatch.setattr(db, "TICKET_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def rag_store(monkeypatch):
    """An in-memory Qdrant with the policies ingested by a fake embedder.

    No Docker, no model download. RAG_SCORE_THRESHOLD is lowered because the
    fake embedder's scores are much lower than a real model's.
    """
    from qdrant_client import QdrantClient

    from dukkan import config
    from dukkan.rag import embeddings, store
    from dukkan.rag.ingest import ingest
    from dukkan.testing import FakeEmbedder

    monkeypatch.setattr(config, "USE_QDRANT_MEMORY", False)
    monkeypatch.setattr(config, "RAG_SCORE_THRESHOLD", 0.05)
    store.set_client(QdrantClient(":memory:"))
    embeddings.set_embedder(FakeEmbedder())
    summary = ingest(quiet=True)
    yield summary
    store.set_client(None)
    embeddings.set_embedder(None)


@pytest.fixture
def returns_dir(tmp_path, monkeypatch):
    """Send return requests to a temporary folder."""
    import dukkan.db as db

    monkeypatch.setattr(db, "RETURNS_DIR", tmp_path)
    return tmp_path
