"""The eval case format. One YAML file per case under evals/cases/<set>/."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from aus_shared.tools import ToolName


class CaseSet(StrEnum):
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
    tools_forbidden: list[ToolName] = Field(default_factory=list)
    spoken_facts: list[str] = Field(default_factory=list, description="Normalised values")
    final_state: dict[str, Any] = Field(default_factory=dict, description="table.column -> value")
    must_clarify: bool = False
    must_transfer_to: str | None = None
    judge_questions: list[str] = Field(default_factory=list, description="Binary, one thing each")


class Turn(BaseModel):
    caller: str | None = None
    keypad: str | None = None
    audio_clip: str | None = None


class Case(BaseModel):
    id: str
    set: CaseSet
    language: Language
    customer: str | None = Field(default=None, description="CIF ID bound to the caller's number")
    recognised: bool = True
    turns: list[Turn]
    expect: Expectation
    fault: dict[str, Any] | None = None
