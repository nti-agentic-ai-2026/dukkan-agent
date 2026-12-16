"""Check your laptop for Session 4 (deployment, tracing, Lab 4).

    python scripts/check_session4.py
    python scripts/check_session4.py --url http://localhost:8080    # also check a running API

Each line is OK, WARN (works, but fix before demo day) or FAIL (fix now).
"""
from __future__ import annotations

import argparse
import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

results: list[tuple[str, str, str]] = []


def report(status: str, what: str, detail: str = "") -> None:
    results.append((status, what, detail))
    print(f"{status:<4}  {what}" + (f"  ({detail})" if detail else ""))


def check_packages() -> None:
    for module, pip_name in [
        ("fastapi", "fastapi"),
        ("uvicorn", "uvicorn"),
        ("langfuse", "langfuse"),
        ("openinference.instrumentation.google_adk", "openinference-instrumentation-google-adk"),
        ("sqlalchemy.ext.asyncio", "sqlalchemy[asyncio]"),
    ]:
        try:
            importlib.import_module(module)
            report("OK", f"Python package {pip_name}")
        except Exception as e:
            report("FAIL", f"Python package {pip_name}", f"{type(e).__name__}: run pip install -r requirements.txt")


def check_docker() -> None:
    if not shutil.which("docker"):
        report("FAIL", "Docker CLI", "install Docker Desktop: https://docs.docker.com/get-started/get-docker/")
        return
    try:
        out = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], capture_output=True, text=True, timeout=20)
        if out.returncode == 0:
            report("OK", "Docker daemon", f"server {out.stdout.strip()}")
        else:
            report("FAIL", "Docker daemon", "start Docker Desktop and wait until it's running")
            return
    except subprocess.TimeoutExpired:
        report("FAIL", "Docker daemon", "no answer in 20 s; restart Docker Desktop")
        return
    out = subprocess.run(["docker", "compose", "version", "--short"], capture_output=True, text=True, timeout=20)
    report("OK" if out.returncode == 0 else "FAIL", "Docker Compose", out.stdout.strip() or "not found")


def check_env() -> None:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    if not (ROOT / ".env").exists():
        report("FAIL", ".env file", "cp .env.example .env and add your keys")
        return
    model = os.getenv("DUKKAN_MODEL", "gemini-flash-latest")
    key_for = "GROQ_API_KEY" if model.startswith("groq/") else "OPENROUTER_API_KEY" if model.startswith("openrouter/") else "GOOGLE_API_KEY"
    if model.startswith("ollama"):
        report("OK", "Model key", f"{model} runs locally")
    else:
        report("OK" if os.getenv(key_for) else "FAIL", f"Model key {key_for}", f"for DUKKAN_MODEL={model}")
    pk, sk = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip(), os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    if not (pk and sk):
        report("WARN", "Langfuse keys", "empty: tracing is off. See docs/deploy_dry_run.md step 4")
        return
    try:
        from langfuse import Langfuse

        ok = Langfuse(public_key=pk, secret_key=sk, base_url=os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")).auth_check()
        report("OK" if ok else "FAIL", "Langfuse keys", os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com"))
    except Exception as e:
        report("FAIL", "Langfuse keys", f"{type(e).__name__}: check the keys and the region (EU vs US) in LANGFUSE_BASE_URL")


def check_api(url: str) -> None:
    import httpx

    try:
        r = httpx.get(f"{url.rstrip('/')}/health", timeout=10)
        data = r.json()
        report("OK" if r.status_code == 200 else "FAIL", f"API {url}/health", str(data))
        if not data.get("tracing"):
            report("WARN", "API tracing", "off: add the Langfuse keys to .env and restart the container")
    except Exception as e:
        report("FAIL", f"API {url}", f"{type(e).__name__}: is the container running? docker compose ps")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="", help="also check a running API, e.g. http://localhost:8080")
    args = ap.parse_args()
    print("Session 4 checks\n")
    check_packages()
    check_docker()
    check_env()
    if args.url:
        check_api(args.url)
    fails = sum(1 for s, _, _ in results if s == "FAIL")
    print(f"\n{fails} problem(s) to fix." if fails else "\nAll set for Session 4.")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
