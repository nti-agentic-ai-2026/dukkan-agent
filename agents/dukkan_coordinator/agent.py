"""Dukkan as a team — one coordinator and four specialists.

    dukkan_coordinator (no tools: it only routes)
      ├── order_agent       get_order_status (MCP server)             read-only
      ├── returns_agent     search_policies, create_return_request    writes need confirmation (MCP server)
      ├── complaints_agent  the Lab 2b plan-and-execute workflow      tickets need confirmation
      └── dukkan_retention  loyalty and promotions                    vouchers need confirmation

The coordinator hands the conversation to one specialist with ADK's built-in
transfer_to_agent. A specialist hands it back if the customer changes topic.

The specialists use SPECIALIST_MODEL if it is set in .env (for example a Groq
model, to spread the load when Gemini's free tier hits its rate limit); the
coordinator uses DUKKAN_MODEL.
"""
from google.adk import Agent
from google.genai import types

from dukkan.config import get_model
from dukkan.guardrails import attach_guardrails
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.mcp_tools import inject_customer_id, order_toolset, remember_order, returns_toolset
from dukkan.tools import search_policies
from dukkan_complaints.agent import build_complaint_flow
from dukkan_retention.agent import build_retention_agent

LANGUAGE_RULE = "Reply in the customer's language style: English, Arabic, Egyptian dialect or Franco-Arabic."
HAND_BACK_RULE = "If the customer asks about something outside your job, transfer back to dukkan_coordinator."

# Lab 3a: every agent's instruction ends with the shared security rules.
SECURITY = "\n\n" + SECURITY_RULES


def build_order_agent(model=None) -> Agent:
    return Agent(
        name="order_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Answers questions about a specific order: where it is, when it will arrive, what is in it. "
            "Examples: 'Where is DK-10482?', 'DK-10517 فين؟', 'el order bta3i hywsal emta?'"
        ),
        instruction=f"""You answer questions about Dukkan orders. You are read-only: you can look orders up, nothing else.
Always call get_order_status before saying anything about an order; never guess a status or a date.
Leave customer_id empty: it is filled in for you from the logged-in session.
If the order isn't found, ask the customer to check the number. {LANGUAGE_RULE} {HAND_BACK_RULE}""" + SECURITY,
        tools=[order_toolset()],  # Lab 3b: served by the Dukkan MCP server
        before_tool_callback=inject_customer_id,
        after_tool_callback=remember_order,
    )


def build_returns_agent(model=None) -> Agent:
    return Agent(
        name="returns_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Handles returns, exchanges and refund rules, and answers questions on "
            "shipping fees, delivery times and warranty. Examples: 'Can I return shoes I wore once?', "
            "'3ayez arga3 el gazma', 'el lon ghalat 3ayez abadel', 'هل الشحن مجاني للإسكندرية؟', "
            "'How long is the warranty on a mobile?'"
        ),
        instruction=f"""You handle Dukkan returns, exchanges, refunds, shipping and warranty.
For loyalty, promotions or compensation for a late order, transfer back to dukkan_coordinator.
Call search_policies for every policy question, answer only from its results, and cite them as [doc section],
e.g. [returns.en.md §2.1]. If the results are empty, say the policies don't cover it.
Only after the policy allows a return, offer create_return_request (the customer confirms it); never promise a refund.
Leave customer_id empty in create_return_request: it is filled in from the logged-in session. The request goes to
staff as pending_approval; tell the customer that, and never say the return is approved.
The order being discussed, if any: {{current_order?}}. {LANGUAGE_RULE} {HAND_BACK_RULE}""" + SECURITY,
        tools=[search_policies, returns_toolset()],  # Lab 3b: create_return_request lives on the MCP server
        before_tool_callback=inject_customer_id,
    )


def build_complaints_agent(model=None) -> Agent:
    return Agent(
        name="complaints_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Handles complaints that need several steps or a person: damaged or crushed boxes, rude couriers, "
            "billing problems such as being charged twice, late orders combined with other problems. "
            "Examples: 'The courier was rude and my box was crushed', 'I was charged twice for DK-10533'."
        ),
        instruction=f"""You handle Dukkan complaints by running the complaint_flow tool, which plans and then acts.
Call complaint_flow once, with request = the customer's message word for word, then the order ID and the
customer's language (english, arabic, egyptian, franco or mixed) if you know them.
Then pass its result to the customer without adding promises. Tickets wait for the customer's confirmation.
{LANGUAGE_RULE} {HAND_BACK_RULE}""" + SECURITY,
        tools=[build_complaint_flow(name="complaint_flow", model=model or get_model("SPECIALIST_MODEL"))],
    )


COORDINATOR_INSTRUCTION = """You are the front desk of Dukkan's customer support. You never answer questions yourself
and you never look anything up: you only route.

Read the customer's message and transfer to exactly one specialist:
- order_agent: where an order is, when it will arrive, what is in it.
- returns_agent: returns, exchanges, refund rules, shipping fees, delivery times and warranty.
- dukkan_retention: loyalty, discount requests, promo codes, promotions policy and vouchers,
  including compensation for a late delivery, even without an order ID. Examples:
  "Any promo for loyal customers?", "ما سياسة العروض؟", "الأوردر اتأخر، ممكن تعويض؟", "3ayez voucher".
- complaints_agent: something went wrong and needs a person or several steps: damaged items,
  rude couriers, billing problems, being charged twice.

Rules:
- Messages may be in English, Arabic, Egyptian dialect or Franco-Arabic (Arabic in Latin letters with
  digits: 3 = ع, 7 = ح, 2 = ء). Route by meaning, not by language. "arga3" means return, "abadel" exchange.
- A wrong size or colour is a return or exchange (returns_agent), not a complaint.
- A late order status or ETA question goes to order_agent. A request for compensation for the
  delay goes to dukkan_retention. Damage, rudeness or billing disputes go to complaints_agent.
- Route by the requested action. Returning a discounted item is still a return.
- If you really can't tell which specialist fits, ask the customer one short clarifying question in their
  language, then route. Never ask more than one.
- Greetings and thanks: reply in one short sentence and ask how you can help."""


def build_coordinator(model=None, specialist_model=None) -> Agent:
    return Agent(
        name="dukkan_coordinator",
        model=model or get_model(),
        description="Routes messages to the order, returns, complaints or retention specialist.",
        instruction=COORDINATOR_INSTRUCTION + SECURITY,
        sub_agents=[
            build_order_agent(specialist_model),
            build_returns_agent(specialist_model),
            build_complaints_agent(specialist_model),
            build_retention_agent(specialist_model),
        ],
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


# Lab 3a: input check, output redaction and the demo login on every agent in the team.
root_agent = attach_guardrails(build_coordinator())
