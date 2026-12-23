"""Pick the embedding model: an Arabic/English retrieval test (instructor, before Session 2).

For each candidate model it ingests the policies into an in-memory Qdrant,
asks every question in eval/reference_questions.jsonl and
eval/retrieval_probes.jsonl (English, Arabic, Egyptian dialect, Franco-Arabic,
plus questions the policies don't answer), and reports:

- hit@1 and hit@5: is the expected section the first result / in the top 5?
- MRR: mean reciprocal rank of the first correct result
- the same per language group
- top-result scores for answerable vs unanswerable questions, and a suggested
  RAG_SCORE_THRESHOLD between them
- load time, embedding time and vector size

Run (downloads each model the first time; bge-m3 is about 2.2 GB):
    python scripts/embedding_retrieval_test.py
    python scripts/embedding_retrieval_test.py --models intfloat/multilingual-e5-small BAAI/bge-m3

Writes the results to docs/embedding_choice.md. Copy the chosen model into
EMBEDDING_MODEL and the suggested threshold into RAG_SCORE_THRESHOLD in
.env.example, then re-run the Lab 2a checks.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qdrant_client import QdrantClient, models  # noqa: E402

from dukkan import config  # noqa: E402
from dukkan.rag.chunking import chunk_folder  # noqa: E402
from dukkan.rag.embeddings import SentenceTransformerEmbedder  # noqa: E402
from dukkan.rag.evaluation import is_unanswerable, load_questions, parse_sources, retrieval_scores  # noqa: E402
from dukkan.rag.search import doc_language  # noqa: E402

CANDIDATES = [
    "intfloat/multilingual-e5-small",  # 118M params, 384 dims (the self-study notebook model)
    "intfloat/multilingual-e5-base",  # 278M params, 768 dims
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",  # 118M params, 384 dims
    "BAAI/bge-m3",  # 568M params, 1024 dims, about 2.2 GB
]
GROUPS = {"english": "en", "arabic": "ar", "egyptian": "ar", "franco": "franco", "mixed": "franco"}


def evaluate(model_name: str, questions: list[dict], k: int = 5) -> dict:
    t0 = time.time()
    emb = SentenceTransformerEmbedder(model_name)
    load_s = time.time() - t0

    chunks = chunk_folder(config.POLICY_DIR, "heading")
    t0 = time.time()
    vectors = emb.embed_documents([c.text for c in chunks])
    embed_s = time.time() - t0

    client = QdrantClient(":memory:")
    client.create_collection("probe", vectors_config=models.VectorParams(size=emb.dimension, distance=models.Distance.COSINE))
    client.upsert("probe", points=[models.PointStruct(id=i, vector=v, payload=c.payload()) for i, (c, v) in enumerate(zip(chunks, vectors))])

    per_group = defaultdict(list)
    answerable_scores, unanswerable_scores, rows = [], [], []
    for q in questions:
        lang = doc_language(q["language"])
        flt = models.Filter(must=[models.FieldCondition(key="language", match=models.MatchValue(value=lang))]) if lang else None
        hits = client.query_points("probe", query=emb.embed_query(q["question"]), query_filter=flt, limit=k, with_payload=True).points
        results = [{**h.payload, "score": h.score} for h in hits]
        top = hits[0].score if hits else 0.0
        if is_unanswerable(q):
            unanswerable_scores.append(top)
            continue
        answerable_scores.append(top)
        s = retrieval_scores(results, parse_sources(q["source"]), k)
        s["hit1"] = s["rank"] == 1
        per_group[GROUPS.get(q["language"], "en")].append(s)
        rows.append((q["id"], s["hit"], s["rank"], round(top, 3)))

    def summary(items):
        return {
            "n": len(items),
            "hit1": sum(i["hit1"] for i in items) / len(items) if items else 0,
            "hit5": sum(bool(i["hit"]) for i in items) / len(items) if items else 0,
            "mrr": sum(i["rr"] for i in items) / len(items) if items else 0,
        }

    everything = [s for group in per_group.values() for s in group]
    low_ok = sorted(answerable_scores)[max(0, len(answerable_scores) // 10 - 1)] if answerable_scores else 0
    high_bad = max(unanswerable_scores) if unanswerable_scores else 0
    return {
        "model": model_name,
        "dimension": emb.dimension,
        "load_s": load_s,
        "embed_s": embed_s,
        "all": summary(everything),
        "groups": {g: summary(v) for g, v in per_group.items()},
        "answerable_median": statistics.median(answerable_scores) if answerable_scores else 0,
        "answerable_low": low_ok,
        "unanswerable_max": high_bad,
        "suggested_threshold": round((low_ok + high_bad) / 2, 2),
        "separable": low_ok > high_bad,
        "rows": rows,
    }


def to_markdown(results: list[dict], n_questions: int) -> str:
    lines = [
        "# Embedding model choice — Arabic/English retrieval test",
        "",
        f"Generated by `scripts/embedding_retrieval_test.py` on {time.strftime('%Y-%m-%d')} over {n_questions} questions "
        "(eval/reference_questions.jsonl + eval/retrieval_probes.jsonl), chunking by heading, top 5, language filter on.",
        "",
        "| Model | Dims | hit@1 | hit@5 | MRR | EN hit@5 | AR hit@5 | Franco hit@5 | Load s | Embed s | Suggested threshold | Separable? |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in results:
        g = r["groups"]
        pct = lambda x: f"{x * 100:.0f}%"  # noqa: E731
        lines.append(
            f"| `{r['model']}` | {r['dimension']} | {pct(r['all']['hit1'])} | {pct(r['all']['hit5'])} | {r['all']['mrr']:.2f} | "
            f"{pct(g.get('en', {}).get('hit5', 0))} | {pct(g.get('ar', {}).get('hit5', 0))} | {pct(g.get('franco', {}).get('hit5', 0))} | "
            f"{r['load_s']:.1f} | {r['embed_s']:.1f} | {r['suggested_threshold']} | {'yes' if r['separable'] else 'no'} |"
        )
    lines += [
        "",
        "Scores of the top result: answerable questions (10th percentile and median) vs the highest unanswerable question.",
        "If they overlap (\"Separable? no\"), no threshold separates them cleanly: keep the prompt rule",
        "\"answer only from the results, say so if they don't answer the question\" as the main defence.",
        "",
        "| Model | Answerable low | Answerable median | Unanswerable max |",
        "| --- | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(f"| `{r['model']}` | {r['answerable_low']:.3f} | {r['answerable_median']:.3f} | {r['unanswerable_max']:.3f} |")
    lines += ["", "## Decision", "", "Chosen model: _fill in_  ·  RAG_SCORE_THRESHOLD: _fill in_  ·  Reason: _fill in_", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="+", default=CANDIDATES)
    ap.add_argument("--out", default=str(ROOT / "docs" / "embedding_choice.md"))
    args = ap.parse_args()

    questions = load_questions(ROOT / "eval" / "reference_questions.jsonl") + load_questions(ROOT / "eval" / "retrieval_probes.jsonl")
    results = []
    for name in args.models:
        print(f"\n== {name}")
        try:
            r = evaluate(name, questions)
        except Exception as e:
            print(f"   skipped: {type(e).__name__}: {e}")
            continue
        results.append(r)
        a = r["all"]
        print(f"   hit@1 {a['hit1']:.0%}  hit@5 {a['hit5']:.0%}  MRR {a['mrr']:.2f}  suggested threshold {r['suggested_threshold']}")
        for qid, hit, rank, top in r["rows"]:
            if not hit:
                print(f"   miss {qid}: first correct rank {rank}, top score {top}")
    if results:
        Path(args.out).write_text(to_markdown(results, len(questions)), encoding="utf-8")
        print(f"\nWrote {args.out}")


if __name__ == "__main__":
    main()
