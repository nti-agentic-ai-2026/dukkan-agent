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

# Retention routing test messages (Bonus 3, kept separate from the 8-message Lab 2c set).
RETENTION_ROUTING_MESSAGES = [
    {"id": "TR1", "message": "My order DK-10517 is delayed, can I get a discount voucher?", "language": "english", "expected": "retention"},
    {"id": "TR2", "message": "هل أنا عميل VIP؟ وما هي خصومات التأخير المتاحة؟", "language": "arabic", "expected": "retention"},
    {"id": "TR3", "message": "الطلب بتاعي اتأخر، ينفع تدوني قسيمة خصم تعويض؟", "language": "egyptian", "expected": "retention"},
    {"id": "TR4", "message": "el order DK-10511 et2a5ar, momken promo code aw voucher?", "language": "franco", "expected": "retention"},
]

# Name of each specialist agent in the ADK team (agents/dukkan_coordinator).
SPECIALIST_AGENTS = {
    "orders": "order_agent",
    "returns": "returns_agent",
    "complaints": "complaints_agent",
    "retention": "retention_agent",
}
