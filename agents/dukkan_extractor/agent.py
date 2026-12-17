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
Return only a JSON object that matches the schema.

intent: "order_status" = asking where an order is or its current status; "return_request" = wants to return, exchange, or get a refund; "delivery_delay" = main issue is late/missing delivery; "complaint" = general dissatisfaction not mainly about delay/return/status; "other" = anything else.
language: "english" = entirely English; "arabic" = entirely Arabic script (MSA); "egyptian" = entirely Arabic script in Egyptian dialect; "franco" = entirely Arabizi (Arabic words written with Latin letters/numbers, e.g. "3ayez", "wesel", "msh", "el") with no English words; "mixed" = contains both English and Arabizi, or both English and Arabic script. If English words appear alongside Arabizi, label "mixed", not "franco".
order_id: Extract the order ID in the form DK-12345 if present; otherwise return null.
urgency: "high" = angry/escalating tone, threat to cancel/escalate, or time-sensitive demand; "low" = casual/no-rush request; "normal" = default when no strong urgency signals.

Examples:
Message: "3ayez a3raf DK-20410 wesel fen?"
JSON: {"intent":"order_status","language":"franco","order_id":"DK-20410","urgency":"normal"}

Message: "الأوردر DK-77821 متأخر أوي ومش عارف أوصله"
JSON: {"intent":"delivery_delay","language":"egyptian","order_id":"DK-77821","urgency":"high"}

Message: "I want to return the shoes I bought last week, they don't fit."
JSON: {"intent":"return_request","language":"english","order_id":null,"urgency":"normal"}
"""

root_agent = Agent(
    name="dukkan_extractor",
    model=get_model(),
    description="Extracts intent, language, order ID and urgency from a customer message.",
    instruction=INSTRUCTION,
    output_schema=MessageIntent,
    generate_content_config=types.GenerateContentConfig(temperature=0),
)
