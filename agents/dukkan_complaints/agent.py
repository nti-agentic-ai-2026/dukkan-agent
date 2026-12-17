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
RETRY = types.HttpOptions(retry_options=types.HttpRetryOptions(
    attempts=8, initial_delay=3.0, max_delay=60.0, http_status_codes=[429, 500, 503, 504]))

PLANNER_INSTRUCTION = """You plan how Dukkan's support team handles a customer complaint.
Dukkan is an Egyptian online store. Do not answer the customer and do not call any tools.

Write a numbered plan of at most 5 steps. Use only these tools:
- get_order_status: look up an order by its ID (DK-12345).
- search_policies: search the returns, shipping and warranty policies.
- create_ticket: open a ticket for the support team (the customer must confirm first).
No other tools exist. Agents cannot issue refunds or cancel orders: when a customer asks for one,
plan a ticket for staff instead.
The last step of every plan is: reply to the customer in their language style
(English, Arabic, Egyptian dialect or Franco-Arabic).

Example plan for "my order DK-10517 is late and the box is damaged":
1. get_order_status for DK-10517.
2. search_policies for the damaged-item policy.
3. Propose create_ticket (priority high) with a one-line summary; wait for the customer's yes.
4. Reply to the customer in their language style."""

EXECUTOR_INSTRUCTION = """You are Dukkan's support agent.

Follow this plan step by step, in order:
{plan}

Rules:
- Use only the tools the plan names. If a tool returns an error, stop and tell the customer.
- Cite policy facts as [doc section], e.g. [returns.en.md §2.3].
- Before calling create_ticket, say in one line what the ticket will contain.
- You cannot issue refunds or cancel orders.
- After the last step, stop and reply in the customer's language style."""



def build_planner(model=None) -> Agent:
    return Agent(
        name="planner",
        model=model or get_model(),
        description="Writes a numbered plan for a complaint using only the real tools.",
        instruction=PLANNER_INSTRUCTION,
        output_key=PLAN_KEY,  # saves the plan to session state
        generate_content_config=types.GenerateContentConfig(temperature=0, http_options=RETRY),
    )


def build_executor(model=None) -> Agent:
    return Agent(
        name="executor",
        model=model or get_model(),
        description="Carries out the complaint plan with the order, policy and ticket tools.",
        instruction=EXECUTOR_INSTRUCTION,
        generate_content_config=types.GenerateContentConfig(http_options=RETRY),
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
        # TODO (Lab 2b, step 3): connect them: [("START", planner, executor)]
        edges=[("START", planner, executor)],
    )


root_agent = build_complaint_flow()
