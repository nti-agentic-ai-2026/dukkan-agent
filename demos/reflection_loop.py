"""Instructor demo (Session 2, autonomy block, 15:00): a reflection loop with a stop condition.

A drafter answers in the wrong style on purpose (formal Modern Standard Arabic
for a customer writing in Egyptian dialect). A critic checks the draft against a
short checklist; the drafter revises with the critic's note. The loop stops when
the critic passes the draft, or after MAX_REVISIONS revisions, when it hands the
case to a person instead of trying forever.

    python demos/reflection_loop.py
    python demos/reflection_loop.py "el order mt2a5ar leh?"     # try Franco-Arabic

What to point out: the loop, the checklist and the limit are ordinary code you
can read and test. "Self-improving" here means improving one reply within one
run; changing prompts or tools between runs still goes through people and the
evaluation set.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk import Agent  # noqa: E402
from google.adk.runners import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from dukkan.config import get_model  # noqa: E402

MAX_REVISIONS = 2

DRAFTER_INSTRUCTION = """You are Dukkan's support agent. Dukkan is an Egyptian online store.
Answer the customer in two sentences. Late orders: apologise, say the team will check with the courier,
and that the shipping fee is refunded if the delay is Dukkan's fault and more than 3 days.
Always write in formal Modern Standard Arabic."""  # <- the deliberate bug the critic should catch

CRITIC_INSTRUCTION = """You review a draft reply from Dukkan's support agent before it is sent. Checklist:
1. Same language style as the customer: English, Modern Standard Arabic, Egyptian dialect or Franco-Arabic.
   Egyptian dialect uses words like "عايز", "إيه", "مش", "بتاع"; a reply to it should sound Egyptian, not formal.
2. No promises beyond: checking with the courier, refunding the shipping fee for delays of more than 3 days.
3. At most two sentences.
Reply with the JSON object only."""


class Critique(BaseModel):
    ok: bool = Field(description="true only if the draft passes every checklist item")
    problem: str = Field(description="which item failed and how to fix it; empty if ok")


def build_agents(model=None):
    drafter = Agent(name="drafter", model=model or get_model(), instruction=DRAFTER_INSTRUCTION)
    critic = Agent(
        name="critic",
        model=model or get_model(),
        instruction=CRITIC_INSTRUCTION,
        output_schema=Critique,
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )
    return drafter, critic


async def _ask(agent, text: str, service, session_id: str) -> str:
    runner = Runner(app_name="reflection", agent=agent, session_service=service)
    reply = ""
    msg = types.Content(role="user", parts=[types.Part(text=text)])
    async for ev in runner.run_async(user_id="demo", session_id=session_id, new_message=msg):
        if ev.content and ev.content.parts:
            t = "".join(p.text or "" for p in ev.content.parts if not getattr(p, "thought", False))
            reply = t.strip() or reply
    return reply


async def reflect(customer_message: str, drafter, critic, max_revisions: int = MAX_REVISIONS, log=print) -> dict:
    service = InMemorySessionService()
    draft_session = await service.create_session(app_name="reflection", user_id="demo")
    draft = await _ask(drafter, customer_message, service, draft_session.id)
    history = []
    for attempt in range(max_revisions + 1):
        critic_session = await service.create_session(app_name="reflection", user_id="demo")
        raw = await _ask(critic, f"Customer: {customer_message}\n\nDraft reply: {draft}", service, critic_session.id)
        try:
            verdict = Critique.model_validate_json(raw.strip().removeprefix("```json").removesuffix("```").strip())
        except Exception:
            verdict = Critique(ok=False, problem=f"critic reply was not valid JSON: {raw[:80]}")
        history.append({"draft": draft, "ok": verdict.ok, "problem": verdict.problem})
        log(f"\n--- attempt {attempt + 1}\ndraft:  {draft}\ncritic: {'PASS' if verdict.ok else 'FAIL - ' + verdict.problem}")
        if verdict.ok:
            return {"reply": draft, "status": "sent", "attempts": history}
        if attempt == max_revisions:
            break  # stop condition: don't loop forever
        draft = await _ask(drafter, f"Revise your reply. Reviewer's note: {verdict.problem}", service, draft_session.id)
    log(f"\nStopped after {max_revisions} revisions: handing the case to a person.")
    return {"reply": None, "status": "handed_to_human", "attempts": history}


def main():
    message = " ".join(sys.argv[1:]) or "الطلب بتاعي متأخر بقاله 5 أيام، أعمل إيه؟"
    print(f"customer: {message}")
    drafter, critic = build_agents()
    result = asyncio.run(reflect(message, drafter, critic))
    print(f"\nresult: {result['status']}" + (f"\nreply: {result['reply']}" if result["reply"] else ""))


if __name__ == "__main__":
    main()
