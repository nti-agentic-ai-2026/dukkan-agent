"""Lab 2c: coordinator and specialists (scripted models, no keys)."""
from google.adk.runners import Runner
from google.genai import types

from dukkan.routing_set import ROUTING_MESSAGES, SPECIALIST_AGENTS
from dukkan.testing import ScriptedLlm, call, run_turns, text


def _names(tools):
    return {getattr(t, "name", getattr(t, "__name__", "")) for t in tools}


def _calls(events, name):
    return [
        p.function_call
        for ev in events
        for p in (ev.content.parts if ev.content else []) or []
        if p.function_call and p.function_call.name == name
    ]


def test_team_shape_and_permissions():
    from dukkan_coordinator.agent import root_agent

    assert root_agent.name == "dukkan_coordinator"
    assert root_agent.tools == []  # the coordinator only routes
    subs = {a.name: a for a in root_agent.sub_agents}
    assert set(subs) == set(SPECIALIST_AGENTS.values())
    assert _names(subs["order_agent"].tools) == {"get_order_status"}  # read-only
    assert _names(subs["returns_agent"].tools) == {"search_policies", "create_return_request"}
    assert _names(subs["complaints_agent"].tools) == {"complaint_flow"}  # the Lab 2b workflow


def test_tools_that_write_need_confirmation():
    from google.adk.tools import FunctionTool

    from dukkan_coordinator.agent import build_returns_agent

    tool = next(t for t in build_returns_agent().tools if getattr(t, "name", "") == "create_return_request")
    assert isinstance(tool, FunctionTool) and tool._require_confirmation


def test_routing_set_has_eight_messages_in_several_languages():
    assert len(ROUTING_MESSAGES) == 8
    assert {m["expected"] for m in ROUTING_MESSAGES} == {"orders", "returns", "complaints"}
    assert {"english", "arabic", "egyptian", "franco"} <= {m["language"] for m in ROUTING_MESSAGES}


async def test_coordinator_transfers_to_the_order_agent():
    from dukkan_coordinator.agent import build_coordinator

    llm = ScriptedLlm(
        replies=[
            call("transfer_to_agent", agent_name="order_agent"),
            call("get_order_status", order_id="DK-10482"),
            text("طلبك خرج للتوصيل."),
        ],
        requests=[],
    )
    team = build_coordinator(model=llm, specialist_model=llm)
    events, _, _ = await run_turns(team, ["DK-10482 فين؟"])
    authors = [e.author for e in events]
    assert "order_agent" in authors
    assert _calls(events, "get_order_status")[0].args["order_id"] == "DK-10482"


async def test_run_routing_reports_the_specialist():
    import run_routing
    from dukkan_coordinator.agent import build_coordinator

    llm = ScriptedLlm(replies=[call("transfer_to_agent", agent_name="returns_agent")], requests=[])
    r = await run_routing.route_one(build_coordinator(model=llm, specialist_model=llm), "3ayez arga3 el gazma")
    assert r["picked"] == "returns"
    assert len(llm.requests) == 1  # stopped after routing: one model call


async def test_coordinator_answering_itself_is_caught():
    import run_routing
    from dukkan_coordinator.agent import build_coordinator

    llm = ScriptedLlm(replies=[text("Returns are accepted within 14 days.")], requests=[])
    r = await run_routing.route_one(build_coordinator(model=llm, specialist_model=llm), "Can I return shoes?")
    assert r["picked"].startswith("none")


async def test_return_request_waits_for_confirmation(rag_store, returns_dir):
    from dukkan_coordinator.agent import build_coordinator

    llm = ScriptedLlm(
        replies=[
            call("transfer_to_agent", agent_name="returns_agent"),
            call("search_policies", query="exchange wrong colour", language="franco"),
            call("create_return_request", order_id="DK-10490", reason="wrong colour, unworn"),
            text("I'll record the return once you confirm."),
            text("Your return request is recorded."),
        ],
        requests=[],
    )
    team = build_coordinator(model=llm, specialist_model=llm)
    events, sid, service = await run_turns(team, ["el order DK-10490 el lon ghalat, 3ayez arga3o"])
    assert list(returns_dir.glob("R-*.json")) == []
    req = _calls(events, "adk_request_confirmation")[0]
    runner = Runner(app_name="test", agent=team, session_service=service)
    yes = types.Content(
        role="user",
        parts=[types.Part(function_response=types.FunctionResponse(id=req.id, name="adk_request_confirmation", response={"confirmed": True}))],
    )
    async for _ in runner.run_async(user_id="u1", session_id=sid, new_message=yes):
        pass
    saved = list(returns_dir.glob("R-*.json"))
    assert len(saved) == 1 and "DK-10490" in saved[0].read_text(encoding="utf-8")


async def test_complaints_agent_runs_the_lab_2b_workflow(rag_store, ticket_dir):
    from dukkan_coordinator.agent import build_coordinator

    llm = ScriptedLlm(
        replies=[
            call("transfer_to_agent", agent_name="complaints_agent"),
            call("complaint_flow", request="The courier was rude and my box was crushed. language: english"),
            text("1. create_ticket(summary=\"Rude courier, crushed box\", priority=\"high\", order_id=\"\").\n2. Reply in English."),
            call("create_ticket", summary="Rude courier, crushed box", priority="high", order_id=""),
            text("I'll open a ticket once you confirm."),
        ],
        requests=[],
    )
    team = build_coordinator(model=llm, specialist_model=llm)
    events, sid, service = await run_turns(team, ["The courier was rude and my box was crushed"])
    session = await service.get_session(app_name="test", user_id="u1", session_id=sid)
    assert "create_ticket" in session.state.get("plan", "")  # the plan is visible in state
    assert _calls(events, "adk_request_confirmation")
    assert list(ticket_dir.glob("T-*.json")) == []


def test_return_request_rejects_orders_not_delivered(returns_dir):
    from dukkan.tools import create_return_request

    assert "error" in create_return_request("DK-10482", "changed my mind")  # out for delivery
    assert "error" in create_return_request("DK-99999", "x")
    ok = create_return_request("DK-10490", "wrong size, unworn")
    assert ok["status"] == "pending_review" and ok["order_id"] == "DK-10490"
