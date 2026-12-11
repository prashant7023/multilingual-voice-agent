"""Audit event vocabulary. See docs/design/control-layer.md, "Audit trail"."""

from enum import StrEnum


class Actor(StrEnum):
    CALLER = "caller"
    AGENT = "agent"
    CONTROL = "control"
    BANK = "bank"
    HUMAN = "human"
    SYSTEM = "system"


class EventType(StrEnum):
    CALL_STARTED = "call.started"
    LANGUAGE_SET = "language.set"
    INTENT_RECOGNISED = "intent.recognised"
    AUTH_CHALLENGED = "auth.challenged"
    AUTH_PASSED = "auth.passed"
    AUTH_FAILED = "auth.failed"
    AUTH_LOCKED = "auth.locked"
    TOOL_REQUESTED = "tool.requested"
    POLICY_DECIDED = "policy.decided"
    BANK_CALLED = "bank.called"
    ACTION_PREPARED = "action.prepared"
    CONFIRMATION_READ_BACK = "confirmation.read_back"
    CONFIRMATION_RECEIVED = "confirmation.received"
    ACTION_EXECUTED = "action.executed"
    ACTION_FAILED = "action.failed"
    GUARD_BLOCKED = "guard.blocked"
    SECRET_REDACTED = "secret.redacted"
    ESCALATION_TRIGGERED = "escalation.triggered"
    TRANSFER_STARTED = "transfer.started"
    ERROR = "error"
    CALL_ENDED = "call.ended"


class Decision(StrEnum):
    ALLOW = "allow"
    DENY = "deny"
    NEEDS_VERIFICATION = "needs_verification"
    NEEDS_STEP_UP = "needs_step_up"


class Disposition(StrEnum):
    ANSWERED = "answered"
    COMPLETED = "completed"
    TRANSFERRED = "transferred"
    ABANDONED = "abandoned"


class CallChannel(StrEnum):
    PHONE = "phone"
    BROWSER = "browser"
    EVAL_TEXT = "eval_text"
    EVAL_AUDIO = "eval_audio"
