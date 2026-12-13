# Lab 2a notes — policy answers from Qdrant
 Team: Radwa ELReedy ·  Model (`DUKKAN_MODEL`): gemini-flash-latest  ·  Embedding model: intfloat/multilingual-e5-small

## Ingestion (step 2)

| Item | Value |
| --- | --- |
| Chunks stored | 48 |
| English / Arabic chunks | 24 / 24 |
| Time taken | 48.6 s |

## The six questions (step 6)

Paste the agent's reply and mark it. "Cited" means the source in square brackets matches a section that `search_policies` returned (check the trace).

| #   | Question                                      | Reply (short)                                                       | Correct? | Cited correctly?          | Right language? |
| --- | --------------------------------------------- | ------------------------------------------------------------------- | -------- | ------------------------- | --------------- |
| 1   | Can I return shoes I wore once?               | No: worn clothing/shoes can't be returned unless defective          | yes      | yes (returns.en.md §2.2)  | yes             |
| 2   | &lrm;هل الشحن مجاني للإسكندرية؟ | &lrm;لا، رسوم الشحن 45 جنيه لكل الطلبات ومفيش حد للشحن المجاني | yes | yes (shipping.ar.md §3.2) | yes |
| 3   | &lrm;الضمان على الموبايل كام شهر؟ | &lrm;12 شهراً من تاريخ الاستلام | yes | yes (warranty.ar.md §2.1) | yes |        
| 4   | 3ayez arga3 7aga kant sale                    | Sale items 30%+ off are final, unless defective or not as described | yes      | yes (returns.ar.md §3)    | yes             |
| 5   | How long does a refund take to reach my card? | 7 to 10 business days after the item is received and inspected      | yes      | yes (returns.en.md §6.2)  | yes             |
| 6   | Do you sell iPhones in Saudi Arabia?          | Couldn't find it in the policies, offered a ticket                  | n/a      | no citation expected      | yes             |

## One thing that surprised us

The first question took over two minutes: about 47 seconds went to the first `search_policies` call (loading the embedding model) and the rest to slow Gemini responses. Also, the Franco question (`3ayez arga3 7aga kant sale`) searched both languages and returned an Arabic chunk (`returns.ar.md §3`), but the agent still replied in Franco with a correct citation.