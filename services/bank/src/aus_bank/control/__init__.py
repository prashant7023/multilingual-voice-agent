"""The control layer: the only path from the agent to bank data.

gateway.py       every tool call: session -> policy -> audit -> handler -> audit
policy.py        loads policy.yaml and decides allow / refuse
registry.py      maps tool names to handler functions
context.py       what a handler receives
sessions.py      call sessions bound to one customer
verification.py  knowledge factors, lockout, one-time codes
actions.py       two-step card actions
confirmation.py  yes/no decision from the caller's raw words
masking.py       identifiers out, masked
handlers/        one module per tool family; registered on import
"""
