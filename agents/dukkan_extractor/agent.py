"""Lab 1b: turn messy customer messages into clean, validated JSON.

The agent reads one message in any of four language styles and fills the
MessageIntent schema. run_extraction.py scores it on 12 labelled test messages.
"""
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


INSTRUCTION = """You classify customer messages for Dukkan, an Egyptian online store.
Read one message and return ONLY a JSON object that matches the schema. No other text.

Labels:
- intent:
  - order_status: asks where an order is or what its status is, with no complaint about lateness
  - delivery_delay: says an order is late or has not arrived on time
  - return_request: wants to return, exchange or refund an item, including damaged items
  - complaint: unhappy about staff, couriers, billing or service, not just lateness
  - other: anything else (shipping fees, warranty, payment options, thanks)
- language:
  - english: English only
  - arabic: Modern Standard Arabic in Arabic script
  - egyptian: Egyptian dialect in Arabic script (words like عايز، فين، بتاعي، اتأخر)
  - franco: Arabic written in Latin letters and numbers (3ayez, 7aga, et2a5ar)
  - mixed: clearly mixes English with Arabic script or Franco-Arabic in one message
- order_id: write it as DK- followed by the digits exactly as given, e.g. "dk10482" or "DK 10482" becomes "DK-10482". If a character is not a digit (for example the letter O), keep it as written. Use null when there is no order ID.
- urgency:
  - high: the customer is upset, something is late or broken, money was taken wrongly, or they ask for action today
  - normal: a routine request about a specific order or item
  - low: a general question or a thank-you

Examples:
Message: 3ayez arga3 el shoes, el size msh mazboot
{"intent": "return_request", "language": "franco", "order_id": null, "urgency": "normal"}

Message: طلبت مقاس غلط في DK-10490 وعايز أبدله
{"intent": "return_request", "language": "egyptian", "order_id": "DK-10490", "urgency": "normal"}

Message: Do you deliver to Aswan?
{"intent": "other", "language": "english", "order_id": null, "urgency": "low"}
"""


root_agent = Agent(
    name="dukkan_extractor",
    model=get_model(),
    description="Extracts intent, language, order ID and urgency from a customer message.",
    instruction=INSTRUCTION,
    output_schema=MessageIntent,
    generate_content_config=types.GenerateContentConfig(temperature=0.0),
)
)