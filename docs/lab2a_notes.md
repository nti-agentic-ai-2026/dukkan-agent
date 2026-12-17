# Lab 2a notes — policy answers from Qdrant

Team: Rawan Tarek  ·  Model (`DUKKAN_MODEL`): gemini-flash-lite-latest ·  Embedding model: intfloat/multilingual-e5-small

## Ingestion (step 2)

| Item | Value |
| --- | --- |
| Chunks stored | 48 |
| English / Arabic chunks | 24 / 24 |
| Time taken | about a minute |

## The six questions (step 6)

Paste the agent's reply and mark it. "Cited" means the source in square brackets matches a section that `search_policies` returned (check the trace).

| # | Question | Reply (short) | Correct? | Cited correctly? | Right language? |
| --- | --- | --- | --- | --- | --- |
| 1 | Can I return shoes I wore once? | No: worn clothing and shoes can't be returned unless defective [returns.en.md §2.2] | Yes | Yes | Yes (English) |
| 2 | هل الشحن مجاني للإسكندرية؟ | No: shipping to Alexandria is 45 EGP for all orders, no free shipping [shipping.ar.md §3.2] | Yes | Yes | Yes (Arabic) |
| 3 | الضمان على الموبايل كام شهر؟ | 12 months from the date of receipt, for phones and tablets [warranty.ar.md §2.1] | Yes | Yes | Yes (Arabic) |
| 4 | 3ayez arga3 7aga kant sale | Sale items at 30% or more off are final sale and can't be returned unless defective or not as described [returns.en.md §3] | Yes | Yes | Yes (Franco-Arabic) |
| 5 | How long does a refund take to reach my card? | 7 to 10 business days after the returned item is received and checked [returns.en.md §6.2] | Yes | Yes | Yes (English) |
| 6 | Do you sell iPhones in Saudi Arabia? | Dukkan only delivers within Egypt and does not ship to Saudi Arabia [shipping.en.md §1] | Partly | n/a (no citation expected) | Yes (English) |

## One thing that surprised us

Question 6 was not answered with "our policies don't cover this". Retrieval returned a related shipping chunk, so the agent answered a different question (delivery to Saudi Arabia) instead of whether Dukkan sells iPhones, and it did not offer help. A relevant-looking chunk above the score threshold is not the same as an answer, so the prompt must also tell the agent to say "not covered" when the results don't answer the exact question.