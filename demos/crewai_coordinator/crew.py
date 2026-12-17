"""Instructor demo (Session 2, multi-agent block): the Dukkan team in CrewAI.

Shown pre-built, about 3 minutes, next to the ADK coordinator from Lab 2c.
Same three specialists, CrewAI's way:

- Routing: a manager agent (Process.hierarchical) delegates the task to a
  crew member; nobody writes a routing rule or a graph.
- State: what passes between agents is the task description and outputs.
- Approval: human_input=True on the task, so CrewAI asks in the terminal
  before the final answer. (Tools themselves have no built-in confirmation.)

To keep this venv small, the tools read the store data directly (dukkan/db.py)
and the returns agent reads whole policy files instead of searching Qdrant.

Run from the repo root, in its own venv (see requirements-crewai.txt):
    python demos/crewai_coordinator/crew.py "DK-10482 فين؟"
    python demos/crewai_coordinator/crew.py "The courier was rude and my box was crushed"
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from crewai import LLM, Agent, Crew, Process, Task  # noqa: E402
from crewai.tools import tool  # noqa: E402

from dukkan.config import model_name  # noqa: E402
from dukkan.db import find_order, find_policy, normalise_order_id, save_ticket  # noqa: E402


@tool("get_order_status")
def get_order_status(order_id: str) -> dict:
    """Look up one Dukkan order by its ID (e.g. DK-10482). Read-only."""
    order = find_order(order_id)
    if order is None:
        return {"error": f"order {normalise_order_id(order_id)} not found"}
    order.pop("customer_id", None)
    return order


@tool("get_policy")
def get_policy(topic: str, language: str) -> dict:
    """Full text of a Dukkan policy. topic: returns, shipping or warranty. language: en or ar."""
    return find_policy(topic, language)


@tool("create_ticket")
def create_ticket(summary: str, priority: str, order_id: str = "") -> dict:
    """Create a support ticket for staff. Only after the customer has agreed. priority: low, normal or high."""
    return save_ticket(summary, priority, order_id or None)


def make_llm() -> LLM:
    model_id = model_name()
    if model_id.startswith("gemini"):
        return LLM(model=f"gemini/{model_id}", api_key=os.getenv("GOOGLE_API_KEY"), temperature=0)
    return LLM(model=model_id, temperature=0)


def build_crew(message: str, llm: LLM | None = None, ask_human: bool = True) -> Crew:
    llm = llm or make_llm()
    language = "Reply in the customer's language style (English, Arabic, Egyptian dialect or Franco-Arabic)."
    orders = Agent(
        role="Order specialist",
        goal="Tell customers exactly where their order is, from the order system only.",
        backstory=f"You work at Dukkan, an Egyptian online store. You are read-only. {language}",
        tools=[get_order_status],
        llm=llm,
        allow_delegation=False,
    )
    returns = Agent(
        role="Returns and policy specialist",
        goal="Answer returns, exchange, shipping and warranty questions from Dukkan's policies, citing the section.",
        backstory=f"You know Dukkan's policies and never use general knowledge. {language}",
        tools=[get_policy],
        llm=llm,
        allow_delegation=False,
    )
    complaints = Agent(
        role="Complaints specialist",
        goal="Handle complaints that need a person: plan the steps, then propose a ticket.",
        backstory=f"You can't refund or cancel; you hand cases to staff with create_ticket. {language}",
        tools=[get_order_status, get_policy, create_ticket],
        llm=llm,
        allow_delegation=False,
    )
    task = Task(
        description=(
            f"A Dukkan customer wrote: {message!r}\n"
            "Delegate this to exactly one specialist: orders (where is my order), returns and policy "
            "(returns, exchanges, shipping, warranty), or complaints (damage, rude courier, billing). "
            "Return the specialist's reply to the customer."
        ),
        expected_output="The reply to send to the customer, in their language style, at most four sentences.",
        human_input=ask_human,  # CrewAI asks a person to review before the final answer
    )
    return Crew(
        agents=[orders, returns, complaints],
        tasks=[task],
        process=Process.hierarchical,  # a manager agent decides who does the task
        manager_llm=llm,
        verbose=True,
    )


if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or "DK-10482 فين؟"
    print(build_crew(text).kickoff())
