"""Lab 2c comparison: the LangGraph and LangChain versions run on a scripted chat model."""
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ScriptedChatModel(BaseChatModel):
    """Returns the scripted AIMessages in order; records the messages it was sent."""

    responses: list = []
    seen: list = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        self.seen.append(messages)
        msg = self.responses.pop(0) if self.responses else AIMessage(content="(no more scripted replies)")
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def bind_tools(self, tools, **kwargs):
        return self


def tool_call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call_{name}"}])


def route(specialist):
    return tool_call("RouteDecision", specialist=specialist, reason="test")


def test_langgraph_routes_orders_and_answers():
    from comparison.langgraph_version import build_graph, run_message

    model = ScriptedChatModel(
        responses=[route("orders"), tool_call("get_order_status", order_id="DK-10482"), AIMessage(content="Out for delivery.")],
        seen=[],
    )
    r = run_message(build_graph(model), "Where is my order DK-10482?")
    assert r["picked"] == "orders" and r["reply"] == "Out for delivery."


def test_langgraph_complaint_plans_then_pauses_for_approval(ticket_dir):
    from comparison.langgraph_version import build_graph, run_message

    model = ScriptedChatModel(
        responses=[
            route("complaints"),
            AIMessage(content="1. create_ticket\n2. Reply in English."),
            tool_call("create_ticket", summary="Rude courier, crushed box", priority="high", order_id=""),
            AIMessage(content="Ticket created."),
        ],
        seen=[],
    )
    app = build_graph(model)
    r = run_message(app, "The courier was rude and my box was crushed")
    assert r["picked"] == "complaints" and "create_ticket" in r["plan"]
    assert r["waiting_for_approval"]["tool"] == "create_ticket"
    assert list(ticket_dir.glob("T-*.json")) == []  # paused: nothing written

    model.responses = [
        route("complaints"),
        AIMessage(content="1. create_ticket\n2. Reply."),
        tool_call("create_ticket", summary="Rude courier, crushed box", priority="high", order_id=""),
        AIMessage(content="Ticket created."),
    ]
    r = run_message(app, "The courier was rude and my box was crushed", decide=lambda p: "approve")
    assert len(list(ticket_dir.glob("T-*.json"))) == 1 and r["reply"] == "Ticket created."


def test_langchain_single_agent_pauses_before_return_request(returns_dir):
    from comparison.langchain_version import build_agent, run_message

    model = ScriptedChatModel(
        responses=[
            tool_call("create_return_request", order_id="DK-10490", reason="wrong colour"),
            AIMessage(content="Return recorded."),
        ],
        seen=[],
    )
    agent = build_agent(model)
    r = run_message(agent, "el order DK-10490 el lon ghalat")
    assert r["picked"] == "returns" and r["waiting_for_approval"]["name"] == "create_return_request"
    assert list(returns_dir.glob("R-*.json")) == []

    model.responses = [tool_call("create_return_request", order_id="DK-10490", reason="wrong colour"), AIMessage(content="Return recorded.")]
    r = run_message(agent, "el order DK-10490 el lon ghalat", decide=lambda req: "approve")
    assert len(list(returns_dir.glob("R-*.json"))) == 1


def test_langchain_job_is_inferred_from_tools():
    from comparison.langchain_version import job_from_tools

    assert job_from_tools(["get_order_status", "create_ticket"]) == "complaints"
    assert job_from_tools(["search_policies"]) == "returns"
    assert job_from_tools(["get_order_status"]) == "orders"
    assert job_from_tools([]) == "none"


def test_model_ids_are_mapped_for_litellm(monkeypatch):
    from comparison.common import make_model

    monkeypatch.setenv("DUKKAN_MODEL", "gemini-flash-latest")
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    assert make_model().model == "gemini/gemini-flash-latest"
    monkeypatch.setenv("DUKKAN_MODEL", "groq/openai/gpt-oss-20b")
    assert make_model().model == "groq/openai/gpt-oss-20b"
