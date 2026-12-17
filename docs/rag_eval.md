# Lab 2d — RAG evaluation

Team: ____  ·  Question set: `eval/reference_questions.jsonl` (no team set yet)
Model (`DUKKAN_MODEL`): groq/openai/gpt-oss-20b  ·  Judge (`JUDGE_MODEL`): groq/openai/gpt-oss-20b  ·  Embedding model: intfloat/multilingual-e5-small

## Scores

Paste the row that `python eval/evaluate_rag.py --label <name>` prints. Record every run, even when a score gets worse.

| Run | Questions | Hit rate @5 | MRR | Correctness | Faithfulness | Citation accuracy | What changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | 10 | 89% | 1.00 | 90% | 70% | 90% | nothing (Lab 2a solution) |
| strict-prompt | 10 | 89% | 1.00 | 100% | 90% | 90% | stricter answer prompt: only facts from the results, include their conditions, exact [doc section] format |

Notes: hit rate is over 9 questions, because R10 has no expected source. Runs used --delay 30 to stay under Groq's 8,000 tokens-per-minute limit. With 10 questions, one question equals 10 percentage points, and LLM answers vary a little between runs.

## The three worst cases (step 3)

| Question ID | Failed at (retrieval / answer) | Why, in one line | Fix to try (slide 28) |
| --- | --- | --- | --- |
| R05 | Retrieval | Franco question mixing two rules (sale item + damaged item): §3 was at rank 1, but §2.3 never made the top 5 because the five scores were nearly equal (0.80 to 0.82); the answer also added "refund or replace" and came back in formal Arabic instead of Franco. | Higher RAG_TOP_K or bigger chunks |
| R04 | Answer | Retrieval was right (§2.2 at rank 1), but the answer added "they're considered used items", which is not in the policy, and cited as "§2.2 of returns.en.md" instead of [returns.en.md §2.2]. | Stricter prompt |
| R08 | Answer | Shipping fee and delivery time were right, but the answer left out the condition that free shipping starts at EGP 1,500, which matters for a EGP 1,200 order. | Stricter prompt |

## The one change we made (step 4)

- Change: stricter answer prompt in agents/dukkan_support/agent.py: state only facts from the results, include the conditions they give, and always cite as [doc section].
- Why we expected it to help: faithfulness (70%) was the weakest score, and R04, R05 and R08 all failed at the answer step by adding claims, leaving out a condition, or using the wrong citation format.
- Why the scores moved (one sentence, even if they got worse): Faithfulness rose from 70% to 90% and correctness from 90% to 100% because the agent stopped adding unsupported claims (R04, R05) and now includes the conditions in the results (R08's free-shipping threshold); hit rate stayed at 89% because a prompt cannot change retrieval, so R05's missing §2.3 is still a retrieval problem, and citation accuracy stayed at 90% because R04's format was fixed while R08 now cites a section outside the expected list.

## Spot check (judge vs us)

- R10 ("Can I pay in monthly instalments?"): we disagree with the judge. The answer correctly said the policies don't cover it, which is the right behavior, but the judge marked it unfaithful because a "not covered" answer can't be supported by any chunk. This is a limit of the faithfulness metric, not an agent failure.
- R08 (Aswan shipping, baseline run): we partly agree. The answer was right about the fee and delivery time but left out the free-shipping threshold, so it was incomplete rather than wrong.
- Note: the judge is the same model as the agent (gpt-oss-20b), so it is grading its own answers; a different judge model would be a fairer check.

## Through the coordinator (step 6)

Lab 2a question 1 ("Can I return shoes I wore once?") through `dukkan_coordinator`: routed to returns_agent (trace: transfer_to_agent, then search_policies), cited [returns.en.md §2.2].