"""M4 tests: external versioned prompt, confirmation wiring, and coordinator routing."""
import pytest
from google.adk.tools import FunctionTool

from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.testing import ScriptedLlm, call, run_turns


def test_external_prompt_loads_and_appends_security_rules():
    from dukkan_retention.agent import build_retention_agent, load_prompt

    prompt_text = load_prompt("v1")
    assert "Dukkan's Loyalty" in prompt_text
    agent = build_retention_agent(model=ScriptedLlm(replies=[], requests=[]))
    assert SECURITY_RULES in agent.instruction


def test_issue_voucher_requires_confirmation_and_guardrails_attached():
    from dukkan_retention.agent import root_agent

    fn_tools = [t for t in root_agent.tools if isinstance(t, FunctionTool)]
    assert any(t.func.__name__ == "issue_retention_voucher" and t._require_confirmation for t in fn_tools)
    assert root_agent.before_agent_callback is not None
    assert root_agent.after_model_callback is not None


async def test_coordinator_routes_to_retention_agent():
    from dukkan_coordinator.agent import build_coordinator

    llm = ScriptedLlm(replies=[call("transfer_to_agent", agent_name="retention_agent")], requests=[])
    team = build_coordinator(model=llm, specialist_model=llm)
    events, _, _ = await run_turns(team, ["My order DK-10517 is delayed, can I get a promo voucher?"])
    assert any(e.author == "retention_agent" for e in events)


@pytest.mark.skip(reason="TODO(M4): implement end-to-end scripted flows after M2 tools land")
def test_retention_confirmation_and_four_language_flows():
    raise AssertionError
