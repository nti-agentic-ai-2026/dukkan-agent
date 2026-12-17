# Lab 2a notes — policy answers from Qdrant

Team: Akram  ·  Model (`DUKKAN_MODEL`): gemini-3.5-flash  ·  Embedding model: intfloat/multilingual-e5-small

## Ingestion (step 2)

| Item | Value |
| --- | --- |
| Chunks stored | 48 (heading strategy) |
| English / Arabic chunks | 24 / 24 |
| Time taken | 207 s (first run, including model load) |

## The six questions (step 6)

Paste the agent's reply and mark it. "Cited" means the source in square brackets matches a section that `search_policies` returned (check the trace).

| # | Question | Reply (short) | Correct? | Cited correctly? | Right language? |
| --- | --- | --- | --- | --- | --- |
| 1 | Can I return shoes I wore once? | No — worn shoes can't be returned unless defective. [returns.en.md §2.2] | Yes | Yes — §2.2 was the top result (0.88) | Yes (English) |
| 2 | هل الشحن مجاني للإسكندرية؟ | لا، الشحن غير مجاني؛ 45 جنيهًا لكل الطلبات. [shipping.ar.md §3.2] | Yes | Yes — §3.2 was the top result (0.87) | Yes (Arabic) |
| 3 | الضمان على الموبايل كام شهر؟ | 12 شهرًا من تاريخ الاستلام. [warranty.ar.md §2.1] | Yes | Yes — §2.1 was the top result (0.87) | Yes (Arabic) |
| 4 | 3ayez arga3 7aga kant sale | Sale items 30%+ off are final sale; not returnable unless defective. [returns.ar.md §3] | Yes | Yes — §3 was returned (2nd, 0.82) | Yes (Franco-Arabic) |
| 5 | How long does a refund take to reach my card? | 7–10 business days after the item is received and checked. [returns.en.md §6.2] | Yes | Yes — §6.2 was the top result (0.90) | Yes (English) |
| 6 | Do you sell iPhones in Saudi Arabia? | Dukkan delivers only within Egypt, so no delivery to Saudi Arabia. [shipping.en.md §1] | Yes (policies don't mention Saudi Arabia) | n/a — no citation expected; §1 came from a rephrased second search | Yes (English) |

## One thing that surprised us

For the Franco-Arabic question the top-scoring chunk was an unrelated warranty section (`warranty.ar.md §2.3`, 0.83) and the correct sale-items chunk was only second (`returns.ar.md §3`, 0.82). The scores were very close, so the agent had to read the returned text instead of trusting result #1.
