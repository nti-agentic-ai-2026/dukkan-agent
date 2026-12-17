"""Exercise ADK transfers, real order lookups and confirmation without a provider."""
import json
from types import SimpleNamespace

import pytest

import run_routing
from dukkan import config
from dukkan.guardrails import attach_guardrails
from dukkan.rag.ingest import ingest
from dukkan.routing_set import RETENTION_MESSAGES
from dukkan.service import AgentService
from dukkan.testing import ScriptedLlm, call, run_turns, text
from dukkan_coordinator.agent import build_coordinator
from dukkan_retention import agent as retention


@pytest.fixture(autouse=True)
def voucher_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "VOUCHER_DIR", tmp_path / "vouchers")
    return config.VOUCHER_DIR


def team_with(*replies):
    model = ScriptedLlm(replies=list(replies), requests=[])
    return attach_guardrails(build_coordinator(model=model, specialist_model=model))


def test_standalone_and_team_have_independent_guarded_agents():
    team = team_with()
    specialist = next(a for a in team.sub_agents if a.name == "dukkan_retention")
    assert specialist.parent_agent is team
    assert retention.root_agent.parent_agent is None
    for agent in (specialist, retention.root_agent):
        assert agent.before_agent_callback and agent.after_model_callback


async def test_routing_runner_recognises_retention():
    team = team_with(call("transfer_to_agent", agent_name="dukkan_retention"))
    case = RETENTION_MESSAGES[0]
    result = await run_routing.route_one(team, case["message"])
    assert result["picked"] == case["expected"]


async def test_order_followup_reaches_retention_with_the_same_order(monkeypatch):
    monkeypatch.setattr(config, "DEMO_CUSTOMER_ID", "C-1001")
    team = team_with(
        call("transfer_to_agent", agent_name="order_agent"),
        call("get_order_status", order_id="DK-10517"),
        text("Your delivery was late."),
        call("transfer_to_agent", agent_name="dukkan_coordinator"),
        call("transfer_to_agent", agent_name="dukkan_retention"),
        text("I can check eligibility for that order."),
    )
    service = AgentService(team)
    first = await service.run_agent(None, "Where is DK-10517?")
    followup = await service.run_agent(first.session_id, "Can I get compensation for the delay?")
    assert first.agents == ["dukkan_coordinator", "order_agent"]
    assert followup.agents == ["order_agent", "dukkan_coordinator", "dukkan_retention"]
    assert "DK-10517" in team.model.requests[-1].config.system_instruction
    assert not followup.pending


async def test_real_history_eligibility_and_change_of_topic(monkeypatch):
    monkeypatch.setattr(config, "DEMO_CUSTOMER_ID", "C-1001")
    team = team_with(
        call("transfer_to_agent", agent_name="dukkan_retention"),
        call("get_customer_history"),
        call("check_retention_eligibility", order_id="DK-10517"),
        text("راجعت طلبك، واتأكدت إنه اتأخر."),
        call("transfer_to_agent", agent_name="dukkan_coordinator"),
        call("transfer_to_agent", agent_name="order_agent"),
        call("get_order_status", order_id="DK-10482"),
        text("طلبك خرج للتوصيل."),
    )
    events, _, _ = await run_turns(team, ["ممكن تعويض لتأخير DK-10517؟", "طيب الأوردر DK-10482 فين؟"])
    transfers = [
        (event.author, action.args["agent_name"])
        for event in events for action in event.get_function_calls()
        if action.name == "transfer_to_agent"
    ]
    assert transfers == [
        ("dukkan_coordinator", "dukkan_retention"),
        ("dukkan_retention", "dukkan_coordinator"),
        ("dukkan_coordinator", "order_agent"),
    ]
    results = [r for event in events for r in event.get_function_responses()]
    history = next(r.response for r in results if r.name == "get_customer_history")
    assert history == {"order_count": 9, "non_cancelled_spend_egp": 30180, "tier": "vip"}
    decision = next(r.response for r in results if r.name == "check_retention_eligibility")
    assert decision["eligible"] and decision["order_id"] == "DK-10517"
    assert (decision["discount_percent"], decision["cap_egp"]) == (15, 300)
    assert not any("voucher" in r.name for r in results)


@pytest.mark.parametrize("order_id", ["DK-10445", "DK-10490"])
def test_cancelled_and_on_time_orders_do_not_qualify(order_id):
    ctx = SimpleNamespace(state={"customer_id": "C-1001"})
    decision = retention.check_retention_eligibility(order_id, ctx)
    assert decision["eligible"] is False
    assert "discount_percent" not in decision


def test_session_required_and_foreign_orders_hidden():
    ctx = SimpleNamespace(state={})
    assert "error" in retention.get_customer_history(ctx)
    assert "error" in retention.check_retention_eligibility("DK-10517", ctx)
    ctx.state["customer_id"] = "C-1002"
    assert retention.check_retention_eligibility("DK-10517", ctx) == {"error": "order DK-10517 not found"}
    assert "current_order" not in ctx.state


def test_search_scopes_topic_and_language(rag_store, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "POLICY_DIR", tmp_path)
    for name in ("shipping.ar.md", "promotions.en.md", "promotions.ar.md"):
        (tmp_path / name).write_text("## 1. Voucher\nVoucher policy", encoding="utf-8")
    ingest(quiet=True)
    results = retention.search_policies("Voucher", "egyptian")["results"]
    assert [(hit["doc"], hit["section"]) for hit in results] == [("promotions.ar.md", "§1")]
    both = retention.search_policies("Voucher", "franco")["results"]
    assert {hit["doc"] for hit in both} == {"promotions.ar.md", "promotions.en.md"}


@pytest.mark.parametrize("approved", [False, True])
async def test_confirmation_controls_tool_execution(monkeypatch, approved, voucher_dir, rag_store, tmp_path):
    monkeypatch.setattr(config, "DEMO_CUSTOMER_ID", "C-1001")
    monkeypatch.setattr(config, "POLICY_DIR", tmp_path)
    (tmp_path / "promotions.en.md").write_text(
        "## 1. Late orders\nVIP customers get 15% up to 300 EGP for late orders.", encoding="utf-8"
    )
    ingest(quiet=True)
    team = team_with(
        call("transfer_to_agent", agent_name="dukkan_retention"),
        call("get_customer_history"),
        call("check_retention_eligibility", order_id="DK-10517"),
        call("search_policies", query="late orders", language="english"),
        call("issue_retention_voucher", order_id="DK-10517"),
        text("Confirm 15% up to 300 EGP for 30 days? [promotions.en.md §1]"),
        text("Voucher issued." if approved else "No voucher issued."),
    )
    service = AgentService(team)
    turn = await service.run_agent(None, "Yes, issue a voucher for DK-10517.")
    assert not voucher_dir.exists()
    (pending,) = turn.pending
    assert pending["tool"] == "issue_retention_voucher"
    assert pending["args"] == {"order_id": "DK-10517"}
    await service.confirm(turn.session_id, pending["confirmation_id"], approved)
    if not approved:
        assert not voucher_dir.exists()
        return
    path = voucher_dir / "DK-10517.json"
    assert list(voucher_dir.iterdir()) == [path]
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["percent"] == 15 and saved["amount_egp"] == saved["cap_egp"] == 300
    assert saved["stackable"] is False and saved["customer_id"] == "C-1001"
    ctx = SimpleNamespace(state={"customer_id": "C-1001"})
    again = retention.check_retention_eligibility("dk10517", ctx)
    assert not again["eligible"] and "already has a voucher" in again["reason"]
