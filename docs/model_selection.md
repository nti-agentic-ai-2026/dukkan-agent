# Model-selection sheet (Lab 1a)

Team: Radwa ELReedy Date: 8/12/2026

Send the four messages in `data/lab1a_messages.txt` to each model. Fill one row per model.

## Model

| Model ID and provider | Licence (from the model card) | Recommendation |
| --- | --- | --- |
| `gemini-3.5-flash-lite`, Google | [Model card](https://deepmind.google/models/model-cards/gemini-3-5-flash-lite/) | Fast and cheap and understood all four intents, but replied in English to the Franco message; use for intent classification, not customer-facing replies.


| # | Customer message | Agent reply | Understood intent (0–4) | Right language style (0–4) | Response time (s, rough) | Tokens in | Tokens out |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Hi, my order DK-10482 still hasn't arrived. It's been six days. (EN) | Ahlan! I understand you are checking on the delivery delay for order DK-10482. A support agent will be with you shortly to help! | 4 | 3.5 (wrote "Ahlan" in Franco-Arabic when I asked in English) | 2.63 | 223 | 33 |
| &lrm;2 | &lrm;أريد إرجاع الحذاء الذي اشتريته الأسبوع الماضي، المقاس غير مناسب. (MSA) | &lrm;أهلاً بيك! فهمت إنك عايز ترجع الحذاء عشان المقاس مش مناسب. ممثل خدمة العملاء هيساعدك حالا! | &lrm;4 | &lrm;3.5 (replied in Egyptian Arabic) | &lrm;5.86 | &lrm;280 | &lrm;31 |
| &lrm;3 | &lrm;الأوردر بتاعي اتأخر جدًا، هو فين يا جماعة؟ (Egyptian) | &lrm;يا هلا بيك! فهمت إنك بتسأل عن تأخير الأوردر بتاعك وعايز تعرف مكانه فين. في حد من خدمة العملاء هندخل يساعدك حالاً! | &lrm;4 | &lrm;4 | &lrm;2.03 | &lrm;330 | &lrm;41 |
| 4 | 3ayez a3raf el order rakam DK-10517 hywsal emta? (Franco) | Ahlan! I understand you want to know when your order DK-10517 will arrive. A support agent will be with you next to help! | 4 | 3 (mix of English and Egyptian Arabic) | 3.19 | 454 | 33 |

| Model ID and provider | Licence (from the model card) | Recommendation |
| --- | --- | --- |
| `groq/openai/gpt-oss-120b`, Groq | Apache 2.0 ([Model card](https://openai.com/index/gpt-oss-model-card/)) | Matched Egyptian and Franco style and was fast after the first request; use for customer-facing replies.


| # | Customer message | Agent reply | Understood intent (0–4) | Right language style (0–4) | Response time (s, rough) | Tokens in | Tokens out |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Hi, my order DK-10482 still hasn't arrived. It's been six days. (EN) | Hi! I see you’re checking the status of order DK‑10482, which hasn’t arrived yet. A support agent will assist you shortly. | 4 | 4 | 24.87 | 277 | 86 (46 thinking) |
| &lrm;2 | &lrm;أريد إرجاع الحذاء الذي اشتريته الأسبوع الماضي، المقاس غير مناسب. (MSA) | &lrm;أهلاً! أفهم أنك تريد إرجاع الحذاء الذي اشتريته الأسبوع الماضي لأنه غير مناسب. سيتولى أحد ممثلي الدعم مساعدتك قريباً. | &lrm;4 | &lrm;4 | &lrm;0.61 | &lrm;338 | &lrm;95 (49 thinking) |
| &lrm;3 | &lrm;الأوردر بتاعي اتأخر جدًا، هو فين يا جماعة؟ (Egyptian) | &lrm;أهلاً! واضح إن طلبك اتأخر وعايز تعرف مكانه الآن. هيتواصل معاك أحد موظفي الدعم قريبًا. | &lrm;4 | &lrm;4 | &lrm;0.90 | &lrm;402 | &lrm;81 (41 thinking) |
| 4 | 3ayez a3raf el order rakam DK-10517 hywsal emta? (Franco) | Ahlan! Enta 3ayez ta3raf emta hywsal el order DK‑10517. Support agent hayebda yesa3dak ʿala tool. | 4 | 4 | 0.62 | 619 | 93 (44 thinking) |


| Model ID and provider | Licence (from the model card) | Recommendation |
| --- | --- | --- |
| `nvidia_nim/nvidia/nemotron-3.5-lightning-30b-a3b`, NVIDIA NIM | OpenMDW License v1.1 ([Model card](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/modelcard)) | Understood every intent but spent about 97% of its output on thinking and replied mostly in MSA, so it is slow and costly; not for live chat.

| # | Customer message | Agent reply | Understood intent (0–4) | Right language style (0–4) | Response time (s, rough) | Tokens in | Tokens out |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Hi, my order DK-10482 still hasn't arrived. It's been six days. (EN) | Hi! I understand you need an update on the status of order DK-10482, which hasn't arrived after six days. A support agent will help you next. | 4 | 4 | 18.47 | 228 | 807 (768 thinking) |
| &lrm;2 | &lrm;أريد إرجاع الحذاء الذي اشتريته الأسبوع الماضي، المقاس غير مناسب. (MSA) | &lrm;شكراً لتواصلك. أنا أفهم أنك تحتاج لإرجاع أحذية اشتريتها الأسبوع الماضي بسبب المقاس غير المناسب. سيتولى وكيل دعم مساعدتك في الخطوات التالية. | &lrm;4 | &lrm;4 | &lrm;5.99 | &lrm;298 | &lrm;784 (742 thinking) |
| &lrm;3 | &lrm;الأوردر بتاعي اتأخر جدًا، هو فين يا جماعة؟ (Egyptian) | &lrm;أفهم قلقك، الطلب متأخر. أنا أفهم أنك تحتاج لمعرفة مكانه. سيتولى دعمنا مساعدتك وتزويدك بالمعلومات في أقرب وقت. شكرًا لصبرك. | &lrm;4 | &lrm;3.5 (replied in Modern Standard Arabic (MSA)) | &lrm;6.73 | &lrm;366 | &lrm;913 (869 thinking) |
| 4 | 3ayez a3raf el order rakam DK-10517 hywsal emta? (Franco) | 3ayez! أنا أفهم أنك تحتاج لمعرفة موقع طلب DK-10517. سيتولى وكيل الدعم مساعدتك. شكرًا لصبرك. | 4 | 3 (mix of Modern Standard Arabic (MSA) and Franco-Arabic) | 9.74 | 444 | 1,333 (1,295 thinking) |

**What surprised you?** 
Nemotron spent about 97% of its output on thinking and replied mostly in Modern Standard Arabic, even to Egyptian and Franco messages. All three models understood every intent, so the instruction, not the model, limits how useful the replies are.


**Which model would you use for Dukkan, and for which job?**
I would use Groq gpt-oss-120b for customer-facing replies in mixed Arabic styles and Gemini for cheap intent classification, and I would not use Nemotron for live chat.