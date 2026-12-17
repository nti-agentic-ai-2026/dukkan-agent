"""Lab 2c: check which specialist the coordinator picks for 8 test messages.

    python run_routing.py             # routing only: one model call per message
    python run_routing.py --full      # also let the specialist answer (more calls)
    python run_routing.py --limit 4   # first 4 messages only (rate limits)
    python run_routing.py --retention # only the four multilingual retention cases

Each message runs in a fresh session. A message counts as routed correctly when
the coordinator's first transfer goes to the expected specialist. Target: 7 of 8.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agents"))

from google.adk.runners import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402

from dukkan.config import model_name  # noqa: E402
from dukkan.routing_set import RETENTION_MESSAGES, ROUTING_MESSAGES, SPECIALIST_AGENTS  # noqa: E402

AGENT_TO_SPECIALIST = {v: k for k, v in SPECIALIST_AGENTS.items()}


def _final_text(events) -> str:
    for ev in reversed(events):
        if ev.content and ev.content.parts:
            t = "".join(p.text or "" for p in ev.content.parts if not getattr(p, "thought", False))
            if t.strip():
                return t.strip()
    return ""


async def route_one(agent, message: str, full: bool = False) -> dict:
    """Run one message; return the specialist picked, or the coordinator's own reply."""
    service = InMemorySessionService()
    runner = Runner(app_name="routing", agent=agent, session_service=service)
    session = await service.create_session(app_name="routing", user_id="tester")
    events, picked = [], None
    msg = types.Content(role="user", parts=[types.Part(text=message)])
    async for ev in runner.run_async(user_id="tester", session_id=session.id, new_message=msg):
        events.append(ev)
        for p in (ev.content.parts if ev.content else []) or []:
            if p.function_call and p.function_call.name == "transfer_to_agent" and picked is None:
                picked = AGENT_TO_SPECIALIST.get((p.function_call.args or {}).get("agent_name"), "unknown")
        if picked and not full:
            break  # routing decided; skip the specialist's calls to save quota
    reply = _final_text(events) if (full or not picked) else ""
    return {"picked": picked or "none (answered itself)", "reply": reply, "events": events}


async def main_async(args):
    from dukkan_coordinator.agent import root_agent

    cases = RETENTION_MESSAGES if args.retention else ROUTING_MESSAGES
    messages = cases[: args.limit] if args.limit else cases
    print(f"Coordinator model: {model_name()}   specialists: {model_name('SPECIALIST_MODEL')}\n")
    print(f"{'id':<4} {'expected':<11} {'picked':<22} ok   message")
    correct = 0
    for i, m in enumerate(messages):
        if i and args.delay:
            time.sleep(args.delay)
        try:
            r = await route_one(root_agent, m["message"], full=args.full)
        except Exception as e:  # keep going: one rate-limit error shouldn't lose the other results
            r = {"picked": f"error: {type(e).__name__}", "reply": str(e)[:120]}
        ok = r["picked"] == m["expected"]
        correct += ok
        print(f"{m['id']:<4} {m['expected']:<11} {r['picked']:<22} {'yes' if ok else 'NO ':<4} {m['message']}")
        if r["reply"]:
            print(f"     reply: {r['reply'][:200]}")
    print(f"\n{correct}/{len(messages)} routed correctly." + ("  Target: 7 of 8." if len(messages) == 8 else ""))
    return correct


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", action="store_true", help="let the specialist answer too")
    ap.add_argument("--retention", action="store_true", help="run the ADK retention cases")
    ap.add_argument("--limit", type=int, default=0, help="only the first N messages")
    ap.add_argument("--delay", type=float, default=0, help="seconds to wait between messages (rate limits)")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
