"""Lab 2c comparison: the Dukkan team as an explicit LangGraph graph.

    START -> route -> orders ----------------------------> END
                   -> returns ---------------------------> END
                   -> plan_complaint -> complaints ------> END

- Routing is a node that asks the model for a structured decision, plus a
  conditional edge you write yourself (in ADK the coordinator transfers).
- State is an explicit typed object: messages, route and plan.
- Approval: the two tools that write call interrupt(); the graph pauses with
  its state saved by the checkpointer until you resume it with a decision.

Run (uses DUKKAN_MODEL from .env; Qdrant must be running for policy answers):
    python comparison/langgraph_version.py                 # the 8 routing messages
    python comparison/langgraph_version.py --route-only    # routing decisions only (1 call each)
    python comparison/langgraph_version.py --chat          # talk to it; approve tools with y/n
"""
from __future__ import annotations

import argparse
import sys
import time
import uuid
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain.agents import create_agent  # noqa: E402
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage  # noqa: E402
from langchain_core.tools import StructuredTool, tool  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.graph import END, START, MessagesState, StateGraph  # noqa: E402
from langgraph.types import Command, interrupt  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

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

Specialist = Literal["orders", "returns", "complaints"]


class SupportState(MessagesState):
    route: str
    plan: str


class RouteDecision(BaseModel):
    """Which specialist should handle the customer's message."""

    specialist: Specialist = Field(description="orders, returns or complaints")
    reason: str = Field(description="one short sentence")


ROUTER_PROMPT = """You route Dukkan customer messages to one specialist. Don't answer the customer.
- orders: where an order is, when it arrives, what is in it.
- returns: returns, exchanges, refund rules, and any policy question (shipping fees, delivery times, warranty).
  A wrong size or colour is returns.
- complaints: something went wrong and needs a person or several steps: damage, rude couriers, billing, charged twice.
Messages may be English, Arabic, Egyptian dialect or Franco-Arabic (3 = ع, 7 = ح). "arga3" = return."""

PLANNER_PROMPT = """Write a numbered plan (at most 5 steps) for handling this Dukkan complaint, using only these tools:
get_order_status, search_policies, create_ticket. No other tools exist; nobody can issue refunds.
The last step is a reply in the customer's language style. Output only the plan."""


def _approval_tool(fn, name: str, description: str) -> StructuredTool:
    """Wrap a tool that writes so it pauses the graph for a person's decision first."""

    def guarded(**kwargs):
        decision = interrupt({"tool": name, "args": kwargs, "question": f"Approve {name}?"})
        if decision != "approve":
            return {"status": "not created: the customer did not approve"}
        return fn(**kwargs)

    # Same argument names and types as fn, so the model sees the real parameters.
    return StructuredTool.from_function(func=guarded, name=name, description=description, args_schema=tool(fn).args_schema)


def build_graph(model=None, checkpointer=None):
    model = model or make_model()
    router = model.with_structured_output(RouteDecision)

    create_ticket = _approval_tool(_create_ticket, "create_ticket", CREATE_TICKET_DOC)
    create_return_request = _approval_tool(_create_return_request, "create_return_request", CREATE_RETURN_DOC)

    orders = create_agent(
        model,
        [get_order_status],
        system_prompt=f"You answer questions about Dukkan orders. Always call get_order_status first; never guess. {LANGUAGE_RULE}",
        name="orders",
    )
    returns = create_agent(
        model,
        [search_policies, create_return_request],
        system_prompt=(
            "You handle Dukkan returns, exchanges and policy questions. Call search_policies, answer only from its "
            "results and cite [doc section]. Offer create_return_request only when the policy allows the return. "
            + LANGUAGE_RULE
        ),
        name="returns",
    )
    complaints = create_agent(
        model,
        [get_order_status, search_policies, create_ticket],
        system_prompt=(
            "You are Dukkan's complaints agent. Follow the plan in the conversation step by step, using only the tools "
            "it names. Cite policy facts as [doc section]. " + LANGUAGE_RULE
        ),
        name="complaints",
    )

    def route_message(state: SupportState) -> dict:
        decision = router.invoke([SystemMessage(ROUTER_PROMPT), *state["messages"]])
        return {"route": decision.specialist}

    def pick_specialist(state: SupportState) -> str:
        return state["route"]

    def plan_complaint(state: SupportState) -> dict:
        plan = model.invoke([SystemMessage(PLANNER_PROMPT), *state["messages"]]).content
        return {"plan": plan, "messages": [AIMessage(content=f"Plan:\n{plan}", name="planner")]}

    graph = StateGraph(SupportState)
    graph.add_node("route", route_message)
    graph.add_node("orders", orders)
    graph.add_node("returns", returns)
    graph.add_node("plan_complaint", plan_complaint)
    graph.add_node("complaints", complaints)
    graph.add_edge(START, "route")
    graph.add_conditional_edges("route", pick_specialist, {"orders": "orders", "returns": "returns", "complaints": "plan_complaint"})
    graph.add_edge("plan_complaint", "complaints")
    for name in ("orders", "returns", "complaints"):
        graph.add_edge(name, END)
    return graph.compile(checkpointer=checkpointer or InMemorySaver())


def run_message(app, message: str, decide=None) -> dict:
    """Run one message in a new thread. decide(payload) -> "approve"/"reject" answers interrupts;
    without it the run stops at the first interrupt (nothing is written)."""
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = app.invoke({"messages": [HumanMessage(message)]}, config)
    waiting = None
    while result.get("__interrupt__"):
        payload = result["__interrupt__"][0].value
        if decide is None:
            waiting = payload
            break
        result = app.invoke(Command(resume=decide(payload)), config)
    return {"picked": result.get("route", "none"), "reply": final_text(result.get("messages", [])),
            "plan": result.get("plan", ""), "waiting_for_approval": waiting}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--route-only", action="store_true", help="only the routing decision (one model call per message)")
    ap.add_argument("--chat", action="store_true", help="interactive chat; approve tools with y/n")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--delay", type=float, default=0, help="seconds between messages (rate limits)")
    args = ap.parse_args()
    model = make_model()

    if args.chat:
        app = build_graph(model)
        ask = lambda p: "approve" if input(f"  {p['question']} {p['args']} [y/n] ").strip().lower().startswith("y") else "reject"  # noqa: E731
        while (msg := input("you> ").strip()):
            r = run_message(app, msg, decide=ask)
            print(f"  [route: {r['picked']}]\nbot> {r['reply']}\n")
        return

    rows = []
    router = model.with_structured_output(RouteDecision)
    app = None if args.route_only else build_graph(model)
    for i, m in enumerate(ROUTING_MESSAGES[: args.limit or None]):
        if i and args.delay:
            time.sleep(args.delay)
        try:
            if args.route_only:
                d = router.invoke([SystemMessage(ROUTER_PROMPT), HumanMessage(m["message"])])
                r = {"picked": d.specialist, "reply": ""}
            else:
                r = run_message(app, m["message"])
                if r["waiting_for_approval"]:
                    r["reply"] = (r["reply"] + f"  [paused: waiting for approval of {r['waiting_for_approval']['tool']}]").strip()
        except Exception as e:
            r = {"picked": f"error: {type(e).__name__}", "reply": str(e)[:150]}
        rows.append({**m, **r})
    print_score_table(rows)


if __name__ == "__main__":
    main()
