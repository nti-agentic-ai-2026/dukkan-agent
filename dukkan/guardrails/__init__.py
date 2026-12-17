"""Lab 3a: guardrails around the Dukkan agents.

input_check.py  flags injection and prompt-extraction attempts before the model runs
redact.py       masks phone numbers, emails and street addresses in replies and logs
callbacks.py    wires both into every agent in a team, plus the demo customer login

Guardrails are one layer. Tool permissions (ownership checks, read-only
connections) and human approval contain the damage when a check is fooled.
"""
from dukkan.guardrails.callbacks import attach_guardrails  # noqa: F401
