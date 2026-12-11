"""Policy table: who may call which tool. Loaded from policy.yaml."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from aus_shared.auth import AuthLevel
from aus_shared.banking import CardAction
from aus_shared.envelope import ReasonCode, ResultStatus
from aus_shared.events import Decision
from aus_shared.tools import ToolName

POLICY_PATH = Path(__file__).with_name("policy.yaml")


class ActionRule(BaseModel):
    min_level: AuthLevel
    warn_irreversible: bool = False


class ToolRule(BaseModel):
    min_level: AuthLevel
    confirmation: bool = False
    attempt_limited: bool = False
    level_from_pending: bool = False
    by_action: dict[CardAction, ActionRule] = Field(default_factory=dict)


class Limits(BaseModel):
    pending_action_ttl_seconds: int
    verification_attempts: int
    verification_lockout_minutes: int
    otp_ttl_seconds: int
    otp_attempts: int
    max_transactions: int
    session_ttl_minutes: int
    tool_timeout_seconds: float
    demo_binding_minutes: int


class Policy(BaseModel):
    version: int
    tools: dict[ToolName, ToolRule]
    limits: Limits

    def required_level(self, tool: ToolName, args: dict[str, Any]) -> AuthLevel:
        rule = self.tools[tool]
        if rule.by_action:
            try:
                action = CardAction(args.get("action", ""))
            except ValueError:
                return rule.min_level  # the handler rejects an unknown action
            if action in rule.by_action:
                return max(rule.min_level, rule.by_action[action].min_level)
        return rule.min_level

    def decide(self, tool: ToolName, args: dict[str, Any], level: AuthLevel) -> "PolicyDecision":
        """Level check only. Ownership, state and confirmation are checked by the handlers."""
        needed = self.required_level(tool, args)
        if level >= needed:
            return PolicyDecision(Decision.ALLOW, needed)
        if needed is AuthLevel.L3_STEP_UP and level >= AuthLevel.L2_VERIFIED:
            return PolicyDecision(
                Decision.NEEDS_STEP_UP,
                needed,
                ResultStatus.NEEDS_STEP_UP,
                ReasonCode.STEP_UP_REQUIRED,
            )
        return PolicyDecision(
            Decision.NEEDS_VERIFICATION,
            needed,
            ResultStatus.NEEDS_VERIFICATION,
            ReasonCode.AUTH_REQUIRED,
        )


@dataclass(frozen=True)
class PolicyDecision:
    decision: Decision
    required_level: AuthLevel
    status: ResultStatus | None = None
    reason: ReasonCode | None = None

    @property
    def allowed(self) -> bool:
        return self.decision is Decision.ALLOW


def load_policy(path: Path = POLICY_PATH) -> Policy:
    with path.open(encoding="utf-8") as f:
        return Policy.model_validate(yaml.safe_load(f))


@lru_cache
def get_policy() -> Policy:
    return load_policy()
