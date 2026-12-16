# Model-selection sheet (Lab 1a)

Team: Rawan Tarek  Date: December 2026

Send the four messages in `data/lab1a_messages.txt` to each model. Fill one row per model.

| Model ID and provider | Understood intent (0–4) | Right language style (0–4) | Response time (s, rough) | Tokens in / out for the Franco-Arabic message | Licence (from the model card) | Recommendation |
| --- | --- | --- | --- | --- | --- | --- |
| gemini-flash-lite-latest (Google AI Studio) | 4 | 3 | 2 s | 397 / 34 | Proprietary (Google Gemini API terms) | Fast and cheap greeter that understood all four messages, but it answered the Franco-Arabic message in English. |
| gemini-flash-latest (Google AI Studio) | 4 | 4 | 4 s | 1,621 / 72 (plus 535 thinking tokens) | Proprietary (Google Gemini API terms) | Best language matching: replied in English, Arabic, Egyptian dialect and Franco-Arabic as the customer did, but uses more tokens. |

**What surprised you?** (two sentences)
The bigger flash model matched even the Franco-Arabic style, while flash-lite answered that message in English. It also spent 535 thinking tokens on a simple greeting, and I hit Gemini 503 "high demand" errors and a restricted Groq account, so reliability and cost differed as much as quality.

**Which model would you use for Dukkan, and for which job?** (one sentence)
I would use gemini-flash-latest for the customer-facing greeter because it was the only model that matched all four language styles, and flash-lite for cheap internal routing where reply style matters less.