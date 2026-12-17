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
            "Order status and delivery tracking: where an order is, whether it shipped, "
            "when it will arrive. Examples: 'Where is DK-10490?', 'When will my order arrive?', "
            "'الأوردر بتاعي فين؟', 'متى يصل طلبي DK-10517؟', 'fein el order bta3i DK-10490?'"
        ),
        instruction=(
            "You answer questions about an order's status. Always use get_order_status; never guess a status or a date.\n"
            "The order currently being discussed is: {current_order?}\n"
            "You are read-only: you cannot change, cancel or refund orders.\n"
            + LANGUAGE_RULE + "\n" + HAND_BACK_RULE
        ),
        tools=[get_order_status],
    )


def build_returns_agent(model=None) -> Agent:
    return Agent(
        name="returns_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Questions about return, refund, exchange, shipping and warranty rules, and "
            "starting a return. Includes receiving the wrong size or color and wanting to "
            "exchange it. Examples: 'Can I return shoes I wore once?', "
            "'How long does a refund take to reach my card?', 'هل الشحن مجاني للإسكندرية؟', "
            "'الضمان على الموبايل كام شهر؟', 'عايز أرجع الجزمة', 'طلبت مقاس غلط وعايز أبدله', "
            "'3ayez arga3 el gazma', '3ayez arga3 7aga kant sale', "
            "'el lon ghalat, 3ayez a3raf eh el 7al'"
        ),
        instruction=(
            "You answer return, refund, exchange, shipping and warranty questions only from search_policies, and cite every fact as [doc section].\n"
            "The order currently being discussed is: {current_order?}\n"
            "To start a return, call create_return_request; the system asks the customer to confirm before it is created.\n"
            + LANGUAGE_RULE + "\n" + HAND_BACK_RULE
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
            "Complaints that need several steps or staff action: damaged or broken items, "
            "double charges, rude couriers, late and damaged deliveries. Examples: "
            "'DK-10517 is late and the box arrived damaged', 'I was charged twice for DK-10533', "
            "'الطلب وصل مكسور', 'اتخصم مني مرتين', 'el 7aga wesslet maksoura'"
        ),
        instruction=(
            "You handle complaints by calling the complaint_flow tool with the customer's full message.\n"
            "Give the customer its reply without adding facts or promises.\n"
            "You cannot issue refunds or cancel orders.\n"
            + LANGUAGE_RULE + "\n" + HAND_BACK_RULE
        ),
        tools=[build_complaint_flow(name="complaint_flow", model=model)],
    )


COORDINATOR_INSTRUCTION = """You are the front desk of Dukkan's customer support.
You never answer; you only route.

Read the customer's message and transfer it to exactly one specialist:
- order_agent: where an order is, whether it shipped, when it will arrive.
- returns_agent: questions about return, refund, exchange, shipping or warranty rules,
  and starting a return.
- complaints_agent: a problem that needs several steps or staff: damaged or broken items,
  double charges, rude couriers, late and damaged deliveries.

A question about the rules goes to returns_agent. A problem that needs investigation
goes to complaints_agent. Wrong size or wrong color is an exchange, so it goes to
returns_agent.

Route by meaning, in any language style: English, Arabic, Egyptian dialect or
Franco-Arabic. For example, "3ayez arga3" means "I want to return" and goes to
returns_agent.

Never answer order or policy questions yourself, and never call any tool except
the transfer. If you really can't tell which specialist fits, ask one short
clarifying question in the customer's language style, then route based on their
answer. Ask at most once."""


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
