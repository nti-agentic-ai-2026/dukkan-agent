"""Check your laptop for Session 2, and download the embedding model.

Run from the repo root with the virtual environment active:
    python scripts/check_session2.py

It checks the new packages, Qdrant, the embedding model (downloading it the
first time, about 0.5 GB), your team's evaluation questions and whether the
policies have been ingested. Run it the day before Session 2 on a good network.
"""
from __future__ import annotations

import importlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

results: list[bool] = []


def report(ok: bool, label: str, hint: str = "") -> bool:
    results.append(ok)
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + ("" if ok or not hint else f"\n        -> {hint}"))
    return ok


def note(label: str, hint: str = "") -> None:
    print(f"[NOTE] {label}" + (f"\n        -> {hint}" if hint else ""))


def check_packages():
    for mod in ("qdrant_client", "sentence_transformers", "langgraph", "langchain", "langchain_litellm"):
        try:
            importlib.import_module(mod)
            report(True, f"{mod} installed")
        except Exception as e:
            report(False, f"{mod} installed", f"pip install -r requirements.txt  ({type(e).__name__}: {e})")


def check_qdrant():
    from dukkan import config
    from dukkan.rag.store import get_client, where

    if config.USE_QDRANT_MEMORY:
        note("USE_QDRANT_MEMORY=true: Qdrant runs inside Python (no Docker needed)", f"data folder: {config.QDRANT_LOCAL_PATH}")
    elif shutil.which("docker") is None and "localhost" in config.QDRANT_URL:
        report(False, "Docker installed", "Install Docker Desktop, or set USE_QDRANT_MEMORY=true in .env")
        return None
    try:
        client = get_client()
        client.get_collections()
        report(True, f"Qdrant reachable at {where()}")
        return client
    except Exception as e:
        report(
            False,
            f"Qdrant reachable at {where()}",
            "Start it: docker compose up -d qdrant  (Docker Desktop must be running). "
            f"No Docker? Set USE_QDRANT_MEMORY=true in .env.  [{type(e).__name__}]",
        )
        return None


def check_embedding_model():
    from dukkan import config

    print(f"       Loading {config.EMBEDDING_MODEL} (downloads the first time)...")
    try:
        from dukkan.rag.embeddings import get_embedder

        emb = get_embedder()
        en = emb.embed_query("How long do card refunds take?")
        ar = emb.embed_query("كم يستغرق استرداد المبلغ على البطاقة؟")
        other = emb.embed_query("The courier tries to deliver twice.")
        same = sum(a * b for a, b in zip(en, ar))
        diff = sum(a * b for a, b in zip(en, other))
        report(True, f"Embedding model loaded ({emb.dimension} dimensions)")
        report(
            same > diff,
            f"English and Arabic versions of a question are closer ({same:.2f}) than an unrelated sentence ({diff:.2f})",
            "The model does not handle Arabic well. Check EMBEDDING_MODEL in .env.",
        )
    except Exception as e:
        report(False, "Embedding model loaded", f"Check your network and EMBEDDING_MODEL in .env. [{type(e).__name__}: {e}]")


def check_collection(client):
    from dukkan import config

    if client is None:
        return
    if not client.collection_exists(config.QDRANT_COLLECTION):
        note(f"Collection '{config.QDRANT_COLLECTION}' not created yet", "That's fine before Lab 2a. In the lab: python -m dukkan.rag.ingest")
        return
    n = client.count(config.QDRANT_COLLECTION).count
    report(n > 0, f"Collection '{config.QDRANT_COLLECTION}' has {n} chunks", "Run: python -m dukkan.rag.ingest")


def check_eval_set():
    from dukkan.rag.evaluation import is_unanswerable, load_questions, parse_sources

    path = ROOT / "eval" / "rag_questions.jsonl"
    if not path.exists():
        note("No team evaluation set at eval/rag_questions.jsonl", "Self-study task E2. Lab 2d falls back to eval/reference_questions.jsonl.")
        return
    try:
        qs = load_questions(path)
    except SystemExit as e:
        report(False, "eval/rag_questions.jsonl is valid JSON Lines", str(e))
        return
    langs = [q["language"] for q in qs]
    topics = {t for q in qs for t, _ in parse_sources(q.get("source", ""))}
    report(len(qs) >= 10, f"eval/rag_questions.jsonl has {len(qs)} questions (10 wanted)")
    report(sum(l in ("arabic", "egyptian") for l in langs) >= 3, "At least 3 Arabic or Egyptian questions",
           "language must be one of: english, arabic, egyptian, franco, mixed")
    report("franco" in langs, "At least 1 Franco-Arabic question")
    report(topics >= {"returns", "shipping", "warranty"}, f"All three policies covered (found: {', '.join(sorted(topics)) or 'none'})",
           'source must look like "returns.en.md §6.2"')
    report(sum(len(parse_sources(q.get("source", ""))) >= 2 for q in qs) >= 2, "At least 2 questions that need two sections",
           'Write both: "returns.en.md §2.3; returns.en.md §3"')
    report(sum(is_unanswerable(q) for q in qs) >= 1, 'At least 1 question the policies don\'t answer (expected_answer "not in the policies")')


def main():
    print("Session 2 check\n")
    check_packages()
    client = check_qdrant()
    check_embedding_model()
    check_collection(client)
    check_eval_set()
    ok = sum(results)
    print(f"\n{ok}/{len(results)} checks passed.")
    sys.exit(0 if ok == len(results) else 1)


if __name__ == "__main__":
    main()
