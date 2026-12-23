"""Lab 2b: plan-and-execute complaints workflow (scripted models, no keys)."""
from google.adk.runners import Runner
from google.genai import types

from dukkan.testing import ScriptedLlm, call, run_turns, text

PLAN_1 = (
    '1. get_order_status(order_id="DK-10517") to check the delay.\n'
    '2. search_policies(query="item arrived damaged", language="english").\n'
    '3. create_ticket(summary="DK-10517 late and box damaged", priority="high", order_id="DK-10517").\n'
    "4. Reply in English."
)


def _flow(replies, reflection=False):
    """One scripted model for every agent in the flow: replies are used in order
    (planner first, then the executor's calls), and llm.requests records each request."""
    from dukkan_complaints import agent as complaints

    llm = ScriptedLlm(replies=list(replies), requests=[])
    return complaints.build_complaint_flow(name="test_flow", model=llm, reflection=reflection), llm


def _function_calls(events, name):
    return [
        p.function_call
        for ev in events
        for p in (ev.content.parts if ev.content else []) or []
        if p.function_call and p.function_call.name == name
    ]


def test_planner_lists_only_the_real_tools_and_a_step_limit():
    from dukkan_complaints.agent import PLANNER_INSTRUCTION, build_executor, build_planner

    for name in ("get_order_status", "search_policies", "create_ticket"):
        assert name in PLANNER_INSTRUCTION
    assert "No other tools exist" in PLANNER_INSTRUCTION
    assert "at most 5 steps" in PLANNER_INSTRUCTION
    assert build_planner().tools == []  # the planner only plans
    tool_names = {getattr(t, "name", getattr(t, "__name__", "")) for t in build_executor().tools}
    assert tool_names == {"get_order_status", "search_policies", "create_ticket"}


def test_root_agent_is_a_workflow_from_start_to_planner_to_executor():
    from google.adk import Workflow

    from dukkan_complaints.agent import root_agent

    assert isinstance(root_agent, Workflow)
    names = [getattr(x, "name", x) for x in root_agent.edges[0]]
    assert names == ["START", "planner", "executor"]


async def test_plan_is_saved_in_state_and_given_to_the_executor(rag_store, ticket_dir):
    flow, llm = _flow(
        [
            text(PLAN_1),
            call("get_order_status", order_id="DK-10517"),
            call("search_policies", query="item arrived damaged", language="english"),
            call("create_ticket", summary="DK-10517 late and box damaged", priority="high", order_id="DK-10517"),
            text("I'll open a ticket once you confirm."),
        ],
    )
    events, sid, service = await run_turns(flow, ["DK-10517 is late and the box arrived damaged"])
    session = await service.get_session(app_name="test", user_id="u1", session_id=sid)
    assert session.state["plan"] == PLAN_1
    assert PLAN_1 not in (llm.requests[0].config.system_instruction or "")  # the planner's request
    assert PLAN_1 in llm.requests[1].config.system_instruction  # the executor's first request
    assert [c.name for c in _function_calls(events, "get_order_status")] == ["get_order_status"]
    assert list(ticket_dir.glob("T-*.json")) == []  # waiting for the customer's yes
    assert _function_calls(events, "adk_request_confirmation")


async def test_ticket_is_created_only_after_yes(rag_store, ticket_dir):
    flow, _ = _flow(
        [
            text('1. get_order_status(order_id="DK-10533").\n2. create_ticket(...).\n3. Reply in English.'),
            call("get_order_status", order_id="DK-10533"),
            call("create_ticket", summary="Customer charged twice for DK-10533", priority="high", order_id="DK-10533"),
            text("Please confirm the ticket."),
            text("Your ticket has been created; the billing team will contact you."),
        ],
    )
    events, sid, service = await run_turns(flow, ["I was charged twice for DK-10533"])
    assert not _function_calls(events, "issue_refund")
    assert list(ticket_dir.glob("T-*.json")) == []

    req = _function_calls(events, "adk_request_confirmation")[0]
    runner = Runner(app_name="test", agent=flow, session_service=service)
    yes = types.Content(
        role="user",
        parts=[types.Part(function_response=types.FunctionResponse(id=req.id, name="adk_request_confirmation", response={"confirmed": True}))],
    )
    async for _ in runner.run_async(user_id="u1", session_id=sid, new_message=yes):
        pass
    assert len(list(ticket_dir.glob("T-*.json"))) == 1


async def test_stretch_reflection_step_runs_after_the_executor(rag_store):
    flow, llm = _flow(
        [text("1. Reply in Egyptian dialect."), text("We are sorry for the delay."), text("آسفين جدًا على التأخير.")],
        reflection=True,
    )
    events, sid, service = await run_turns(flow, ["الطلب اتأخر ليه؟"])
    assert "We are sorry for the delay." in llm.requests[2].config.system_instruction  # the reviewer's request
    assert events[-1].content.parts[0].text == "آسفين جدًا على التأخير."
