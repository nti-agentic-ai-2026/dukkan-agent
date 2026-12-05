# Lab 1b notes

One line per change you made to the prompt or settings, and the score after it.

| Run | What I changed | Passed (out of 12) |
| --- | --- | --- |
| 1 | Baseline: label definitions for intent, language, order ID and urgency, order ID normalisation, urgency rules, 4 few-shot examples (Franco, Egyptian, mixed, English), temperature 0.0, model gemini-3.5-flash-lite. Ran with `--limit 4` | 3/4 (M17 got `egyptian` instead of `arabic`) |
| 2 | Added signs that separate Modern Standard Arabic from Egyptian dialect (formal phrasing vs colloquial words like "فين", "عايز", "مش"). No test message copied into the prompt | 4/4 with `--limit 4`, then 12/12 on the full run (urgency 12/12, invalid JSON 0) |
| 3 | Same prompt, switched model to groq/openai/gpt-oss-20b (open-weight) via DUKKAN_MODEL | Incomplete: Groq returned 429 Too Many Requests after 7 messages. 6 of 7 passed, M34 failed (egyptian read as arabic) |

What I learned: short label definitions were not enough for close cases (MSA vs dialect). Adding concrete signs fixed it without copying any test message into the prompt. A different model can behave differently with the same prompt, and free tiers can hit rate limits mid-run.