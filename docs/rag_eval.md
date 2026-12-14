# Lab 2d — RAG evaluation

TTeam: Radwa ELReedy  ·  Question set: `eval/reference_questions.jsonl`
Model (`DUKKAN_MODEL`): nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b  ·  Judge (`JUDGE_MODEL`): nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b  ·  Embedding model: intfloat/multilingual-e5-small

## Scores

| Run | Questions | Hit rate @5 | MRR | Correctness | Faithfulness | Citation accuracy | What changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | 10 | 89% | 1.00 | 100% | 100% | 100% | nothing (Lab 2a solution) |
| top-k-15 | 10 | 100% | 1.00 | 90% | 100% | 100% | RAG_TOP_K 5→15, --k 15. R05's returns §2.3 was at rank 11 (hit@5 missed it). Retrieval hit rate up, but R05 correctness dropped: score ≈0.80 sits on RAG_SCORE_THRESHOLD and more chunks add noise. hit@15 is an easier bar than hit@5. |
| | | | | | | | |

## The three worst cases (step 3)

| Question ID | Failed at (retrieval / answer) | Why, in one line | Fix to try (slide 28) |
| --- | --- | --- | --- |
| R05 | retrieval | Franco question: retrieved the Arabic returns §3 but never returns.en.md §2.3 (found 1 of 2 expected); all scores flat at 0.80–0.82. | Fix language handling in `doc_language()` (or reranking with CrossEncoder) |
| R07 | none (answer correct) | Hit at rank 1, but weakest similarity (0.81) and ranks 3–5 are unrelated shipping/warranty chunks. | None needed (reranking if it gets worse) |
| R10 | none (correct refusal) | Unanswerable question: retrieved only unrelated chunks (~0.81) and the agent correctly said it is not in the policies. | None needed |


## The one change we made (step 4)

- Change: RAG_TOP_K 5 → 15 in `.env`, and evaluated with `--k 15` (`--label top-k-15`). No other change.
- Why we expected it to help: the baseline's only retrieval miss was R05 (a Franco-Arabic question about a damaged sale item). Its expected section, returns §2.3, sat at rank 11 in the vector results, so k=5 and k=10 both missed it and k=20 found it. Giving the retriever more room should surface it.
- Why the scores moved: hit rate rose 89% → 100% because returns §2.3 now falls inside the top 15, but R05's correctness is n because the agent's answer omitted the 30-day return window (it only gave the 48-hour report-with-photos rule); the retrieval part worked, the answer was incomplete. hit@15 is also an easier bar than hit@5 on a 48-chunk collection.

## Spot check (judge vs us)

* R05 (judge: correct=n): we agree. The answer gives the 48-hour/photo rule but leaves out the 30-day return window from the expected answer.
* R08 (judge: correct=y): we agree on the facts (55 EGP, free from 1,500, 3–6 days), but the English answer cites shipping.ar.md instead of shipping.en.md, and the judge still marked it as cited correctly.


## Through the coordinator (step 6)

Lab 2a question 1 ("Can I return shoes I wore once?") through `dukkan_coordinator`: routed to returns_agent, cited [returns.en.md §2.2], [returns.en.md §2.3] and [returns.en.md §4].