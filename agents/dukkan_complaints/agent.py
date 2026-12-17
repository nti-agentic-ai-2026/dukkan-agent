"""Lab 2b: a plan-and-execute workflow for complaints that need several steps.

    customer message -> planner -> executor -> reply
                         |            |
              writes a numbered    follows the plan with the real tools;
              plan to state["plan"] create_ticket waits for the customer's "yes"

The planner has no tools: it only writes the plan. The executor reads the plan
from session state (a {plan} placeholder in its instruction) and carries it out.
The step limit (ADK_MAX_LLM_CALLS) applies to the whole run.

Lab 2c reuses build_complaint_flow() as the complaints specialist.
"""
import os
from google.adk import Agent, Workflow
from google.adk.tools import FunctionTool
from google.genai import types

from dukkan.config import get_model
from dukkan.tools import create_ticket, get_order_status, search_policies

# The planner's reply is saved in session state under this key (output_key below).
# In an instruction, "{plan}" is replaced with that saved value.
PLAN_KEY = "plan"
DRAFT_KEY = "draft_reply"

PLANNER_INSTRUCTION = """You plan how Dukkan's support team handles a customer complaint.
Dukkan is an Egyptian online store. Do not answer the customer and do not call any tools.
Write only the plan.

Write a numbered plan of at most 5 steps. Each step uses one tool, except the last step.

Allowed tools:
- get_order_status: looks up an order's status and details by its order ID.
- search_policies: searches the returns, shipping and warranty policies. Give it the
  customer's question and language: english, arabic, egyptian, franco or mixed.
- create_ticket: hands the case to human staff. The customer must agree first.
No other tools exist.
Agents cannot issue refunds, cancel orders, or change orders. For those, plan a ticket
so staff can handle it.

Rules:
- If the customer gives an order ID, check it with get_order_status first.
- Search the policies before stating any rule about returns, refunds, shipping or warranty.
- Only propose create_ticket when staff action is needed, and say the customer must agree.
- The last step is always: reply to the customer in their language style (English,
  Arabic, Egyptian dialect or Franco-Arabic), citing policy facts as [doc section].
- Choose the language value from how the customer writes: Egyptian words such as
  عايز, ازاي, ليه, دلوقتي mean egyptian; formal Arabic means arabic; Arabic in Latin
  letters (3ayez, 7aga) means franco. Reply in that same style.
- For search_policies, use the customer's own words as the query, in their language.
  Do not translate or shorten it to English keywords.

Example plan, for "طلبت مقاس غلط في DK-10490 وعايز أبدله":
1. get_order_status for DK-10490.
2. search_policies: "طلبت مقاس غلط وعايز أبدله" (language: egyptian).
3. Reply in Egyptian dialect with the order status and the exchange steps, citing the policy.
"""

EXECUTOR_INSTRUCTION = """You are Dukkan's support agent. Dukkan is an Egyptian online store.
Carry out this plan for the customer's complaint:

{plan}

Rules:
- Follow the plan step by step, in order. Do not skip, add or reorder steps.
- Use only the tools the plan names: get_order_status, search_policies, create_ticket.
  No other tools exist. You cannot issue refunds, cancel orders or change orders.
- If a tool returns an error, or the order is not found, stop: do not run the
  remaining tool steps. Tell the customer what went wrong and what they can do next.
- Answer policy questions only from what search_policies returns. Cite every policy
  fact with its source as [doc section], built only from the doc and section fields,
  e.g. [returns.en.md §2.3]. If the results are empty, say our policies don't cover it.
- When the plan reaches a create_ticket step, write one line saying what the ticket
  will contain, then call create_ticket in the same turn. Do not ask the customer for
  confirmation yourself and do not wait for their reply: the system shows them a
  confirmation prompt automatically.
- After the last step, stop and reply to the customer in their language style
  (English, Arabic, Egyptian dialect or Franco-Arabic). Keep it short."""
  
REVIEWER_INSTRUCTION = """You review a support reply before it goes to a Dukkan customer.

The plan:
{plan}

The draft reply:
{draft_reply}

Check the draft against the plan and the customer's message:
- Language: it must match how the customer wrote. Egyptian dialect stays Egyptian,
  formal Arabic stays formal, English stays English, Franco-Arabic stays Franco-Arabic.
- Plan: it covers the plan's last step, and it promises nothing the plan did not do.
  It never promises a refund or a cancellation.
- Citations: keep every [doc section] citation exactly as it is. Never add a new
  citation or a new policy fact.

If the draft passes every check, output it unchanged. Otherwise output one revised
version that fixes only the problems. Output only the final reply to the customer,
with no notes about your review."""


def build_planner(model=None) -> Agent:
    return Agent(
        name="planner",
        model=model or get_model(),
        description="Writes a numbered plan for a complaint using only the real tools.",
        instruction=PLANNER_INSTRUCTION,
        output_key=PLAN_KEY,  # saves the plan to session state
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


def build_executor(model=None) -> Agent:
    return Agent(
        name="executor",
        model=model or get_model(),
        description="Carries out the complaint plan with the order, policy and ticket tools.",
        instruction=EXECUTOR_INSTRUCTION,
        output_key=DRAFT_KEY,
        tools=[
            get_order_status,
            search_policies,
            FunctionTool(create_ticket, require_confirmation=True),
        ],
    )

def build_reviewer(model=None) -> Agent:
    return Agent(
        name="reviewer",
        model=model or get_model(),
        description="Checks the draft reply against the plan and the customer's language.",
        instruction=REVIEWER_INSTRUCTION,
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )
def build_complaint_flow(name: str = "dukkan_complaints", model=None, reflection: bool | None = None) -> Workflow:
    """...keep the docstring..."""
    if reflection is None:
        reflection = os.getenv("COMPLAINTS_REFLECTION", "false").lower() == "true"

    planner = build_planner(model)
    executor = build_executor(model)

    if reflection:
        edges = [("START", planner, executor, build_reviewer(model))]
    else:
        edges = [("START", planner, executor)]

    return Workflow(
        name=name,
        description="Handles complaints that need several steps: plans first, then acts with the real tools.",
        edges=edges,
    )

root_agent = build_complaint_flow()
