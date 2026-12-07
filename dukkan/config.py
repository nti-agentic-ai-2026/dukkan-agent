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

DEFAULT_MODEL = "gemini-flash-latest"


def get_model(env_var: str = "DUKKAN_MODEL"):
    """Return the model to give an ADK agent.

    A plain Gemini model ID (for example "gemini-flash-latest") is passed to ADK
    as a string. Any ID with a provider prefix, such as "groq/openai/gpt-oss-20b"
    or "openrouter/...", or "ollama_chat/...", is wrapped in ADK's LiteLlm.
    """
    model_id = os.getenv(env_var, "").strip() or DEFAULT_MODEL
    if model_id.startswith("gemini"):
        return model_id
    from google.adk.models.lite_llm import LiteLlm

    return LiteLlm(model=model_id, num_retries=5, temperature=0, max_tokens=500)


def model_name(env_var: str = "DUKKAN_MODEL") -> str:
    """The model ID as text, for logs and the model-selection sheet."""
    return os.getenv(env_var, "").strip() or DEFAULT_MODEL
