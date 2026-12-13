"""Lab 2b: a plan-and-execute workflow for complaints that need several steps.

    customer message -> planner -> executor -> reply
                         |            |
              writes a numbered    follows the plan with the real tools;
              plan to state["plan"] create_ticket waits for the customer's "yes"

The planner has no tools: it only writes the plan. The executor reads the plan
from session state (the {plan} placeholder in its instruction) and carries it out.
The step limit (ADK_MAX_LLM_CALLS) applies to the whole run.

Lab 2c reuses build_complaint_flow() as the complaints specialist.
"""
import os

from google.adk import Agent, Workflow
from google.adk.tools import FunctionTool
from google.genai import types

from dukkan.config import get_model
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.tools import create_ticket, get_order_status, search_policies

PLAN_KEY = "plan"  # session state key the planner writes and the executor reads
DRAFT_KEY = "draft_reply"  # used only by the optional reflection step

PLANNER_INSTRUCTION = """You plan how Dukkan's support team handles a customer complaint.
Dukkan is an Egyptian online store. Do not answer the customer and do not call any tools.

Write a numbered plan of at most 5 steps. Each step uses exactly one of these tools,
or is the final reply:
- get_order_status(order_id): check an order's status, dates and items. Read-only.
- search_policies(query, language): find what Dukkan's returns, shipping or warranty policy says. Read-only.
- create_ticket(summary, priority, order_id): hand the case to a person on the team.
  Use it for refunds, billing problems, damaged items, courier or staff complaints, and anything
  the other tools can't solve. The customer must confirm before it is created.
No other tools exist. Dukkan's agents cannot issue refunds, cancel orders or change records.

Rules:
- If the customer gives an order ID, step 1 is get_order_status for it.
- If a policy decides what the customer is entitled to, search it before deciding.
- If the case needs a person, the plan proposes create_ticket with a one-sentence summary.
- The last step is always: reply to the customer in their language style
  (English, Arabic, Egyptian dialect or Franco-Arabic).
- Write the language for search_policies as english, arabic, egyptian, franco or mixed.

Output only the plan, for example:
1. get_order_status(order_id="DK-10517") to check the delay.
2. search_policies(query="item arrived damaged", language="english") for the damage rule.
3. create_ticket(summary="DK-10517 late and box damaged; customer wants a fix", priority="high", order_id="DK-10517").
4. Reply in English: what we found, what the policy says, and that the ticket waits for their confirmation."""

EXECUTOR_INSTRUCTION = """You are Dukkan's support agent. Carry out this plan, step by step, in order:

{plan}

Rules:
- Use only the tools named in the plan. Do not add steps, and do not skip a check.
- If a tool returns an error (for example the order is not found), stop and tell the customer
  what went wrong; do not continue with steps that depend on it.
- Answer policy questions only from search_policies results, and cite them as [doc section],
  for example [returns.en.md §2.3].
- Before calling create_ticket, tell the customer in one line what the ticket will say.
- Stop after the last step. Your final message is the reply to the customer, in their
  language style, at most four sentences."""

REVIEWER_INSTRUCTION = """You check a draft reply from Dukkan's support agent before it is sent.

Plan:
{plan}

Draft reply:
{draft_reply}

Check: does the draft follow the plan, use the customer's language style (English, Arabic,
Egyptian dialect or Franco-Arabic, the same as the customer's message), cite policy facts as
[doc section], and promise nothing the tools didn't do (no refunds, no cancellations)?
If it passes, output the draft unchanged. If not, output a corrected reply. Output only the reply."""


def build_planner(model=None) -> Agent:
    return Agent(
        name="planner",
        model=model or get_model(),
        description="Writes a numbered plan for a complaint using only the real tools.",
        instruction=PLANNER_INSTRUCTION,
        output_key=PLAN_KEY,
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


def build_executor(model=None, output_key: str | None = None) -> Agent:
    return Agent(
        name="executor",
        model=model or get_model(),
        description="Carries out the complaint plan with the order, policy and ticket tools.",
        instruction=EXECUTOR_INSTRUCTION + "\n\n" + SECURITY_RULES,
        tools=[
            get_order_status,
            search_policies,
            FunctionTool(create_ticket, require_confirmation=True),
        ],
        output_key=output_key,
    )


def build_reviewer(model=None) -> Agent:
    """Stretch task: one reflection pass that checks the reply against the plan and language."""
    return Agent(
        name="reviewer",
        model=model or get_model(),
        description="Checks the draft reply against the plan and the customer's language, revising it once.",
        instruction=REVIEWER_INSTRUCTION,
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


def build_complaint_flow(name: str = "dukkan_complaints", model=None, reflection: bool | None = None) -> Workflow:
    """Planner then executor (then, optionally, a reviewer), connected in an ADK Workflow."""
    if reflection is None:
        reflection = os.getenv("COMPLAINTS_REFLECTION", "false").lower() == "true"
    planner = build_planner(model)
    if reflection:
        executor = build_executor(model, output_key=DRAFT_KEY)
        edges = [("START", planner, executor, build_reviewer(model))]
    else:
        edges = [("START", planner, executor := build_executor(model))]
    return Workflow(
        name=name,
        description="Handles complaints that need several steps: plans first, then acts with the real tools.",
        edges=edges,
    )


root_agent = build_complaint_flow()
