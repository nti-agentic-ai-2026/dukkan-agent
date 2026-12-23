"""Run chart code in a separate Python process with tight limits.

- a fresh interpreter in isolated mode (-I): no user site-packages, no current folder on the path
- networking disabled inside it (socket creation raises)
- file writes allowed only to the one chart file; reads are allowed (matplotlib needs its fonts)
- a time limit, and a minimal environment (no API keys, no proxy settings)

This is a classroom sandbox, good enough to stop generated code from calling home or
overwriting your files by accident. In production, run untrusted code in a container
or a managed code-execution service.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RUNNER = r'''
import builtins, json, os, socket, sys
job = json.loads(sys.stdin.read())
out = os.path.realpath(job["out"])

class _NoSocket(socket.socket):
    def __init__(self, *a, **k):
        raise PermissionError("network access is disabled in the chart sandbox")
def _no_network(*a, **k):
    raise PermissionError("network access is disabled in the chart sandbox")
socket.socket = _NoSocket
socket.create_connection = _no_network

_real_open = builtins.open
def _guarded_open(file, mode="r", *a, **k):
    if any(c in mode for c in "wax+") and os.path.realpath(str(file)) != out:
        raise PermissionError(f"writing {file} is not allowed in the chart sandbox")
    return _real_open(file, mode, *a, **k)
builtins.open = _guarded_open

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
env = {"plt": plt, "data": job["data"], "OUT": out}
exec(job["code"], env)
plt.savefig(out, dpi=120, bbox_inches="tight")
print("ok")
'''


def run_chart_code(code: str, data, out_path: Path, timeout: float = 30) -> dict:
    """Execute chart code that draws with `plt` from `data`; the runner saves the figure to out_path."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        env = {"PATH": os.environ.get("PATH", ""), "MPLBACKEND": "Agg", "MPLCONFIGDIR": tmp,
               "HOME": tmp, "PYTHONIOENCODING": "utf-8", "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", RUNNER],
                input=json.dumps({"code": code, "data": data, "out": str(out_path)}),
                capture_output=True, text=True, timeout=timeout, cwd=tmp, env=env,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"chart code took longer than {timeout}s"}
    if proc.returncode != 0 or not out_path.exists():
        return {"ok": False, "error": (proc.stderr.strip().splitlines() or ["unknown error"])[-1]}
    return {"ok": True, "path": str(out_path)}
