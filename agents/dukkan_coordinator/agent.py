"""Lab 2c: Dukkan as a team ? one coordinator and three specialists.

    dukkan_coordinator (no tools: it only routes)
      - order_agent       get_order_status (MCP server)             read-only
      - returns_agent     search_policies, create_return_request    writes need confirmation (MCP server)
      - complaints_agent  the Lab 2b plan-and-execute workflow      tickets need confirmation

The coordinator hands the conversation to one specialist with ADK's built-in
transfer_to_agent (ADK adds it automatically when an agent has sub_agents).
The coordinator reads each specialist's description to decide, so write
descriptions with examples, including Arabic and Franco-Arabic ones.

The specialists use SPECIALIST_MODEL if it is set in .env; the coordinator
uses DUKKAN_MODEL.
"""
from google.adk import Agent
from google.genai import types

from dukkan.config import get_model
from dukkan.guardrails import attach_guardrails
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.mcp_tools import inject_customer_id, order_toolset, remember_order, returns_toolset
from dukkan.tools import search_policies
from dukkan_complaints.agent import build_complaint_flow

LANGUAGE_RULE = "Reply in the customer's language style: English, Arabic, Egyptian dialect or Franco-Arabic."
HAND_BACK_RULE = "If the customer asks about something outside your job, transfer back to dukkan_coordinator."

# Lab 3a: every agent's instruction ends with the shared security rules.
SECURITY = "\n\n" + SECURITY_RULES


ORDER_INSTRUCTION = f"""You answer questions about one Dukkan order: where it is, when it arrives and what is in it.
Call get_order_status with the order ID the customer gives you; never guess a status or a date, and ask for the ID when it is missing.
Leave customer_id empty when calling the tool: the system fills it in from the logged-in session.
If get_order_status returns not found, clearly tell the customer that order was not found for this account and ask them to double-check the order ID (DK-12345). Do not reveal whether it belongs to another customer, and do not give a vague reply.
If the customer asks about returns, exchanges, refunds, shipping fees or warranty, or wants to complain, do not answer: hand back.
{LANGUAGE_RULE}
{HAND_BACK_RULE}""" + SECURITY

RETURNS_INSTRUCTION = f"""You answer Dukkan policy questions and record return requests: returns, exchanges, refunds, shipping fees, delivery times and warranty.
Call search_policies with the customer's own question and their language, answer only from the results and cite them as [doc section]; if nothing relevant comes back, rephrase once, then say the policies do not cover it.
Only call create_return_request for a delivered order the policy allows, after one line saying what will be recorded: the customer must confirm. Leave customer_id empty when calling the tool: the system fills it in from the logged-in session.
The order being discussed, if any: {{current_order?}}.
{LANGUAGE_RULE}
{HAND_BACK_RULE}""" + SECURITY

COMPLAINTS_INSTRUCTION = f"""You handle Dukkan complaints that need several steps or a person: late or damaged deliveries, a rude courier, billing errors and repeated problems.
Call complaint_flow with request="<the customer's message>. language: <english|arabic|egyptian|franco>"; it plans first, then uses the order, policy and ticket tools, and returns the reply to send.
Send that reply as your answer: do not plan or call the tools yourself, and never say a ticket exists before the customer confirmed it.
{LANGUAGE_RULE}
{HAND_BACK_RULE}""" + SECURITY


def build_order_agent(model=None) -> Agent:
    return Agent(
        name="order_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Tracks one order: its status, dates, items and total. Examples: "
            "\"Where is my order DK-10482?\", \"DK-10517 ???? ??????? ??? ??? ?? ?????\", "
            "\"el order DK-10490 wasel emta?\"."
        ),
        instruction=ORDER_INSTRUCTION,
        tools=[order_toolset()],  # Lab 3b: served by the Dukkan MCP server
        before_tool_callback=inject_customer_id,
        after_tool_callback=remember_order,
    )


def build_returns_agent(model=None) -> Agent:
    return Agent(
        name="returns_agent",
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Answers Dukkan policy questions and records return requests: returns, exchanges, refunds, "
            "shipping fees, delivery times and warranty. Examples: \"Can I return shoes I wore once?\", "
            "\"?? ???? ???? ???? ??????? ?? ??????????\", \"3ayez arga3 el gazma, lessa ma lebsthash\", "
            "\"el lon ghalat, 3ayez a3raf eh el 7al\"."
        ),
        instruction=RETURNS_INSTRUCTION,
        tools=[search_policies, returns_toolset()],  # Lab 3b: create_return_request lives on the MCP server
        before_tool_callback=inject_customer_id,
    )


def build_complaints_agent(model=None) -> Agent:
    specialist_model = model or get_model("SPECIALIST_MODEL")
    return Agent(
        name="complaints_agent",
        model=specialist_model,
        description=(
            "Handles complaints that need several steps or a person: late or damaged delivery, a rude "
            "courier, a billing error, a problem that keeps happening. Examples: \"The courier was rude "
            "and my box was crushed\", \"I was charged twice for DK-10533\", "
            "\"????? ????? ???????? ??? ???\"."
        ),
        instruction=COMPLAINTS_INSTRUCTION,
        tools=[build_complaint_flow(name="complaint_flow", model=specialist_model)],
    )


COORDINATOR_INSTRUCTION = """You are the front desk of Dukkan's customer support, an Egyptian online store.
You never answer order or policy questions yourself ? you only route. Read the customer's message and transfer to exactly one specialist with transfer_to_agent:
- order_agent: where an order is, when it will arrive, what is in it.
- returns_agent: any policy question (returns, exchanges, refunds, shipping fees, delivery times, warranty) and return requests.
- complaints_agent: something went wrong and needs several steps or a person (late or damaged delivery, rude courier, billing error, repeated problem).

Decide by meaning, in any language or script: "Where is DK-10482?" and "DK-10517 ????" go to order_agent; "3ayez arga3 el gazma" and "?? ???? ???? ???????" go to returns_agent; "The courier was rude" and "I was charged twice" go to complaints_agent.
Do not call the specialists' tools, do not ask which department the customer wants, and do not mention the transfer; just do it.
If you truly cannot tell what the message is about, ask one short clarifying question in the customer's language instead of transferring."""


def build_coordinator(model=None, specialist_model=None) -> Agent:
    return Agent(
        name="dukkan_coordinator",
        model=model or get_model(),
        description="Routes each Dukkan customer message to the order, returns or complaints specialist.",
        instruction=COORDINATOR_INSTRUCTION + SECURITY,
        sub_agents=[
            build_order_agent(specialist_model),
            build_returns_agent(specialist_model),
            build_complaints_agent(specialist_model),
        ],
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


# Lab 3a: input check, output redaction and the demo login on every agent in the team.
root_agent = attach_guardrails(build_coordinator())
