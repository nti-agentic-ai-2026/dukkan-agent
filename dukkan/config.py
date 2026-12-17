"""Settings for the Dukkan labs, read from the environment (.env).

Keys never live in code. Copy .env.example to .env and fill in your own keys.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
DB_PATH = Path(os.getenv("DUKKAN_DB", DATA_DIR / "orders.db"))
POLICY_DIR = DATA_DIR / "policies"
TICKET_DIR = Path(os.getenv("DUKKAN_TICKET_DIR", DATA_DIR / "tickets"))
RETURNS_DIR = Path(os.getenv("DUKKAN_RETURNS_DIR", DATA_DIR / "returns"))

DEFAULT_MODEL = "gemini-flash-latest"


def _flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


# --- Retrieval (Session 2) -------------------------------------------------
# Qdrant runs in Docker on your laptop (docker compose up -d qdrant).
# If Docker can't run, set USE_QDRANT_MEMORY=true: Qdrant then runs inside
# Python and keeps its data in data/qdrant_local/ (no server needed).
# For Qdrant Cloud, set QDRANT_URL to your cluster URL and QDRANT_API_KEY.
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333").strip()
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "").strip() or None
USE_QDRANT_MEMORY = _flag("USE_QDRANT_MEMORY")
QDRANT_LOCAL_PATH = DATA_DIR / "qdrant_local"
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "dukkan_policies").strip()

# Multilingual embedding model (Hugging Face ID). Changing it means re-ingesting:
# vectors from two different models can't be compared.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small").strip()

RAG_TOP_K = int(os.getenv("RAG_TOP_K", "5"))
# Results scoring below this are treated as "not relevant". The right value
# depends on the embedding model: scripts/embedding_retrieval_test.py suggests one.
RAG_SCORE_THRESHOLD = float(os.getenv("RAG_SCORE_THRESHOLD", "0.80"))

# Lab 2d option: rerank. Fetch RAG_RERANK_CANDIDATES chunks by vector search, then let a
# cross-encoder (which reads the question and the chunk together) pick the best RAG_TOP_K.
# Empty = off. Multilingual choices: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (small),
# BAAI/bge-reranker-v2-m3 (larger, slower, usually better).
RAG_RERANK_MODEL = os.getenv("RAG_RERANK_MODEL", "").strip()
RAG_RERANK_CANDIDATES = int(os.getenv("RAG_RERANK_CANDIDATES", "20"))


# --- Session 3 -------------------------------------------------------------
# The "logged-in" customer. A real app gets this from its login system; in the
# labs a callback puts it in session state (customer_id) at the start of a chat.
DEMO_CUSTOMER_ID = os.getenv("DEMO_CUSTOMER_ID", "C-1001").strip()

# Lab 3b: the MCP server that owns the order and returns tools.
MCP_PORT = int(os.getenv("MCP_PORT", "8765"))
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", f"http://127.0.0.1:{MCP_PORT}/mcp").strip()
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "http").strip().lower()  # http | stdio
REQUESTS_DB_PATH = Path(os.getenv("DUKKAN_REQUESTS_DB", DATA_DIR / "requests.db"))

# Lab 3c: the analytics agent.
CHART_DIR = Path(os.getenv("DUKKAN_CHART_DIR", DATA_DIR / "charts"))
SQL_TIMEOUT_SECONDS = float(os.getenv("SQL_TIMEOUT_SECONDS", "5"))
SQL_ROW_LIMIT = int(os.getenv("SQL_ROW_LIMIT", "200"))


# --- Session 4: serving, limits and tracing ---------------------------------
# The API (api/main.py) wraps the coordinator team. Retries and timeouts were
# Session 3; these are the per-request limits the API enforces around the agent.
ADK_MAX_LLM_CALLS = int(os.getenv("ADK_MAX_LLM_CALLS", "15"))  # step limit per request
REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "60"))
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))  # per session (or per client)
# Empty = sessions in memory (lost on restart, one container only). For several
# containers, point all of them at one database, e.g. sqlite+aiosqlite:///data/sessions.db
# or postgresql+asyncpg://... (needs the driver installed).
SESSION_DB_URL = os.getenv("SESSION_DB_URL", "").strip()
# Build the Qdrant collection at start-up if it doesn't exist yet (used in the container).
AUTO_INGEST = _flag("AUTO_INGEST")
# Tags on every trace, so one Langfuse project can hold several teams or prompt versions.
TEAM_NAME = os.getenv("TEAM_NAME", "dukkan").strip()
PROMPT_VERSION = os.getenv("PROMPT_VERSION", "s4").strip()


def get_model(env_var: str = "DUKKAN_MODEL"):
    """Return the model to give an ADK agent.

    A plain Gemini model ID (for example "gemini-flash-latest") is passed to ADK
    as a string. Any ID with a provider prefix, such as "groq/openai/gpt-oss-20b"
    or "openrouter/...", or "ollama_chat/...", is wrapped in ADK's LiteLlm.

    env_var lets one agent use a different model from the rest, for example
    SPECIALIST_MODEL or JUDGE_MODEL. If that variable is empty, DUKKAN_MODEL is used.
    """
    model_id = model_name(env_var)
    if model_id.startswith("gemini"):
        return model_id
    from google.adk.models.lite_llm import LiteLlm

    return LiteLlm(model=model_id)


def model_name(env_var: str = "DUKKAN_MODEL") -> str:
    """The model ID as text, for logs and the model-selection sheet."""
    return os.getenv(env_var, "").strip() or os.getenv("DUKKAN_MODEL", "").strip() or DEFAULT_MODEL

VOUCHER_DIR = Path(os.getenv("DUKKAN_VOUCHER_DIR", DATA_DIR / "vouchers"))