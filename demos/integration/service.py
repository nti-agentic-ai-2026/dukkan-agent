"""Instructor demo (Session 3, 12:20–12:50): the agent inside a real integration.

    courier ──webhook──▶ /webhooks/courier ──stored──▶ events table
                                                          │  (scheduler, every N seconds)
                                                          ▼
                     fake courier API ◀── retries ── job: get a new slot, agent drafts a message
                                                          │
                                                          ▼
                                     approval queue ──person approves──▶ outbox ("sent", simulated)

What to point out:
- the webhook only stores the event; the slow work happens later in a job
- event_id is an idempotency key: the same webhook twice, or a retried job, never makes two drafts
- the courier call retries with backoff on 503
- the agent drafts; a person approves; nothing is really sent (the outbox is a log)

Run from the repo root (course venv):
    python -m demos.integration.service            # http://127.0.0.1:8090/docs
    python -m demos.integration.send_webhook DK-10517          # in a second terminal
    python -m demos.integration.send_webhook DK-10517 --fail 2 # courier answers 503 twice first
Then GET /approvals, POST /approvals/{id}/approve, GET /outbox.
Add --fake-llm to the service to draft without a model key.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from fastapi import FastAPI, HTTPException  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from dukkan import config  # noqa: E402
from dukkan.db import find_order  # noqa: E402

DB = config.DATA_DIR / "integration_demo.db"
PORT = 8090
SCHEDULER_SECONDS = 10
USE_FAKE_LLM = False
FAILURES_LEFT = {"n": 0}  # fake courier: how many 503s to return before succeeding
_sleep = asyncio.sleep  # the backoff wait (tests replace it)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, type TEXT, order_id TEXT, payload TEXT,
                                           status TEXT, received_at TEXT, attempts INTEGER DEFAULT 0, error TEXT);
        CREATE TABLE IF NOT EXISTS approvals (draft_id TEXT PRIMARY KEY, event_id TEXT UNIQUE, order_id TEXT,
                                              message TEXT, slot TEXT, status TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS outbox (draft_id TEXT, order_id TEXT, message TEXT, sent_at TEXT, channel TEXT);
        """
    )
    return con


class CourierEvent(BaseModel):
    event_id: str
    type: str  # e.g. delivery_failed
    order_id: str
    reason: str = ""


# ---------------------------------------------------------------- the job


async def courier_slot(order_id: str, client: httpx.AsyncClient, attempts: int = 4) -> str:
    """Ask the courier API for a new delivery slot; retry 503s with exponential backoff (1s, 2s, 4s)."""
    for i in range(attempts):
        r = await client.get(f"http://127.0.0.1:{PORT}/fake-courier/slots/{order_id}")
        if r.status_code == 200:
            return r.json()["slot"]
        if r.status_code not in (429, 503) or i == attempts - 1:
            r.raise_for_status()
        wait = 2**i
        print(f"[job] courier answered {r.status_code}; retry {i + 1} in {wait}s")
        await _sleep(wait)
    raise RuntimeError("courier API unavailable")


async def draft_message(order: dict, slot: str) -> str:
    """The agent's part: a short Egyptian-dialect message offering the new slot. A person approves it."""
    if USE_FAKE_LLM:
        return f"أهلاً، للأسف التوصيل لطلبك {order['order_id']} متمّش النهاردة. نقدر نوصّله {slot}، يناسبك؟"
    from google.adk import Agent
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    from dukkan.guardrails.prompt import SECURITY_RULES

    agent = Agent(
        name="delivery_drafter",
        model=config.get_model(),
        instruction="You draft WhatsApp-style messages from Dukkan to customers, in friendly Egyptian dialect, "
        "two sentences at most. Never promise refunds or compensation. Output only the message.\n\n" + SECURITY_RULES,
    )
    service = InMemorySessionService()
    runner = Runner(app_name="integration", agent=agent, session_service=service)
    session = await service.create_session(app_name="integration", user_id="system")
    prompt = (f"The courier failed to deliver order {order['order_id']} ({', '.join(order['items'])}) to {order['city']}. "
              f"Offer the new slot: {slot}. Ask the customer to confirm.")
    text = ""
    async for ev in runner.run_async(user_id="system", session_id=session.id,
                                     new_message=types.Content(role="user", parts=[types.Part(text=prompt)])):
        if ev.content and ev.content.parts:
            text = "".join(p.text or "" for p in ev.content.parts) or text
    return text.strip()


