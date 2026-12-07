
from typing import Literal

from google.adk import Agent
from google.genai import types
from pydantic import BaseModel, Field

from dukkan.config import get_model

Intent = Literal["order_status", "return_request", "delivery_delay", "complaint", "other"]
Lang = Literal["english", "arabic", "egyptian", "franco", "mixed"]


class MessageIntent(BaseModel):
    intent: Intent = Field(description="What the customer wants.")
    language: Lang = Field(description="The language style the customer wrote in.")
    order_id: str | None = Field(description="Order ID in the form DK-12345, or null if none is given.")
    urgency: Literal["low", "normal", "high"] = Field(description="How urgent the request is.")


INSTRUCTION = """
You classify customer messages for Dukkan, an Egyptian online store.

Your job is to extract the customer's intent, language, order ID, and urgency.

Intent labels:
- order_status: The customer asks about the current status or location of an order.
- return_request: The customer wants to return or exchange a purchased item.
- delivery_delay: The customer reports that an order is late or has not arrived as expected.
- complaint: The customer complains about a product, service, payment, or negative experience.
- other: Any request that does not fit the previous categories.

Language labels:
- english: The message is written entirely in English.
- arabic: The message is written in formal Arabic.
- egyptian: The message is written in Egyptian Arabic dialect.
- franco: Arabic written using Latin letters and numbers.
- mixed: The message combines two or more languages or writing styles.

Extraction rules:
- Extract order_id only when an ID matching DK-12345 format is explicitly mentioned.
- If no order ID is provided, return null.
- Urgency must be low, normal, or high.
- Use high for urgent situations requiring immediate attention, such as lost orders or damaged products.
- Use normal for regular customer issues that need follow-up.
- Use low for general questions or non-urgent requests.
- Always classify the customer's actual intention, not just individual keywords.
- Return only valid JSON matching the MessageIntent schema.

Few-shot examples:

Example 1:
Message: "Ana 3ayez a3raf el order DK-45678 wasal le7ad fein?"
Output:
{
  "intent": "order_status",
  "language": "franco",
  "order_id": "DK-45678",
  "urgency": "normal"
}

Example 2:
Message: "أنا عايزة أرجع المنتج عشان المقاس مش مناسب، الأوردر DK-98765."
Output:
{
  "intent": "return_request",
  "language": "egyptian",
  "order_id": "DK-98765",
  "urgency": "normal"
}

Example 3:
Message: "The product arrived broken and I need help immediately."
Output:
{
  "intent": "complaint",
  "language": "english",
  "order_id": null,
  "urgency": "high"
}
Additional extraction rules:
- Normalize order IDs to the format DK-12345, even if written in lowercase or without a hyphen, such as dk10517 or DK 10517.
- A delivery request is high urgency when the expected delivery date has already passed or the customer reports a significant delay.
- Franco means Arabic written using Latin letters and numbers, even when some English loanwords are used.
- Mixed means the message contains actual English expressions combined with Arabic or Franco Arabic.
- Do not classify a message as Franco if it contains meaningful English phrases or words combined with Arabic text.
"""

# INSTRUCTION = """You classify customer messages for Dukkan, an Egyptian online store.
# Read one message and return ONLY a JSON object that matches the schema. No other text.

# Labels:
# - intent:
#   - order_status: asks where an order is or what its status is, with no complaint about lateness
#   - delivery_delay: says an order is late or has not arrived on time
#   - return_request: wants to return, exchange or refund an item, including damaged items
#   - complaint: unhappy about staff, couriers, billing or service, not just lateness
#   - other: anything else (shipping fees, warranty, payment options, thanks)
# - language:
#   - english: English only
#   - arabic: Modern Standard Arabic in Arabic script
#   - egyptian: Egyptian dialect in Arabic script (words like عايز، فين، بتاعي، اتأخر)
#   - franco: Arabic written in Latin letters and numbers (3ayez, 7aga, et2a5ar)
#   - mixed: clearly mixes English with Arabic script or Franco-Arabic in one message
# - order_id: write it as DK- followed by the digits exactly as given, e.g. "dk10482" or "DK 10482" becomes "DK-10482". If a character is not a digit (for example the letter O), keep it as written. Use null when there is no order ID.
# - urgency:
#   - high: the customer is upset, something is late or broken, money was taken wrongly, or they ask for action today
#   - normal: a routine request about a specific order or item
#   - low: a general question or a thank-you

# Examples:
# Message: 3ayez arga3 el shoes, el size msh mazboot
# {"intent": "return_request", "language": "franco", "order_id": null, "urgency": "normal"}

# Message: طلبت مقاس غلط في DK-10490 وعايز أبدله
# {"intent": "return_request", "language": "egyptian", "order_id": "DK-10490", "urgency": "normal"}

# Message: Do you deliver to Aswan?
# {"intent": "other", "language": "english", "order_id": null, "urgency": "low"}
# """

root_agent = Agent(
    name="dukkan_extractor",
    model=get_model(),
    description="Extracts intent, language, order ID and urgency from a customer message.",
    instruction=INSTRUCTION,
    output_schema=MessageIntent,
    # TODO: try different temperatures. Extraction works best near 0.
    generate_content_config=types.GenerateContentConfig(temperature=0.7),
)
