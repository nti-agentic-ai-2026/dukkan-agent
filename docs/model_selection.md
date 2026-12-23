# Model-selection sheet (Lab 1a)

Team: ____________  Date: ____________

Send the four messages in `data/lab1a_messages.txt` to each model. Fill one row per model.

| Model ID and provider | Understood intent (0–4) | Right language style (0–4) | Response time (s, rough) | Tokens in / out for the Franco-Arabic message | Licence (from the model card) | Recommendation |
| gemini-3.5-flash | google | 4 | 4 | 6.77s | 692 | closed | 
| gemini-3.5-flash | google | 4 | 4 | 3.20s | 763 | closed | 
| gemini-3.5-flash | google | 4 | 4 | 20.44s | 809 | closed | 
| gemini-3.5-flash | google | 4 | 2 | 14s | 1,015 | closed | 

| groq/qwen/qwen3.8-27b | groq | 4 | 4 | 31.9s | 272 | open | 
| groq/qwen/qwen3.8-27b | groq | 4 | 4 | 528ms | 306 | open | 
| groq/qwen/qwen3.8-27b | groq | 4 | 4 | 3.50s | 103 | open | 
| groq/qwen/qwen3.8-27b | groq | 4 | 4 | 715ms | 162 | open | 

**What surprised you?** (two sentences)
in gemini when pass to it a franco prompt he respond with a mixed arabic/english 
**Which model would you use for Dukkan, and for which job?** (one sentence)
i think qwen since it handle all the cases 