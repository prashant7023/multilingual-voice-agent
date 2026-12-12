"""Tool schemas the LLM sees, per stage.

Arguments carry only what the caller said ("hints"). No schema may contain a customer ID,
token, auth level or confirmation flag: identity and consent are attached by code.
Kept byte-stable between turns so the prompt cache holds.
"""

from dataclasses import dataclass, field
from typing import Any

from aus_shared.banking import CardAction, CardChannel, Department, TransferReason
from aus_shared.events import Disposition
from aus_shared.tools import ToolName, ToolStage, tools_for_stage


@dataclass(frozen=True)
class ToolSpec:
    name: ToolName
    description: str
    properties: dict[str, Any] = field(default_factory=dict)
    required: tuple[str, ...] = ()


def _str(desc: str, enum: list[str] | None = None) -> dict[str, Any]:
    spec: dict[str, Any] = {"type": "string", "description": desc}
    if enum:
        spec["enum"] = enum
    return spec


HINT = (
    "The caller's own words naming the product, e.g. 'debit card', 'Royale wala', "
    "'ending 4821'. Always include it if the caller said it; omit only if unsaid."
)

SPECS: dict[ToolName, ToolSpec] = {
    s.name: s
    for s in [
        ToolSpec(
            ToolName.GET_RATE,
            "Look up an interest rate or charge from the approved rates sheet.",
            {
                "product": _str(
                    "Product, e.g. 'fixed deposit', 'savings account', 'personal loan'."
                ),
                "variant": _str("e.g. 'senior citizen'. Omit if unsaid."),
                "tenure": _str("Tenure as said, e.g. '1 year', '400 days'. Omit if unsaid."),
                "amount": _str("Amount as digits, e.g. '500000'. Omit if unsaid."),
            },
            ("product",),
        ),
        ToolSpec(
            ToolName.SEARCH_KNOWLEDGE,
            "Search approved product and policy content. Write the query in English.",
            {"query": _str("Short English search query.")},
            ("query",),
        ),
        ToolSpec(
            ToolName.START_VERIFICATION,
            "Begin identity verification before any personal information or action.",
        ),
        ToolSpec(
            ToolName.SUBMIT_VERIFICATION,
            "Submit a verification answer the caller SPOKE. Keypad entries arrive automatically.",
            {
                "factor": _str("Which detail.", ["dob", "debit_last4", "credit_last4"]),
                "value": _str("Exactly what the caller said, as digits."),
            },
            ("factor", "value"),
        ),
        ToolSpec(
            ToolName.TRANSFER_TO_HUMAN,
            "Transfer the call to a human team with a context summary.",
            {
                "department": _str("Team.", [d.value for d in Department]),
                "reason_code": _str("Why.", [r.value for r in TransferReason]),
                "summary": _str(
                    "Two sentences for the human: what the caller wants and what was done."
                ),
            },
            ("department", "reason_code", "summary"),
        ),
        ToolSpec(
            ToolName.END_CALL,
            "End the call after the closing line has been spoken.",
            {"disposition": _str("Outcome.", [d.value for d in Disposition])},
            ("disposition",),
        ),
        ToolSpec(
            ToolName.GET_ACCOUNT_BALANCE,
            "Balance of the caller's savings account.",
            {"account_hint": _str(HINT)},
        ),
        ToolSpec(ToolName.GET_FIXED_DEPOSIT, "The caller's fixed deposit, with maturity estimate."),
        ToolSpec(
            ToolName.GET_LOAN_DETAILS, "The caller's loan: outstanding, EMI, EMIs left, due date."
        ),
        ToolSpec(ToolName.GET_CREDIT_CARD, "The caller's credit card: dues, limit, due date."),
        ToolSpec(
            ToolName.GET_DEBIT_CARD_STATUS,
            "Status of the caller's debit card and its e-commerce, POS and ATM switches.",
            {"card_hint": _str(HINT)},
        ),
        ToolSpec(
            ToolName.GET_RECENT_TRANSACTIONS,
            "Up to five recent transactions on the caller's account.",
            {"account_hint": _str(HINT), "count": {"type": "integer", "minimum": 1, "maximum": 5}},
        ),
        ToolSpec(ToolName.GET_RELATIONSHIP_SUMMARY, "Overview of all products the caller holds."),
        ToolSpec(
            ToolName.PREPARE_CARD_ACTION,
            "Prepare a card action. Returns a read-back sentence to speak exactly, then wait for "
            "the caller's answer.",
            {
                "card_hint": _str(HINT),
                "action": _str("Action.", [a.value for a in CardAction]),
                "channel": _str("For channel actions only.", [c.value for c in CardChannel]),
            },
            ("action",),
        ),
        ToolSpec(
            ToolName.CONFIRM_CARD_ACTION,
            "Call after the caller answers the read-back. The system checks their actual words.",
            {"pending_id": _str("The id returned by prepare_card_action (optional).")},
        ),
        ToolSpec(
            ToolName.REQUEST_STEP_UP,
            "Send a one-time code for actions that need extra security. The caller types it on "
            "the keypad.",
        ),
    ]
}


def specs_for_stage(stage: ToolStage) -> list[ToolSpec]:
    """Stable order (by name) so the prompt cache holds."""
    return [SPECS[name] for name in sorted(tools_for_stage(stage))]


def to_json_schema(spec: ToolSpec) -> dict[str, Any]:
    return {
        "name": spec.name.value,
        "description": spec.description,
        "parameters": {
            "type": "object",
            "properties": spec.properties,
            "required": list(spec.required),
            "additionalProperties": False,
        },
    }
