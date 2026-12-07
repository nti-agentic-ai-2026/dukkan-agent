"""Lab 1b: score the extraction agent on the 12 labelled test messages.

Usage (from the repo root, virtual environment active):
    python run_extraction.py              # uses DUKKAN_MODEL from .env
    python run_extraction.py --limit 4    # first 4 messages only (saves quota)

A message passes when intent, language and order_id all match the label.
Urgency is reported separately: it is more subjective.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agents"))

from dukkan.config import model_name  # noqa: E402
from dukkan.testing import run_turns  # noqa: E402
from agents.dukkan_extractor.agent import MessageIntent, root_agent  # noqa: E402


def final_text(events) -> str:
    for ev in reversed(events):
        if ev.content and ev.content.parts:
            # Skip reasoning ("thought") parts: reasoning models such as gpt-oss return them before the JSON.
            t = "".join(p.text or "" for p in ev.content.parts if not p.thought)
            if t.strip():
                return t
    return ""


def parse(raw: str) -> MessageIntent:
    s = raw.strip()
    if s.startswith("```"):
        s = s.strip("`")
        s = s[s.find("{"):]
    return MessageIntent.model_validate_json(s)


async def main(limit: int | None):
    rows = [json.loads(line) for line in (ROOT / "data" / "lab1b_test.jsonl").read_text(encoding="utf-8").splitlines()]
    if limit:
        rows = rows[:limit]
    print(f"Model: {model_name()}   Messages: {len(rows)}\n")
    print(f"{'ID':4} {'RESULT':7} {'intent (exp/got)':36} {'language (exp/got)':24} {'order_id (exp/got)':28} urgency")
    passed = urgency_ok = invalid = 0
    for r in rows:
        events, _, _ = await run_turns(root_agent, [r["text"]], app_name="lab1b")
        raw = final_text(events)
        try:
            got = parse(raw)
        except (ValidationError, ValueError):
            invalid += 1
            print(f"{r['id']:4} INVALID  model output was not valid JSON for the schema: {raw[:80]!r}")
            continue
        ok = got.intent == r["intent"] and got.language == r["language"] and got.order_id == r["order_id"]
        passed += ok
        urgency_ok += got.urgency == r["urgency"]
        print(
            f"{r['id']:4} {'PASS' if ok else 'FAIL':7} "
            f"{r['intent'] + ' / ' + got.intent:36} {r['language'] + ' / ' + got.language:24} "
            f"{str(r['order_id']) + ' / ' + str(got.order_id):28} {r['urgency']}/{got.urgency}"
        )
    print(f"\nPassed {passed}/{len(rows)}   invalid JSON: {invalid}   urgency matched: {urgency_ok}/{len(rows)}")
    print("Checkpoint: at least 10 of 12 passing." if len(rows) == 12 else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    asyncio.run(main(ap.parse_args().limit))
