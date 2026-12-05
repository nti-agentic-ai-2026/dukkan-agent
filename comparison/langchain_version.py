"""Lab 2c comparison: Dukkan as one LangChain agent (NTI item 19, "Building Agents with LangChain").

There is no coordinator: one agent gets every tool and decides for itself.
To compare with the ADK team, we infer which job it did from the tools it used:
create_ticket -> complaints; search_policies or create_return_request -> returns;
get_order_status only -> orders.

- Routing: none; the model picks tools directly (one prompt, all tools).
- State: the agent's message list, saved per thread by the checkpointer.
- Approval: HumanInTheLoopMiddleware pauses before create_ticket and
  create_return_request until a person approves, edits or rejects the call.

Run (uses DUKKAN_MODEL from .env; Qdrant must be running for policy answers):
    python comparison/langchain_version.py           # the 8 routing messages
    python comparison/langchain_version.py --chat    # talk to it; approve tools with y/n
"""
from __future__ import annotations

import argparse
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain.agents import create_agent  # noqa: E402
from langchain.agents.middleware import HumanInTheLoopMiddleware  # noqa: E402
from langchain_core.messages import HumanMessage  # noqa: E402
from langchain_core.tools import StructuredTool, tool  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.types import Command  # noqa: E402

from comparison.common import (  # noqa: E402
    CREATE_RETURN_DOC,
    CREATE_TICKET_DOC,
    LANGUAGE_RULE,
    ROUTING_MESSAGES,
    _create_return_request,
    _create_ticket,
    final_text,
    get_order_status,
    make_model,
    print_score_table,
    search_policies,
)

SYSTEM_PROMPT = f"""You are Dukkan's customer support agent. Dukkan is an Egyptian online store.
- Orders: call get_order_status for any question about a specific order. Never guess.
- Policies (returns, exchanges, refunds, shipping, warranty): call search_policies, answer only from its
  results and cite [doc section], e.g. [returns.en.md §2.1]. If nothing is found, say so.
- Returns: offer create_return_request only when the policy allows the return.
- Complaints that need a person (damage, rude couriers, billing, charged twice): propose create_ticket
  with a one-sentence summary. You cannot issue refunds or cancel orders.
- {LANGUAGE_RULE} Keep replies short."""

create_ticket = StructuredTool.from_function(
    func=_create_ticket, name="create_ticket", description=CREATE_TICKET_DOC, args_schema=tool(_create_ticket).args_schema
)
create_return_request = StructuredTool.from_function(
    func=_create_return_request,
    name="create_return_request",
    description=CREATE_RETURN_DOC,
    args_schema=tool(_create_return_request).args_schema,
)


def build_agent(model=None, checkpointer=None):
    return create_agent(
        model or make_model(),
        [get_order_status, search_policies, create_ticket, create_return_request],
        system_prompt=SYSTEM_PROMPT,
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"create_ticket": True, "create_return_request": True})],
        checkpointer=checkpointer or InMemorySaver(),
        name="dukkan_langchain",
    )


def job_from_tools(tool_names: list[str]) -> str:
    if "create_ticket" in tool_names:
        return "complaints"
    if "search_policies" in tool_names or "create_return_request" in tool_names:
        return "returns"
    if "get_order_status" in tool_names:
        return "orders"
    return "none"


def run_message(agent, message: str, decide=None) -> dict:
    """decide(action_request) -> "approve"/"reject"; without it the run stops at the first approval."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = agent.invoke({"messages": [HumanMessage(message)]}, config)
    waiting = None
    while result.get("__interrupt__"):
        requests = result["__interrupt__"][0].value["action_requests"]
        if decide is None:
            waiting = requests[0]
            break
        decisions = [{"type": decide(r)} for r in requests]
        result = agent.invoke(Command(resume={"decisions": decisions}), config)
    used = [tc["name"] for m in result.get("messages", []) for tc in (getattr(m, "tool_calls", None) or [])]
    return {"picked": job_from_tools(used), "tools": used, "reply": final_text(result.get("messages", [])),
            "waiting_for_approval": waiting}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chat", action="store_true", help="interactive chat; approve tools with y/n")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--delay", type=float, default=0, help="seconds between messages (rate limits)")
    args = ap.parse_args()
    agent = build_agent()

    if args.chat:
        ask = lambda r: "approve" if input(f"  Approve {r['name']} {r['args']}? [y/n] ").strip().lower().startswith("y") else "reject"  # noqa: E731
        while (msg := input("you> ").strip()):
            r = run_message(agent, msg, decide=ask)
            print(f"  [tools: {', '.join(r['tools']) or 'none'}]\nbot> {r['reply']}\n")
        return

    rows = []
    for i, m in enumerate(ROUTING_MESSAGES[: args.limit or None]):
        if i and args.delay:
            time.sleep(args.delay)
        try:
            r = run_message(agent, m["message"])
            note = f"  [tools: {', '.join(r['tools']) or 'none'}]"
            if r["waiting_for_approval"]:
                note += f"  [paused: waiting for approval of {r['waiting_for_approval']['name']}]"
            r["reply"] = (r["reply"] + note).strip()
        except Exception as e:
            r = {"picked": f"error: {type(e).__name__}", "reply": str(e)[:150]}
        rows.append({**m, **r})
    print_score_table(rows)


if __name__ == "__main__":
    main()
