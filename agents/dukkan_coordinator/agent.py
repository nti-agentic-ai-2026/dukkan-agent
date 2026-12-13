"""Lab 2c: Dukkan as a team — one coordinator and three specialists.

    dukkan_coordinator (no tools: it only routes)
      ├── order_agent       get_order_status                          read-only
      ├── returns_agent     search_policies, create_return_request    writes need confirmation
      └── complaints_agent  the Lab 2b plan-and-execute workflow      tickets need confirmation

The coordinator hands the conversation to one specialist with ADK's built-in
transfer_to_agent (ADK adds it automatically when an agent has sub_agents).
The coordinator reads each specialist's description to decide, so write
descriptions with examples, including Arabic and Franco-Arabic ones.

The specialists use SPECIALIST_MODEL if it is set in .env; the coordinator
uses DUKKAN_MODEL.
"""
from google.adk import Agent
from google.adk.tools import FunctionTool  # noqa: F401  (for create_return_request)
from google.genai import types

from dukkan.config import get_model
from dukkan.tools import create_return_request, get_order_status, search_policies  # noqa: F401
from dukkan_complaints.agent import build_complaint_flow  # noqa: F401

LANGUAGE_RULE = "Reply in the customer's language style: English, Arabic, Egyptian dialect or Franco-Arabic."
HAND_BACK_RULE = "If the customer asks about something outside your job, transfer back to dukkan_coordinator."


def build_order_agent(model=None) -> Agent:
    return Agent(
        name="order_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Order status and delivery questions: where is my order, when will it arrive, "
            "what is in it. Examples: 'where is DK-10482?', 'فين طلبي DK-10482؟', "
            "'el talab wasal emta?'"
        ),
        instruction=(
            "You answer questions about one specific order. Use get_order_status and never guess a status or a date.\n"
            "The order being discussed is: {current_order?}. If the customer gives no order ID, use it; if there is none, ask for the ID.\n"
            "If the order is not found, say so politely and ask the customer to check the number.\n"
            f"{LANGUAGE_RULE}\n{HAND_BACK_RULE}"
        ),
        tools=[get_order_status],
    )




def build_returns_agent(model=None) -> Agent:
    return Agent(
        name="returns_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Returns, exchanges, refunds policy, shipping fees and warranty questions, and recording a "
            "return request. Examples: 'can I return these shoes?', 'عايز أرجّع المنتج', "
            "'3ayez arga3 el gazma', 'الضمان كام شهر؟', 'is shipping free?'"
        ),
        instruction=(
            "For every question about returns, shipping or warranty, call search_policies and answer only from its results, "
            "ending with the source as [doc section].\n"
            "Order being discussed: {current_order?}. Only after the policy allows it and the customer wants to return, "
            "call create_return_request; the customer must confirm first.\n"
            "If the results are empty, say the policies don't cover it and offer to hand over to a person.\n"
            f"{LANGUAGE_RULE}\n{HAND_BACK_RULE}"
        ),
        tools=[
            search_policies,
            FunctionTool(create_return_request, require_confirmation=True),
        ],
    )

def build_complaints_agent(model=None) -> Agent:
    return Agent(
        name="complaints_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Complaints and problems that need several steps or a person on the team: late AND damaged, "
            "double charge, refund demands, bad service. Examples: 'I was charged twice', "
            "'الطلب وصل مكسور وعايز فلوسي', 'el talab etakhar w wasal kharban'"
        ),
        instruction=(
            "For a complaint, call complaint_flow with the customer's full message and relay its result.\n"
            "Never promise a refund: no tool can issue one. Tickets need the customer's confirmation.\n"
            "If the customer only asks a simple order or policy question, hand back to the coordinator.\n"
            f"{LANGUAGE_RULE}\n{HAND_BACK_RULE}"
        ),
        tools=[build_complaint_flow(name="complaint_flow", model=model)],
    )



COORDINATOR_INSTRUCTION = """You are the front desk of Dukkan's customer support. You never answer; you only route.

Read the customer's message and transfer to exactly one specialist, by meaning, whether it is written in
English, Arabic, Egyptian dialect or Franco-Arabic:
- order_agent: where an order is, delivery dates, what an order contains.
- returns_agent: returning or exchanging something, return/shipping/warranty policy, refund timing.
- complaints_agent: complaints with a problem to fix: late or damaged orders, double charges, refund demands, staff or service complaints.
- A wrong item, wrong size or wrong color that the customer wants to exchange or return goes to
  returns_agent, even if they say "problem". Only go to complaints_agent when the customer is upset
  about service, a late AND damaged order, a double charge, or demands compensation.

Never answer order or policy questions yourself, and never ask the customer to repeat something already clear.
If you really cannot tell what the customer wants, ask one short clarifying question in their language, then route."""


def build_coordinator(model=None, specialist_model=None) -> Agent:
    return Agent(
        name="dukkan_coordinator",
        model=model or get_model(),
        description="Routes each Dukkan customer message to the order, returns or complaints specialist.",
        instruction=COORDINATOR_INSTRUCTION,
        sub_agents=[
            build_order_agent(specialist_model),
            build_returns_agent(specialist_model),
            build_complaints_agent(specialist_model),
        ],
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


root_agent = build_coordinator()
