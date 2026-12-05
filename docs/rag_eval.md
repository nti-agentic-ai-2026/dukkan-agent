# Lab 2d — RAG evaluation

Team: ____  ·  Question set: `eval/rag_questions.jsonl` / `eval/reference_questions.jsonl` (circle one)
Model (`DUKKAN_MODEL`): ____  ·  Judge (`JUDGE_MODEL`): ____  ·  Embedding model: ____

## Scores

Paste the row that `python eval/evaluate_rag.py --label <name>` prints. Record every run, even when a score gets worse.

| Run | Questions | Hit rate @5 | MRR | Correctness | Faithfulness | Citation accuracy | What changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | | | | | | | nothing (Lab 2a solution) |
| rerank | | | | | | | `RAG_RERANK_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` |

## The three worst cases (step 3)

| Question ID | Failed at (retrieval / answer) | Why, in one line | Fix to try (slide 28) |
| --- | --- | --- | --- |
| | | | |
| | | | |
| | | | |

## The one change we made (step 4)

- Change: reranking. `search_policies` now fetches 20 candidates by vector search and a multilingual cross-encoder picks the best 5 (`RAG_RERANK_MODEL` in `.env`, code in `dukkan/rag/search.py`). No re-ingest needed.
- Why we expected it to help: the cross-encoder reads the question and the chunk together, so it ranks "card refund timing" above "refund method", where vector search only compares two separately made vectors. It should raise MRR and fix questions whose right chunk was in the top 20 but not the top 5 (two-section questions such as a broken sale item).
- Why the scores moved (one sentence, even if they got worse):

> **Instructor note (solution branch):** the score rows are left empty on purpose. Fill them from a real run on the demo laptop (`python eval/evaluate_rag.py --label baseline`, then set `RAG_RERANK_MODEL` and run `--label rerank`). Other one-change options trainees pick: `python -m dukkan.rag.ingest --strategy section` (bigger chunks), a stricter "answer only from the results" prompt, `RAG_TOP_K`, or a keyword match for order IDs.

## Spot check (judge vs us)

Read two answers yourself. Did you agree with the judge's verdict? If not, which one and why:

## Through the coordinator (step 6)

Lab 2a question 1 ("Can I return shoes I wore once?") through `dukkan_coordinator`: routed to ____ , cited ____ .
