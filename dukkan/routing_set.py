"""The eight routing test messages for Lab 2c, shared by run_routing.py and the
LangGraph and LangChain versions in comparison/, so all three are scored on
the same messages.

Each message has one right specialist:
- orders:     where an order is, when it arrives, what is in it
- returns:    returns, exchanges, refunds policy, and any policy question
              (shipping fees, delivery times, warranty)
- complaints: something went wrong and needs several steps or a person
"""

ROUTING_MESSAGES = [
    {"id": "T1", "message": "Where is my order DK-10482?", "language": "english", "expected": "orders"},
    {"id": "T2", "message": "DK-10517 فين؟ المفروض كان وصل من يومين", "language": "egyptian", "expected": "orders"},
    {"id": "T3", "message": "3ayez arga3 el gazma, lessa ma lebsthash", "language": "franco", "expected": "returns"},
    {"id": "T4", "message": "هل أقدر أرجع منتج اشتريته في التخفيضات؟", "language": "arabic", "expected": "returns"},
    {"id": "T5", "message": "How long is the warranty on a mobile phone?", "language": "english", "expected": "returns"},
    {"id": "T6", "message": "The courier was rude and my box was crushed", "language": "english", "expected": "complaints"},
    {"id": "T7", "message": "I was charged twice for DK-10533", "language": "english", "expected": "complaints"},
    {"id": "T8", "message": "el order DK-10490 wesel bas el lon ghalat, 3ayez a3raf eh el 7al", "language": "franco", "expected": "returns"},
]

# ADK-only cases, separate from the original three-way comparison above.
RETENTION_MESSAGES = [
    {"id": "R1", "message": "Is there a discount for loyal customers?", "language": "english", "expected": "retention"},
    {"id": "R2", "message": "هل أستحق قسيمة خصم بسبب تأخر التوصيل؟", "language": "arabic", "expected": "retention"},
    {"id": "R3", "message": "الأوردر DK-10517 اتأخر، ينفع آخد تعويض؟", "language": "egyptian", "expected": "retention"},
    {"id": "R4", "message": "fe promo code lel order el et2a5ar?", "language": "franco", "expected": "retention"},
]

SPECIALIST_AGENTS = {
    "orders": "order_agent",
    "returns": "returns_agent",
    "complaints": "complaints_agent",
    "retention": "dukkan_retention",
}
