# Lab 2a notes — policy answers from Qdrant

Team: ____  ·  Model (`DUKKAN_MODEL`): groq/openai/gpt-oss-20b  Embedding model: intfloat/
multilingual-e5-small

## Ingestion (step 2)

| Item | Value |
| --- | --- |
| Chunks stored | |
| English / Arabic chunks | |
| Time taken | |

## The six questions (step 6)

Paste the agent's reply and mark it. "Cited" means the source in square brackets matches a section that `search_policies` returned (check the trace).

| # | Question | Reply (short) | Correct? | Cited correctly? | Right language? |


| 1 | Can I return shoes I wore once? | Unfortunately, shoes that have been worn—even    once—cannot be returned unless they’re defective. Only unworn, unused items with tags and packaging can be refunded within 14 days.See policy §2.2 of returns.en.md.| yes | yes|yes|

| 2 | هل الشحن مجاني للإسكندرية؟ |الشحن في الإسكندرية لا مجاني، فهناك رسوم قدرها 45 جنيه لكل طلب، ولا يوجد حد للشحن المجاني في هذه المدينة. [shipping.ar.md §3.2] | yes| yes|no |

| 3 | الضمان على الموبايل كام شهر؟ |ضمان الموبايل 12 شهرًا من تاريخ الاستلام. [warranty.ar.md §2.1] |yes |yes |yes |
| 4 | 3ayez arga3 7aga kant sale |يمكنك إرجاع المنتج إذا كان غير ملبوس، مع استيفاء الشروط المحددة في سياسة الإرجاع. [returns.ar.md §1] | no |no |no |
| 5 | How long does a refund take to reach my card? | After the return is inspected, card refunds take 7–10 business days to show up on your statement. [returns.en.md §6.2]| yes|yes |yes |
| 6 | Do you sell iPhones in Saudi Arabia? | لا توجد سياسة لدينا تغطي هذا السؤال. أستطيع إنشاء تذكرة للمتابعة، هل ترغب بذلك؟| n/a | no citation expected | yes|

## One thing that surprised us

_One or two sentences: a wrong chunk, a score, a language problem._
