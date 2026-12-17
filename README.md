# Dukkan agent — NTI Agentic AI Developer Program

One codebase that grows every session: a support and operations agent for **Dukkan**, a fictional Egyptian online store. Customers write in English, Arabic, Egyptian dialect and Franco-Arabic. All data in this repository is synthetic.

Delivered by VOIS for NTI Egypt.

## Quick start

```bash
git clone <your team repository URL>
cd dukkan-agent
python3.11 -m venv .venv          # Windows: py -3.11 -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env
# open .env and paste your own keys
python check_setup.py
adk web agents
```

Open the address `adk web` prints, then pick an agent from the list.

### Session 2 setup (once)

```bash
git pull                              # or fetch the Session 2 branches from upstream
pip install -r requirements.txt       # adds Qdrant client, sentence-transformers, LangGraph, LangChain
docker compose up -d qdrant           # Qdrant on http://localhost:6333 (dashboard: /dashboard)
python scripts/check_session2.py      # downloads the embedding model the first time (~0.5 GB)
python -m dukkan.rag.ingest           # chunk, embed and store the policies (Lab 2a)
```

- **No Docker?** Set `USE_QDRANT_MEMORY=true` in `.env`. Qdrant then runs inside Python and keeps its data in `data/qdrant_local/`. Only one program can open that folder at a time: stop `adk web` before running ingest or the evaluation.
- **Linux only:** `pip` installs the large CUDA build of PyTorch by default. If you have no NVIDIA GPU, install the CPU build first: `pip install torch --index-url https://download.pytorch.org/whl/cpu`, then `pip install -r requirements.txt`.

## What's where

| Path | What it is |
| --- | --- |
| `agents/` | One folder per ADK agent. `adk web agents` lists them. |
| `agents/dukkan_greeter/` | Lab 1a: first agent, no tools |
| `agents/dukkan_extractor/` | Lab 1b: structured extraction from mixed-language messages |
| `agents/dukkan_support/` | Labs 1c and 2a: support agent with tools, confirmed tickets and policy search |
| `agents/dukkan_complaints/` | Lab 2b: plan-and-execute workflow for multi-step complaints |
| `agents/dukkan_coordinator/` | Labs 2c and 2d: a coordinator with three specialist agents |
| `dukkan/` | Shared code: config, data helpers, agent tools (`tools.py`), test helpers |
| `dukkan/rag/` | Retrieval: chunking, embeddings, Qdrant, ingestion, `search_policies` |
| `comparison/` | Lab 2c: the same agent in LangGraph and in LangChain |
| `eval/` | Lab 2d: evaluation sets and `evaluate_rag.py` |
| `docker-compose.yml` | Qdrant for Session 2 |
| `data/` | Synthetic store data: `orders.db`, policies (EN/AR), 60 customer messages |
| `scripts/` | Rebuild the synthetic data |
| `tests/` | `pytest` tests that run without API keys (a scripted model stands in) |
| `docs/` | Lab worksheets and your notes |
| `check_setup.py` | Checks your laptop before the first lab |
| `scripts/check_session2.py` | Checks Qdrant, the embedding model and your evaluation questions |
| `run_extraction.py` | Lab 1b: scores the extractor on 12 labelled messages |

## Branches

Every lab has a start branch and a solution branch. If you fall behind, check out the solution branch of the last lab and continue from there.

| Lab | Start | Solution |
| --- | --- | --- |
| 1a — first ADK agent on two models | `lab-1a-start` | `lab-1a-start` (the agent is ready; you fill the model-selection sheet) |
| 1b — structured output | `lab-1b-start` | `lab-1b-solution` |
| 1c — tools and confirmation | `lab-1c-start` | `lab-1c-solution` |
| 2a — policy RAG with citations | `lab-2a-start` | `lab-2a-solution` |
| 2b — plan-and-execute workflow | `lab-2b-start` | `lab-2b-solution` |
| 2c — coordinator and specialists, framework comparison | `lab-2c-start` | `lab-2c-solution` |
| 2d — RAG evaluation | `lab-2d-start` | `lab-2d-solution` |

`session-1-solution` and `session-2-solution` hold the official code at the end of each session.

If your team repository was created from the template, get the new branches from the course repository:

```bash
git remote add upstream https://github.com/nti-agentic-ai-2026/dukkan-agent.git   # once
git fetch upstream
git checkout -b lab-2a upstream/lab-2a-start
```

## Models

Set `DUKKAN_MODEL` in `.env`:

| Provider | Example value |
| --- | --- |
| Gemini (Google AI Studio) | `gemini-flash-latest`, or a fixed version such as `gemini-3.5-flash` |
| Groq | `groq/openai/gpt-oss-20b` |
| OpenRouter | `openrouter/<model id>` |
| Ollama (local, offline) | `ollama_chat/<model>` |

Anything that isn't a Gemini model is reached through LiteLLM (`dukkan/config.py`).

`SPECIALIST_MODEL` and `JUDGE_MODEL` let some agents use a different model, for example Groq for the three Lab 2c specialists when Gemini hits its rate limit. Empty means `DUKKAN_MODEL`.

## Tests

```bash
pytest
```

The tests use a scripted model, an in-memory Qdrant and a small fake embedder, so they run without keys, Docker or network access. They check tools, data and agent wiring, including that a ticket is only written after the customer confirms. To try an agent on a real model, use `adk web agents` or `python run_extraction.py`.

## Safety rules for this repository

- Keys live only in `.env`. Never commit `.env`. If a key is ever committed, rotate it at the provider.
- Synthetic or public data only. Never real customer, NTI or VOIS data.
- Tools get the narrowest access they need. Anything that sends, deletes or changes records needs human approval.
- Every agent has a step limit (`ADK_MAX_LLM_CALLS` in `.env`).
