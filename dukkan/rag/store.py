"""Connect to Qdrant and create the policy collection."""
from __future__ import annotations

import atexit

from qdrant_client import QdrantClient, models

from dukkan import config

_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    """One Qdrant client per process.

    - Default: the Qdrant server from docker compose (QDRANT_URL).
    - USE_QDRANT_MEMORY=true: Qdrant inside Python, data kept in data/qdrant_local/.
      Only one program at a time can open that folder: stop adk web before
      running ingest or the evaluation, and the other way round.
    """
    global _client
    if _client is None:
        if config.USE_QDRANT_MEMORY:
            config.QDRANT_LOCAL_PATH.mkdir(parents=True, exist_ok=True)
            _client = QdrantClient(path=str(config.QDRANT_LOCAL_PATH))
        else:
            _client = QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY, timeout=10)
        atexit.register(_close)
    return _client


def _close() -> None:
    # Close cleanly at exit; the local mode otherwise prints a noisy error on shutdown.
    if _client is not None:
        try:
            _client.close()
        except Exception:
            pass


def set_client(client: QdrantClient | None) -> None:
    """Replace the client, e.g. with QdrantClient(":memory:") in tests."""
    global _client
    _client = client


def where() -> str:
    """Where the data lives, for messages."""
    return f"local folder {config.QDRANT_LOCAL_PATH}" if config.USE_QDRANT_MEMORY else config.QDRANT_URL


def _is_local(client: QdrantClient) -> bool:
    from qdrant_client.local.qdrant_local import QdrantLocal

    return isinstance(getattr(client, "_client", None), QdrantLocal)


def recreate_collection(name: str, dimension: int) -> None:
    client = get_client()
    if client.collection_exists(name):
        client.delete_collection(name)
    client.create_collection(
        collection_name=name,
        vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
    )
    if not _is_local(client):  # payload indexes are a server feature
        for field in ("language", "topic", "doc"):
            client.create_payload_index(name, field_name=field, field_schema=models.PayloadSchemaType.KEYWORD)
