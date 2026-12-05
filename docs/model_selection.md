# Model-selection sheet (Lab 1a)

Team: ____________  Date: 2026-12-01

Send the four messages in `data/lab1a_messages.txt` to each model. Fill one row per model.

| Model ID and provider | Understood intent (0–4) | Right language style (0–4) | Response time (s, rough) | Tokens in / out for the Franco-Arabic message | Licence (from the model card) | Recommendation |
| --- | --- | --- | --- | --- | --- | --- |
| gemini-3.5-flash-lite (Google, via Gemini API / AI Studio) | 4 | 2 | ~0.9 (0.79–1.02) | 407 in / 33 out | Closed source / proprietary (weights not released; used via Google's Gemini API) | Fast and cheap, understands every message, but ignores the customer's language style (English reply to Franco-Arabic) |
| openai/gpt-oss-20b (OpenAI, served by Groq) | 3 | 3 | ~0.7 (first call 23 s) | 463 in / 269 out | Open-weight (copy exact licence text from the model card) | Matches style better, including Franco-Arabic, but the Franco reply had wrong wording; uses many reasoning tokens |
| nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free (NVIDIA, via OpenRouter free tier) | 3 | 2 | ~4.7–7 (first call 39.7 s) | 427 in / 697 out | Open-weight (described as "open" on OpenRouter; exact licence name not stated on that page, verify on the Hugging Face model card) | Slow and token-hungry because it reasons (typical E2E ~6 s); invented an order ID in the Egyptian reply; free tier was rate-limited |

**What surprised you?** (two sentences)
Gemini understood everything but answered the Franco-Arabic message in English, while gpt-oss matched the Franco-Arabic style but garbled the meaning of its reply. Nemotron invented an order ID the customer never wrote and spent 697 output tokens (mostly hidden reasoning) on a one-sentence answer, taking 4.7–7 seconds per reply.

**Which model would you use for Dukkan, and for which job?** (one sentence)
I would use gemini-3.5-flash-lite for fast, cheap intent detection and greetings, test a stronger Arabic-capable model for Franco-Arabic replies, and avoid reasoning models like Nemotron for simple replies because they are slow, costly and can invent details.
```