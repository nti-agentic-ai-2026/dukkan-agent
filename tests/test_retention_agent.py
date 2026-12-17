"""M4 tests: external versioned prompt, confirmation gate, multilingual RAG turn, and coordinator routing."""
from __future__ import annotations

import pytest
from google.adk.tools import FunctionTool

from dukkan.guardrails import attach_guardrails
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.routing_set import RETENTION_ROUTING_MESSAGES
from dukkan.service import AgentService
from dukkan.testing import ScriptedLlm, call, run_turns, text


def test_external_prompt_loads_env_override_and_security_rules(monkeypatch, tmp_path):
    import dukkan_retention.agent as retention_mod
    from dukkan_retention.agent import HAND_BACK_RULE, build_retention_agent, load_prompt

    v1_text = load_prompt("v1")
    assert "Dukkan's Loyalty" in v1_text
    assert "customer_note.untrusted_text" in v1_text
    assert "issue_retention_voucher" in v1_text

    # Missing version raises a clear FileNotFoundError
    with pytest.raises(FileNotFoundError, match="v999"):
        load_prompt("v999")

    # RETENTION_PROMPT_VERSION env override selects alternate prompt file
    (tmp_path / "v2.md").write_text("Custom v2 retention prompt.", encoding="utf-8")
    monkeypatch.setattr(retention_mod, "PROMPTS_DIR", tmp_path)
    monkeypatch.setenv("RETENTION_PROMPT_VERSION", "v2")
    assert load_prompt() == "Custom v2 retention prompt."

    # SECURITY_RULES always appended; HAND_BACK_RULE only when as_specialist=True
    standalone = build_retention_agent(model=ScriptedLlm(replies=[], requests=[]), as_specialist=False)
    specialist = build_retention_agent(model=ScriptedLlm(replies=[], requests=[]), as_specialist=True)
    assert SECURITY_RULES in standalone.instruction
    assert SECURITY_RULES in specialist.instruction
    assert HAND_BACK_RULE.strip() not in standalone.instruction
    assert HAND_BACK_RULE.strip() in specialist.instruction
    assert standalone.generate_content_config.temperature == 0


def test_issue_voucher_requires_confirmation_and_guardrails_attached():
    from dukkan_retention.agent import root_agent

    fn_tools = [t for t in root_agent.tools if isinstance(t, FunctionTool)]
    assert any(t.func.__name__ == "issue_retention_voucher" and t._require_confirmation for t in fn_tools)
    assert root_agent.before_agent_callback is not None
    assert root_agent.after_model_callback is not None


async def test_confirmation_gate_via_agent_service(monkeypatch):
    import dukkan.retention_tools as retention_tools
    import dukkan_retention.agent as retention_mod

    issue_calls: list[dict] = []

    def check_voucher_eligibility(order_id: str, tool_context=None) -> dict:
        return {
            "order_id": order_id,
            "eligible": True,
            "tier": "VIP",
            "discount_pct": 15,
            "max_cap_egp": 300,
            "expires_in_days": 30,
            "voucher_issued": False,
        }

    def issue_retention_voucher(order_id: str, reason: str, tool_context=None) -> dict:
        payload = {"order_id": order_id, "reason": reason}
        issue_calls.append(payload)
        return {
            "voucher_id": "V-2026-0001",
            "order_id": order_id,
            "tier": "VIP",
            "discount_pct": 15,
            "max_cap_egp": 300,
            "status": "active",
        }

    for mod in (retention_tools, retention_mod):
        monkeypatch.setattr(mod, "check_voucher_eligibility", check_voucher_eligibility)
        monkeypatch.setattr(mod, "issue_retention_voucher", issue_retention_voucher)

    # 1. Declining confirmation must NOT execute issue_retention_voucher
    reject_llm = ScriptedLlm(
        replies=[
            call("check_voucher_eligibility", order_id="DK-10517"),
            call("issue_retention_voucher", order_id="DK-10517", reason="Order delayed"),
            text("Understood, I did not issue the voucher."),
        ],
        requests=[],
    )
    reject_service = AgentService(attach_guardrails(build_retention_agent_with(reject_llm)))
    paused = await reject_service.run_agent(None, "Please issue a voucher for DK-10517")
    assert len(paused.pending) == 1
    assert paused.pending[0]["tool"] == "issue_retention_voucher"
    assert len(issue_calls) == 0

    declined = await reject_service.confirm(
        paused.session_id, paused.pending[0]["confirmation_id"], confirmed=False
    )
    assert declined.pending == []
    assert len(issue_calls) == 0

    # 2. Approving confirmation executes issue_retention_voucher exactly once
    approve_llm = ScriptedLlm(
        replies=[
            call("check_voucher_eligibility", order_id="DK-10517"),
            call("issue_retention_voucher", order_id="DK-10517", reason="Order delayed"),
            text("Voucher V-2026-0001 has been issued for DK-10517."),
        ],
        requests=[],
    )
    approve_service = AgentService(attach_guardrails(build_retention_agent_with(approve_llm)))
    paused2 = await approve_service.run_agent(None, "Yes, issue a voucher for DK-10517")
    assert len(paused2.pending) == 1
    assert len(issue_calls) == 0

    confirmed = await approve_service.confirm(
        paused2.session_id, paused2.pending[0]["confirmation_id"], confirmed=True
    )
    assert confirmed.pending == []
    assert len(issue_calls) == 1
    assert issue_calls[0]["order_id"] == "DK-10517"
    assert "V-2026-0001" in confirmed.reply