async def process_pending() -> None:
    con = db()
    pending = con.execute("SELECT * FROM events WHERE status = 'pending' ORDER BY received_at").fetchall()
    async with httpx.AsyncClient(timeout=10) as client:
        for ev in pending:
            con.execute("UPDATE events SET attempts = attempts + 1 WHERE event_id = ?", (ev["event_id"],))
            con.commit()
            try:
                order = find_order(ev["order_id"])
                if order is None:
                    raise ValueError(f"unknown order {ev['order_id']}")
                slot = await courier_slot(ev["order_id"], client)
                message = await draft_message(order, slot)
                # event_id is UNIQUE in approvals: a retried job can't create a second draft.
                con.execute(
                    "INSERT OR IGNORE INTO approvals VALUES (?,?,?,?,?,?,?)",
                    ("D-" + uuid.uuid4().hex[:6].upper(), ev["event_id"], ev["order_id"], message, slot, "waiting", now()),
                )
                con.execute("UPDATE events SET status = 'drafted', error = NULL WHERE event_id = ?", (ev["event_id"],))
                print(f"[job] {ev['event_id']}: draft waiting for approval")
            except Exception as e:  # leave it pending; the next run retries it
                con.execute("UPDATE events SET error = ? WHERE event_id = ?", (str(e)[:200], ev["event_id"]))
                print(f"[job] {ev['event_id']}: failed ({e}); will retry")
            con.commit()
    con.close()


async def scheduler() -> None:
    while True:
        await asyncio.sleep(SCHEDULER_SECONDS)
        await process_pending()


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(scheduler())
    print(f"[scheduler] processing pending events every {SCHEDULER_SECONDS}s")
    yield
    task.cancel()


app = FastAPI(title="Dukkan integration demo", lifespan=lifespan)


@app.post("/webhooks/courier")
def courier_webhook(event: CourierEvent):
    """Store the event and return at once. The same event_id twice is accepted but not stored twice."""
    con = db()
    try:
        con.execute("INSERT INTO events (event_id, type, order_id, payload, status, received_at) VALUES (?,?,?,?,?,?)",
                    (event.event_id, event.type, event.order_id, event.model_dump_json(), "pending", now()))
        con.commit()
        return {"status": "accepted", "event_id": event.event_id}
    except sqlite3.IntegrityError:
        return {"status": "duplicate ignored", "event_id": event.event_id}
    finally:
        con.close()


@app.post("/jobs/run-now")
async def run_now():
    """Run the scheduled job immediately (handy during the demo)."""
    await process_pending()
    return {"status": "done"}


@app.get("/events")
def list_events():
    with db() as con:
        return [dict(r) for r in con.execute("SELECT event_id, type, order_id, status, attempts, error FROM events")]


@app.get("/approvals")
def list_approvals():
    with db() as con:
        return [dict(r) for r in con.execute("SELECT * FROM approvals ORDER BY created_at")]


@app.post("/approvals/{draft_id}/approve")
def approve(draft_id: str):
    """A person approves a draft. Sending is simulated: the message goes to the outbox log only."""
    con = db()
    row = con.execute("SELECT * FROM approvals WHERE draft_id = ?", (draft_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "no such draft")
    if row["status"] != "waiting":
        return {"status": f"already {row['status']}"}
    con.execute("UPDATE approvals SET status = 'approved' WHERE draft_id = ?", (draft_id,))
    con.execute("INSERT INTO outbox VALUES (?,?,?,?,?)", (draft_id, row["order_id"], row["message"], now(), "simulated WhatsApp"))
    con.commit()
    con.close()
    print(f"[outbox] SENT (simulated) to the customer of {row['order_id']}: {row['message']}")
    return {"status": "sent (simulated)", "draft_id": draft_id}


@app.get("/outbox")
def outbox():
    with db() as con:
        return [dict(r) for r in con.execute("SELECT * FROM outbox")]


# ---------------------------------------------------------------- fake courier API


@app.post("/fake-courier/fail")
def fail_next(times: int = 2):
    FAILURES_LEFT["n"] = times
    return {"will_fail": times}


@app.get("/fake-courier/slots/{order_id}")
def fake_slot(order_id: str):
    if FAILURES_LEFT["n"] > 0:
        FAILURES_LEFT["n"] -= 1
        raise HTTPException(503, "courier service busy")
    return {"order_id": order_id, "slot": "بكرة من 2 لـ 6 العصر"}


def main():
    global SCHEDULER_SECONDS, USE_FAKE_LLM
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=int, default=SCHEDULER_SECONDS, help="seconds between scheduled job runs")
    ap.add_argument("--fake-llm", action="store_true", help="draft with a template instead of the model")
    ap.add_argument("--reset", action="store_true", help="delete the demo database first")
    args = ap.parse_args()
    SCHEDULER_SECONDS, USE_FAKE_LLM = args.every, args.fake_llm
    if args.reset and DB.exists():
        DB.unlink()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
