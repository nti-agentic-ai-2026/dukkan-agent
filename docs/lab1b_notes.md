# Lab 1b notes

One line per change you made to the prompt or settings, and the score after it.

| Run | What I changed | Passed (out of 12) |
| --- | --- | --- |
| 1 | Baseline (compressed prompt). Failures: M34 egyptian classified as arabic; M55 mixed classified as franco | 10 |
| 2 | Added Egyptian marker words (one word is enough), restricted egyptian to Arabic script only, and added "dialect words in Latin letters are franco, never egyptian" to franco. M55 fixed; M34 still failing | 11 |
| 3 | Changed model from `groq/openai/gpt-oss-120b` (errored on M55) to `openrouter/anthropic/claude-haiku-4.5`; set `num_retries=5, temperature=0, max_tokens=500` for free-tier use. No prompt changes | 12 |