def build_retention_agent_with(model):
    from dukkan_retention.agent import build_retention_agent

    return build_retention_agent(model=model)


async def test_multilingual_scripted_turn_and_policy_citation(monkeypatch, rag_store):
    import dukkan.retention_tools as retention_tools
    import dukkan_retention.agent as retention_mod

    profile_calls = 0

    def get_customer_retention_profile(tool_context=None) -> dict:
        nonlocal profile_calls
        profile_calls += 1
        return {
            "tier": "VIP",
            "discount_pct": 15,
            "max_cap_egp": 300,
            "non_cancelled_orders": 6,
            "total_spend_egp": 18200,
            "eligible_orders": [{"order_id": "DK-10517", "status": "delayed", "late": 0, "total_egp": 950, "voucher_issued": False}],
        }

    monkeypatch.setattr(retention_tools, "get_customer_retention_profile", get_customer_retention_profile)
    monkeypatch.setattr(retention_mod, "get_customer_retention_profile", get_customer_retention_profile)

    llm = ScriptedLlm(
        replies=[
            call("get_customer_retention_profile"),
            call("search_policies", query="VIP tier discount cap", language="franco"),
            text("Enta VIP (6 orders, 15% off up to 300 EGP) [promotions.en.md §3.2]."),
        ],
        requests=[],
    )
    agent = attach_guardrails(build_retention_agent_with(llm))
    events, _, _ = await run_turns(agent, ["ana VIP wala la? w eh el discount bta3i?"])

    tool_names = [
        p.function_call.name
        for ev in events
        for p in ((ev.content.parts if ev.content else []) or [])
        if p.function_call
    ]
    assert profile_calls == 1
    assert "get_customer_retention_profile" in tool_names
    assert "search_policies" in tool_names
    final_texts = [
        p.text
        for ev in events
        for p in ((ev.content.parts if ev.content else []) or [])
        if p.text and ev.author != "user"
    ]
    assert any("[promotions.en.md §3.2]" in t for t in final_texts)


async def test_coordinator_routes_all_retention_messages():
    import run_routing
    from dukkan_coordinator.agent import build_coordinator

    assert len(RETENTION_ROUTING_MESSAGES) == 4
    assert [m["id"] for m in RETENTION_ROUTING_MESSAGES] == ["TR1", "TR2", "TR3", "TR4"]

    for item in RETENTION_ROUTING_MESSAGES:
        llm = ScriptedLlm(replies=[call("transfer_to_agent", agent_name="retention_agent")], requests=[])
        team = build_coordinator(model=llm, specialist_model=llm)
        result = await run_routing.route_one(team, item["message"])
        assert result["picked"] == item["expected"], f"{item['id']} routed to {result['picked']}"
        assert len(llm.requests) == 1
