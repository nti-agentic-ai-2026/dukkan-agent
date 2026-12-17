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

### Session 4: run it as a service

See the [retention bonus report](docs/bonus.md) for Docker, masked Langfuse traces and coordinator routing.

```bash
pip install -r requirements.txt       # adds FastAPI, Langfuse and the ADK tracing instrumentor
python scripts/check_session4.py      # Docker, packages, model and Langfuse keys
uvicorn api.main:app --port 8080      # the API on your laptop: http://localhost:8080/docs
docker compose up --build api         # the same in a container, with Qdrant and the MCP server inside
python eval/run.py --url http://localhost:8080 --limit 3   # an evaluation set against the running API
```

Step by step, with tracing and your capstone: [`docs/deploy_dry_run.md`](docs/deploy_dry_run.md). Files for your capstone: [`templates/deploy/`](templates/deploy/README.md).

### Session 3 setup (once)

```bash
pip install -r requirements.txt       # adds the MCP Python SDK (v2), sqlglot and matplotlib
python -m mcp_server.server           # Lab 3b: the Dukkan MCP server on http://127.0.0.1:8765/mcp (own terminal)
```

- From Session 3 on, every chat runs as the demo customer **C-1001** (`DEMO_CUSTOMER_ID`), who owns DK-10482, DK-10490, DK-10517 and DK-10533. Other customers' orders answer "not found".
- **MCP Inspector** (optional, needs Node.js): `npx @modelcontextprotocol/inspector`, then connect with transport *Streamable HTTP* to `http://127.0.0.1:8765/mcp`. Without Node, `pytest tests/test_mcp_server.py` checks the same things.
- **Ports blocked?** Set `MCP_TRANSPORT=stdio` in `.env`: ADK then starts the MCP server itself, no port needed.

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
| `docker-compose.yml` | Qdrant (Session 2), and the API service (Session 4) |
| `dukkan/guardrails/` | Lab 3a: input check, redaction, security rules, wired in with ADK callbacks |
| `eval/red_team.py` | Lab 3a: runs the red-team attacks in `eval/red_team_seed.jsonl` |
| `mcp_server/` | Lab 3b: the Dukkan MCP server (order lookup, return requests, policy resources) |
| `dukkan/mcp_tools.py` | Lab 3b: connects ADK agents to the MCP server |
| `dukkan/analytics/`, `agents/dukkan_analytics/` | Lab 3c: the analytics agent with validated, read-only SQL and sandboxed charts |
| `api/`, `dukkan/service.py` | Session 4: the FastAPI service around the coordinator team (`/health`, `/chat`, `/confirm`, `/chat/stream`) |
| `observability.py` | Session 4: Langfuse tracing with personal data masked |
| `Dockerfile`, `.dockerignore` | Session 4: the container image (keys come in at run time, never baked in) |
| `eval/run.py` | Session 4: runs an evaluation set against the running API |
| `templates/deploy/` | Lab 4: the same API, tracing and Docker files, made generic for your capstone |
| `docs/deploy_dry_run.md` | Session 4: the deployment dry run, step by step |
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
| 3a — red-teaming and guardrails | `lab-3a-start` | `lab-3a-solution` |
| 3b — tools behind an MCP server | `lab-3b-start` | `lab-3b-solution` |
| 3c — analytics agent over SQL | `lab-3c-start` | `lab-3c-solution` |
| 4 — ship your capstone | your `capstone` branch | `session-4-solution` (`templates/deploy/` to copy) |

`session-1-solution` to `session-4-solution` hold the official code at the end of each session.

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
