# Deploy templates for your capstone (Lab 4)

Copy these files into your capstone repo, on your `capstone` branch:

| File | What it does | What you change |
| --- | --- | --- |
| `api/main.py` | FastAPI app: `/health`, `/chat`, `/confirm`, `/chat/stream`; input check, redaction, rate limit, timeout, step limit | Nothing, unless you want better status messages for your tools (`STATUS_MESSAGES`) |
| `api/service.py` | `run_agent()`: wraps ADK's runner and session service; returns approvals as `pending` | Nothing |
| `api/guardrails.py` | `check_input()` and `redact()` used by the API and by tracing | **Replace with your Lab 3a guardrails** |
| `observability.py` | Langfuse client + `GoogleADKInstrumentor().instrument()`, with redaction and team/prompt tags | Nothing |
| `Dockerfile`, `.dockerignore` | The image; `.env` never goes in | Uncomment the PyTorch line if you use sentence-transformers |
| `eval/run.py` | Your evaluation set against the running container | Nothing (`--cases` points at your set) |

```bash
# from the Dukkan repo, with your capstone repo next to it
cp -r templates/deploy/api templates/deploy/observability.py templates/deploy/Dockerfile \
      templates/deploy/.dockerignore ../<your-capstone>/
mkdir -p ../<your-capstone>/eval && cp templates/deploy/eval/run.py ../<your-capstone>/eval/
```

## Settings (`.env`)

| Variable | Example | Meaning |
| --- | --- | --- |
| `AGENT_MODULE` | `agents.clinic_agent.agent:root_agent` | Where your root agent lives (`module:variable`). Default `agent:root_agent` |
| `TEAM_NAME` | `team-3` | Tag on every trace |
| `PROMPT_VERSION` | `v2` | Tag on every trace; bump it when you change a prompt |
| `ADK_MAX_LLM_CALLS` | `15` | Step limit per request |
| `REQUEST_TIMEOUT_SECONDS` | `60` | Per request; 504 after this |
| `RATE_LIMIT_PER_MINUTE` | `20` | Per session; 429 after this |
| `SESSION_DB_URL` | empty, or `sqlite+aiosqlite:///data/sessions.db` | Where conversations are kept |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | from your Langfuse project | Tracing; empty = off |

Requirements to add (same pins as the Dukkan repo): `fastapi`, `uvicorn`, `httpx`, `langfuse`,
`openinference-instrumentation-google-adk`, the four `opentelemetry-*` pins, and
`sqlalchemy[asyncio]` + `greenlet` if you use `SESSION_DB_URL`.

The full walk-through, with checks and common errors, is `docs/deploy_dry_run.md`.
