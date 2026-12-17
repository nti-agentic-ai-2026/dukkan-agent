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


@pytest.fixture
def voucher_dir(tmp_path, monkeypatch):
    """Send retention vouchers to a temporary folder so tests never touch data/vouchers/."""
    from dukkan import config, retention_tools

    monkeypatch.setattr(config, "VOUCHER_DIR", tmp_path)
    monkeypatch.setattr(retention_tools, "VOUCHER_DIR", tmp_path)
    return tmp_path


@pytest.fixture(scope="session", autouse=True)
def mcp_server_url(tmp_path_factory):
    """Lab 3b: run the Dukkan MCP server over Streamable HTTP on a free port for the whole test run,
    with return requests stored in a temporary database."""
    import socket
    import threading
    import time

    import uvicorn

    from dukkan import config

    config.REQUESTS_DB_PATH = tmp_path_factory.mktemp("mcp") / "requests.db"
    from mcp_server.server import mcp

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    server = uvicorn.Server(uvicorn.Config(mcp.streamable_http_app(stateless_http=True), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    config.MCP_SERVER_URL = f"http://127.0.0.1:{port}/mcp"
    yield config.MCP_SERVER_URL
    server.should_exit = True
