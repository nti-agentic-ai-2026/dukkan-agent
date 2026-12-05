"""Ingest the policy files into Qdrant: chunk, embed, store.

Run from the repo root with Qdrant running:
    python -m dukkan.rag.ingest                    # chunk by heading (default)
    python -m dukkan.rag.ingest --strategy section # bigger chunks, one per top-level section

It deletes and rebuilds the collection every time, so run it again after
changing the chunking or the embedding model.
"""
from __future__ import annotations

import argparse
import sys
import time
import uuid
from collections import Counter

from qdrant_client import models

from dukkan import config
from dukkan.rag.chunking import chunk_folder
from dukkan.rag.embeddings import get_embedder
from dukkan.rag.store import get_client, recreate_collection, where


def ingest(strategy: str = "heading", collection: str | None = None, quiet: bool = False) -> dict:
    collection = collection or config.QDRANT_COLLECTION
    say = (lambda *a: None) if quiet else print

    chunks = chunk_folder(config.POLICY_DIR, strategy)
    if not chunks:
        raise SystemExit(f"No policy chunks found in {config.POLICY_DIR}")
    say(f"Chunked {len({c.doc for c in chunks})} files into {len(chunks)} chunks (strategy: {strategy}).")

    t0 = time.time()
    embedder = get_embedder()
    say(f"Embedding with {embedder.name} ({embedder.dimension} dimensions)...")
    vectors = embedder.embed_documents([c.text for c in chunks])

    recreate_collection(collection, embedder.dimension)
    points = [
        models.PointStruct(
            # A stable ID from file + section + text, so re-ingesting gives the same IDs.
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{c.citation}|{c.text}")),
            vector=v,
            payload={**c.payload(), "embedding_model": embedder.name},
        )
        for c, v in zip(chunks, vectors)
    ]
    get_client().upsert(collection_name=collection, points=points)
    count = get_client().count(collection).count

    by_doc = Counter(c.doc for c in chunks)
    say(f"Stored {count} points in '{collection}' at {where()} in {time.time() - t0:.1f}s.\n")
    say(f"{'file':<20} {'chunks':>6}")
    for doc, n in sorted(by_doc.items()):
        say(f"{doc:<20} {n:>6}")
    langs = Counter(c.language for c in chunks)
    say(f"\nBy language: " + ", ".join(f"{k}={v}" for k, v in sorted(langs.items())))
    return {"collection": collection, "count": count, "by_doc": dict(by_doc), "by_language": dict(langs)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strategy", choices=["heading", "section"], default="heading")
    ap.add_argument("--collection", default=None, help=f"default: {config.QDRANT_COLLECTION}")
    args = ap.parse_args(argv)
    try:
        ingest(args.strategy, args.collection)
    except Exception as e:  # show a hint instead of a long traceback for the usual problems
        msg = str(e)
        if "Connection refused" in msg or "ConnectError" in type(e).__name__ or "connect" in msg.lower():
            sys.exit(
                f"Could not reach Qdrant at {config.QDRANT_URL}.\n"
                "  -> Start it: docker compose up -d qdrant   (check with: docker compose ps)\n"
                "  -> No Docker? Set USE_QDRANT_MEMORY=true in .env and run this again."
            )
        if "already accessed by another instance" in msg:
            sys.exit("Another program (probably adk web) has data/qdrant_local open. Stop it and run this again.")
        raise


if __name__ == "__main__":
    main()
