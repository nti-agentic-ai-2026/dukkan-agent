"""Launch `adk web` with Langfuse OpenTelemetry tracing enabled (PII-masked via observability.py)."""
from __future__ import annotations

import atexit
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from google.adk.cli.cli_tools_click import main as adk_cli  # noqa: E402

import observability  # noqa: E402

if __name__ == "__main__":
    observability.setup_tracing()
    atexit.register(observability.shutdown_tracing)
    sys.argv = ["adk", "web", *sys.argv[1:]]
    adk_cli()
