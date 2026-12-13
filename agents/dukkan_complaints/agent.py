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
from google.adk import Agent, Workflow
from google.adk.tools import FunctionTool
from google.genai import types

from dukkan.config import get_model
from dukkan.tools import create_ticket, get_order_status, search_policies

# The planner's reply is saved in session state under this key (output_key below).
# In an instruction, "{plan}" is replaced with that saved value.
PLAN_KEY = "plan"

PLANNER_INSTRUCTION = """You plan how Dukkan's support team handles a customer complaint.
Dukkan is an Egyptian online store. Do not answer the customer and do not call any tools.

Write a numbered plan of at most 5 steps, using only these tools:
- get_order_status: looks up one order by ID (status, dates, items, total). It cannot show payments.
- search_policies: searches Dukkan's returns, shipping and warranty policies.
- create_ticket: records a ticket for the team (the customer must confirm first).

No other tools exist. Agents cannot issue refunds or cancel orders: for those, and for billing
problems like a double charge, the plan asks staff to investigate via a ticket. Never write
"process a refund" or "verify the charge", and never promise a refund or a date.
If there is no order ID, the first step is to ask for it. Never invent one.
End every plan with a reply to the customer. Name the language style of the customer's latest
message only (English, Arabic, Egyptian dialect or Franco-Arabic): if it is written in English,
the style is English, even if earlier messages used another style.
Say a ticket was created only if create_ticket succeeded.

Example plan:
1. get_order_status for DK-10482 to check the delivery date.
2. search_policies for the late-delivery policy.
3. create_ticket asking the team to review compensation.
4. Reply to the customer in English, with the policy source."""

EXECUTOR_INSTRUCTION = """You are Dukkan's support agent.

The plan to carry out:
{plan}

Follow the plan step by step, in order, using only the tools it names.
If a tool returns an error, stop and tell the customer what went wrong.
Cite policy facts as [doc section], for example [returns.en.md §2.3].
Before calling create_ticket, say in one line what the ticket will contain.
Never promise or say you will process a refund: no tool can issue one. Say the team will
investigate and decide. Don't claim you verified a charge; you can only see the order.
Say a ticket was created only if create_ticket succeeded.
After the last step, stop and reply in the customer's language style."""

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
        tools=[
            get_order_status,
            search_policies,
            FunctionTool(create_ticket, require_confirmation=True),
        ],
    )


def build_complaint_flow(name: str = "dukkan_complaints", model=None, reflection: bool | None = None) -> Workflow:
    """Planner then executor, connected in an ADK Workflow.

    Stretch task: add a reviewer agent after the executor that checks the reply
    against the plan and the customer's language, and revises it at most once.
    """
    planner = build_planner(model)
    executor = build_executor(model)
    return Workflow(
        name=name,
        description="Handles complaints that need several steps: plans first, then acts with the real tools.",
        edges=[("START", planner, executor)],
       
    )


root_agent = build_complaint_flow()
