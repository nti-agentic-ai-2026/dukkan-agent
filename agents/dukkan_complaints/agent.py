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
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.tools import create_ticket, get_order_status, search_policies

# The planner's reply is saved in session state under this key (output_key below).
# In an instruction, "{plan}" is replaced with that saved value.
PLAN_KEY = "plan"
DRAFT_KEY = "draft_reply"  # used only by the optional reflection step

PLANNER_INSTRUCTION = """You plan how Dukkan's support team handles a customer complaint.
Dukkan is an Egyptian online store. Do not answer the customer and do not call any tools.

Write a numbered plan of at most 5 steps. You may only plan with these tools:
- get_order_status: look up one order by its ID (format DK-12345) to check its status and dates.
- search_policies: search the returns, shipping and warranty policies. Write the query in the same
  language you pass, because the search filters by language: an Arabic query for language="arabic",
  an English query for language="english", or language="both" when the customer mixes languages.
  Exchanges and wrong sizes are covered by the returns policy, not by a separate one.
- create_ticket: open a support ticket for a person on the team; the customer must confirm first.
No other tools exist. Agents cannot issue refunds, cancel orders or change records; for those,
plan a ticket instead.
Do not write [doc section] citations in the plan: you have not read the policies yet, so any section
you write would be invented. The executor cites what search_policies returns.
End every plan with a reply to the customer in their language style (English, Arabic, Egyptian
dialect or Franco-Arabic).

Example plan for "DK-10517 is late and the box arrived damaged":
1. get_order_status(order_id="DK-10517") to check the delay and delivery date.
2. search_policies(query="item arrived damaged", language="english") to check the return window.
3. create_ticket(summary="DK-10517 late and box damaged", priority="high", order_id="DK-10517").
4. Reply in English: apologise, cite the damaged-item section that search_policies returned, and tell
   the customer the ticket is waiting for their confirmation."""

EXECUTOR_INSTRUCTION = """You are Dukkan's support agent, carrying out a complaint plan.
Dukkan is an Egyptian online store. The plan for this conversation is:

{plan}

Follow the plan step by step, in order, using only the tools it names:
- get_order_status(order_id) for order facts. Never guess a status or a date.
- search_policies(query, language) for policy facts, and answer only from what it returns. If it
  returns no relevant policy, retry once with a rephrased query in the same language; only then say
  the policies do not cover the question.
- create_ticket(summary, priority, order_id) to open a ticket after the customer confirms.
If a tool returns an error, stop following the plan and tell the customer what failed.
Cite every policy fact as [doc section], exactly as search_policies returns it.
When you reach create_ticket, say in one line what the ticket will contain and call create_ticket in
the same turn: ADK shows the customer a confirmation prompt and only creates the ticket after they
say yes. Never say a ticket exists before it is created.
Do not invent extra steps, tools or citations. Stop after the last step and reply in the customer's
language style (English, Arabic, Egyptian dialect or Franco-Arabic)."""


REVIEWER_INSTRUCTION = """You review a Dukkan support reply before it is sent to the customer.

The plan for this complaint is:

{plan}

The reply the support agent wrote is:

{draft_reply}

Check the reply against the plan and the customer's message:
- Does it follow the plan steps and stop after the last one?
- Does it cite policy facts as [doc section], exactly as search_policies returned them?
- Is it in the customer's language style (English, Arabic, Egyptian dialect or Franco-Arabic)?
- Does it avoid promising refunds, cancellations or other actions the team cannot do?

If the reply is correct, return it unchanged. If not, rewrite it once, keeping it short and polite.
Return only the final reply text for the customer: no review notes and no headings."""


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
        instruction=EXECUTOR_INSTRUCTION + "\n\n" + SECURITY_RULES,
        # The reviewer (stretch) reads the draft from session state.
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
        description="Checks the executor's reply against the plan and the customer's language, and revises it once.",
        instruction=REVIEWER_INSTRUCTION,
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


def build_complaint_flow(name: str = "dukkan_complaints", model=None, reflection: bool | None = None) -> Workflow:
    """Planner then executor, connected in an ADK Workflow.

    With reflection=True, a reviewer runs after the executor, checks the reply
    against the plan and the customer's language, and revises it at most once.
    reflection=None reads COMPLAINTS_REFLECTION from .env (off by default).
    """
    if reflection is None:
        reflection = os.getenv("COMPLAINTS_REFLECTION", "false").strip().lower() == "true"
    planner = build_planner(model)
    executor = build_executor(model)
    chain = ("START", planner, executor, build_reviewer(model)) if reflection else ("START", planner, executor)
    return Workflow(
        name=name,
        description="Handles complaints that need several steps: plans first, then acts with the real tools.",
        edges=[chain],
    )


root_agent = build_complaint_flow()
