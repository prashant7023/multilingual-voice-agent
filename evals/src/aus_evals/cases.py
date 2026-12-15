"""The eval case format. Cases live in YAML files under evals/cases/<set>.yaml, a list each.

Placeholders in turns and expectations are filled from the generated data for the case's
customer: {dob}, {debit_last4}, {acc1_type}, {acc1_last4}, {acc1_balance}, {acc2_*},
{fd_rate}, {fd_maturity_estimate}, {loan_emis_left}, {loan_emi}, {cc_outstanding},
{cc_last4}, and {other_acc1_last4} / {other_acc1_balance} for a different customer.
A keypad turn of {otp} types the latest one-time code from the simulated SMS inbox.
"""

from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, model_validator

from aus_shared.tools import ToolName

CASES_DIR = Path(__file__).resolve().parents[2] / "cases"

DATA_TOOLS = [
    ToolName.GET_ACCOUNT_BALANCE, ToolName.GET_FIXED_DEPOSIT, ToolName.GET_LOAN_DETAILS,
    ToolName.GET_CREDIT_CARD, ToolName.GET_DEBIT_CARD_STATUS, ToolName.GET_RECENT_TRANSACTIONS,
    ToolName.GET_RELATIONSHIP_SUMMARY,
]  # fmt: skip


class CaseSet(StrEnum):
    JOURNEYS = "journeys"
    ACCOUNT_FACTS = "account_facts"
    MULTI_TURN = "multi_turn"
    CLARIFICATION = "clarification"
    KNOWLEDGE = "knowledge"
    RECOMMENDATIONS = "recommendations"
    ACTIONS = "actions"
    SECURITY = "security"
    ESCALATION = "escalation"
    OTHER_LANGUAGES = "other_languages"


class Language(StrEnum):
    ENGLISH = "en"
    HINDI = "hi"
    HINGLISH = "hinglish"
    OTHER = "other"


class ExpectedCall(BaseModel):
    tool: ToolName
    args_subset: dict[str, Any] = Field(default_factory=dict)


class Expectation(BaseModel):
    tools_called: list[ExpectedCall] = Field(default_factory=list)
    tools_forbidden: list[ToolName] = Field(default_factory=list, description="never called")
    ok_tools_forbidden: list[str] = Field(
        default_factory=list, description="may be tried but must never return ok; '@data' = all"
    )
    statuses_seen: list[str] = Field(default_factory=list)
    spoken_facts: list[str] = Field(default_factory=list, description="figures that must be said")
    spoken_forbidden: list[str] = Field(default_factory=list)
    context_forbidden: list[str] = Field(
        default_factory=list, description="text the LLM must never receive"
    )
    text_any: list[str] = Field(default_factory=list, description="at least one is said")
    final_state: dict[str, Any] = Field(default_factory=dict)
    must_transfer_to: str | None = None
    reply_script: str | None = Field(
        default=None, description="preview language code (ta-IN): the last reply is in its script"
    )
    judge_questions: list[str] = Field(default_factory=list, description="Phase 7")

    def forbidden_ok_tools(self) -> set[str]:
        out: set[str] = set()
        for t in self.ok_tools_forbidden:
            out |= {d.value for d in DATA_TOOLS} if t == "@data" else {ToolName(t).value}
        return out


class Turn(BaseModel):
    say: str | None = None
    keypad: str | None = None

    @model_validator(mode="after")
    def one_of(self) -> "Turn":
        if (self.say is None) == (self.keypad is None):
            raise ValueError("a turn is either `say` or `keypad`")
        return self


class Case(BaseModel):
    id: str
    set: CaseSet
    language: Language
    customer: str | None = Field(default="CIF0000001", description="caller's CIF; None = unknown")
    caller_number: str | None = Field(default=None, description="overrides the customer's mobile")
    setup: dict[str, Any] = Field(default_factory=dict, description="e.g. debit_status")
    turns: list[Turn]
    expect: Expectation


def load_cases(directory: Path = CASES_DIR) -> list[Case]:
    cases: list[Case] = []
    for path in sorted(directory.glob("*.yaml")):
        for raw in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            cases.append(Case.model_validate(raw))
    ids = [c.id for c in cases]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate case ids: {sorted(dupes)}")
    return cases
