# Lab 2d - RAG evaluation

Team: Akram  ?  Question set: **`eval/reference_questions.jsonl`**
Model (`DUKKAN_MODEL`): `groq/qwen/qwen3.8-27b`  ?  Judge (`JUDGE_MODEL`): `groq/openai/gpt-oss-120b`  ?  Embedding model: `intfloat/multilingual-e5-small`

## Scores

| Run | Questions | Hit rate @5 | MRR | Correctness | Faithfulness | Citation accuracy | What changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | 10 | 89% | 1.00 | 80% | 70% | 100% | nothing (Lab 2a solution) |
| section-chunks | 10 | 89% | 1.00 | 100% | 100% | 100% | re-ingested with `python -m dukkan.rag.ingest --strategy section` (48 -> 30 chunks) |

## The three worst cases (step 3)

| Question ID | Failed at (retrieval / answer) | Why, in one line | Fix to try (slide 28) |
| --- | --- | --- | --- |
| R05 | retrieval + answer | Franco "maksoura" (broken) never retrieved `returns ?2.3` (damaged items); the reply invented 70%/40% figures and cited `?3 ?2.2` instead. | Chunk by section so the damaged-item rule sits in the same `?2` chunk as the final-sale rule. |
| R07 | answer | `returns ?4` was retrieved correctly, but the reply inverted the unworn condition ("?????" instead of unworn). | Instruct the model to restate policy conditions verbatim instead of paraphrasing. |
| R10 | answer | Correctly said instalments are not in the policies, then added the invented claim that "the policies only cover refund methods". | Tell the model to stop after "not covered" and offer a ticket instead of speculating. |

## The one change we made (step 4)

- Change: re-ingested the policies with `python -m dukkan.rag.ingest --strategy section` (48 heading chunks -> 30 section chunks, so `?2.1`-`?2.3` became one `?2` chunk). No code or prompt change.
- Why we expected it to help: R05's answer lives in `returns ?2.3` (damaged items), but the Franco query never retrieved that small chunk; merging it into `?2` keeps the damaged/worn/unused rules together.
- Why the scores moved (one sentence, even if they got worse): hit rate stayed at 89% because R05's raw query still missed `?2`, but correctness and faithfulness rose to 100% because R05 answered from `?2.3` (30 days, report within 48 hours with a photo) and R07/R08/R10 no longer added unsupported claims.

## Through the coordinator (step 6)

Lab 2a question 1 ("Can I return shoes I wore once?") through `dukkan_coordinator`: routed to **`returns_agent`**, cited **`[returns.en.md ?2.2]`** (also referenced `?2.3`, `?2.1`, `?4`). The answer: worn shoes cannot be returned unless defective; defective pairs can come back within 30 days, with arrival damage reported within 48 hours and a photo.
