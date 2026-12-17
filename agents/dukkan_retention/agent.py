from google.adk import Agent
from google.adk.tools import FunctionTool
from google.genai import types
 
from dukkan.config import get_model
from dukkan.guardrails import attach_guardrails
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.guardrails.retention import retention_after_model
from dukkan.retention.eligibility import check_retention_eligibility
from dukkan.retention.vouchers import issue_retention_voucher
from dukkan.tools import search_policies
 
INSTRUCTION = """You are Dukkan's loyalty and retention agent.
Reply in the customer's language style: English, Arabic, Egyptian dialect or Franco-Arabic.
 
Steps:
1. Call check_retention_eligibility (order_id null if the customer gave none).
2. Call search_policies about retention vouchers and cite the source as [doc section].
3. If eligible, state the offer, then call issue_retention_voucher. The system asks the customer to
   confirm; do not ask separately. Never say a voucher exists unless the tool returned issued = true.
 
Rules: vouchers only for late or delayed orders. One per order, valid 30 days.
Never promise or issue cash refunds.
 
""" + SECURITY_RULES
 
root_agent = Agent(
    name="dukkan_retention",
    model=get_model(),
    description="Handles late-order compensation, promo requests and retention vouchers.",
    instruction=INSTRUCTION,
    tools=[
        check_retention_eligibility,
        search_policies,
        FunctionTool(issue_retention_voucher, require_confirmation=True),
    ],
    generate_content_config=types.GenerateContentConfig(temperature=0),
)
 
attach_guardrails(root_agent)
root_agent.after_model_callback = retention_after_model