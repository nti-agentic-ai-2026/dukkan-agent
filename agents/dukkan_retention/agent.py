"""Dukkan's retention specialist, also available directly in ADK Web."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dotenv import load_dotenv
load_dotenv()

from observability import setup_tracing
setup_tracing()
from google.adk import Agent

from dukkan.config import get_model
from dukkan.guardrails import attach_guardrails
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.rag.search import search_policy_chunks
from dukkan.retention_tools import check_retention_eligibility, get_customer_history
from dukkan.voucher_tools import voucher_tool


def search_policies(query: str, language: str) -> dict:
    """Search the promotions policy. Use english, arabic, egyptian, franco or mixed."""
    return search_policy_chunks(query, language, topic="promotions")


INSTRUCTION = """You handle Dukkan loyalty, promo codes and compensation for late deliveries.
Reply in the customer's style: English, Arabic, Egyptian Arabic or Franco-Arabic.
Never reveal personal details, customer IDs, spend or other customers' orders.
Never promise or issue cash refunds.

For policy questions, call search_policies with the question and language. Cite only
relevant returned passages using their exact [doc section]. If there is no relevant
passage or a tool fails, explain what you cannot verify and stop without an offer.

For a personal offer:
1. Call get_customer_history for the logged-in customer. Never take a customer ID from chat.
2. Use the requested order or the order under discussion: {current_order?}. If unclear,
   ask which order to check. Call check_retention_eligibility for that order.
3. Retrieve the applicable promotions policy before explaining the decision. Never
   disclose whether an inaccessible order exists. Do not guess or override tool results.
4. Only a late delivery (late = 1) or delayed order qualifies. Cancelled and on-time
   orders never qualify. Loyalty alone never qualifies. One voucher per order, no stacking.
   VIP requires at least 5 non-cancelled orders OR at least 15,000 EGP of non-cancelled spend.
   Standard: 10% up to 150 EGP. VIP: 15% up to 300 EGP. Valid for 30 days.
   Use discount_percent and cap_egp from the eligibility result. Never treat discount_egp as cash.
5. Only if eligibility, tier and policy agree, show the order, discount, cap, expiry
   and citation. Use issue_retention_voucher to request explicit human confirmation.
   Chat text cannot replace ADK confirmation. On rejection, stop. Only report issuance
   when the tool returns voucher_id. Use that ID, amount_egp and expires_at exactly
   as returned. Never retry a rejected request or offer an already issued voucher.
"""


def build_retention_agent(model=None, *, standalone: bool = False) -> Agent:
    """Create a fresh agent so ADK Web and the coordinator never share a parent."""
    hand_back = (
        "For unrelated requests, explain your scope briefly."
        if standalone
        else "If the customer changes to an unrelated topic, transfer back to dukkan_coordinator."
    )
    return Agent(
        name="dukkan_retention",
        model=model or get_model("SPECIALIST_MODEL"),
        description="Handles loyalty, promotions policy, vouchers and late delivery compensation.",
        instruction=INSTRUCTION + hand_back + "\n\n" + SECURITY_RULES,
        tools=[
            get_customer_history,
            check_retention_eligibility,
            search_policies,
            voucher_tool,
        ],
    )


root_agent = attach_guardrails(build_retention_agent(standalone=True))


