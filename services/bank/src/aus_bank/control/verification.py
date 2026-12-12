"""Verification: knowledge factors, generic failure, lockout, one-time codes.

Rules (docs/design/control-layer.md):
- one generic result, never which field was wrong
- three failures lock verification for this customer for 30 minutes, across calls
- answers are compared as keyed hashes or exact last-4 matches and are never stored or logged
- one-time codes are keypad-only and stored only as hashes; the code lives in the in-memory
  simulated SMS inbox until it expires
"""

import hmac
import re
import secrets
import uuid
from datetime import date

from aus_bank.control import phrases
from aus_bank.control.context import ToolContext
from aus_bank.sms_inbox import inbox
from aus_shared.auth import AuthLevel, CaptureMethod, VerificationFactor
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.events import Actor, EventType


def parse_dob(value: str) -> date | None:
    """'23041987', '23-04-1987', '23/04/1987' or '1987-04-23' -> date. None if unparseable."""
    v = value.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return date.fromisoformat(v)
        digits = re.sub(r"\D", "", v)
        if len(digits) == 8:
            return date(int(digits[4:]), int(digits[2:4]), int(digits[:2]))
    except ValueError:
        return None
    return None


def factor_for_keypad(digits: str) -> VerificationFactor | None:
    """8 digits = date of birth (DDMMYYYY); 4 digits = debit card last 4."""
    return {8: VerificationFactor.DATE_OF_BIRTH, 4: VerificationFactor.DEBIT_CARD_LAST4}.get(
        len(digits)
    )


async def _matches(ctx: ToolContext, factor: VerificationFactor, value: str) -> bool:
    cif = ctx.session.cif_id
    async with ctx.db.acquire() as conn:
        if factor is VerificationFactor.DATE_OF_BIRTH:
            dob = parse_dob(value)
            stored = await conn.fetchval(
                "SELECT dob_hash FROM bank.customers WHERE cif_id = $1", cif
            )
            return bool(
                dob and stored and hmac.compare_digest(bytes(stored), ctx.keys.dob_hash(dob))
            )
        last4 = re.sub(r"\D", "", value)[-4:]
        if len(last4) != 4:
            return False
        table = (
            "bank.debit_cards"
            if factor is VerificationFactor.DEBIT_CARD_LAST4
            else "bank.credit_cards"
        )
        return bool(
            await conn.fetchval(
                f"SELECT 1 FROM {table} WHERE cif_id = $1 AND last4 = $2",
                cif,
                last4,
            )
        )


async def _gate(ctx: ToolContext) -> ToolResult | None:
    """Refusals that come before any comparison."""
    s = ctx.session
    if not s.recognised:
        return ToolResult.refused(
            ResultStatus.DENIED, ReasonCode.NOT_REGISTERED, say=phrases.not_registered(ctx.hindi)
        )
    if await ctx.sessions.is_locked(s.cif_id):
        return ToolResult.refused(
            ResultStatus.DENIED,
            ReasonCode.VERIFICATION_LOCKED,
            say=phrases.verify_locked(ctx.hindi),
        )
    return None


async def start(ctx: ToolContext) -> ToolResult:
    s = ctx.session
    if s.auth_level >= AuthLevel.L2_VERIFIED:
        return ToolResult.ok({"verified": True}, say=phrases.verified(ctx.hindi, s.first_name))
    refusal = await _gate(ctx)
    if refusal:
        return refusal
    s.awaiting = "verification"
    await ctx.sessions.save(s, "awaiting")
    await ctx.audit.write(
        s.interaction_id,
        actor=Actor.CONTROL,
        type=EventType.AUTH_CHALLENGED,
        auth_level=int(s.auth_level),
        result_summary={"factors": ["dob", "debit_last4"]},
    )
    return ToolResult.ok(
        {"expect_keypad": True, "accepts": ["date of birth (8 digits)", "debit card last 4"]},
        say=phrases.verify_instructions(ctx.hindi),
    )


async def check_factor(
    ctx: ToolContext, factor: VerificationFactor, value: str, method: CaptureMethod
) -> ToolResult:
    s = ctx.session
    if s.auth_level >= AuthLevel.L2_VERIFIED:
        return ToolResult.ok({"verified": True}, say=phrases.verified(ctx.hindi, s.first_name))
    if factor is VerificationFactor.ONE_TIME_CODE:
        return ToolResult.refused(ResultStatus.DENIED, ReasonCode.INVALID_REQUEST)
    refusal = await _gate(ctx)
    if refusal:
        return refusal

    summary = {"factor": factor.value, "method": method.value}  # never the value itself
    if await _matches(ctx, factor, value):
        await ctx.sessions.raise_level(s, AuthLevel.L2_VERIFIED, f"{factor.value}:{method.value}")
        await ctx.audit.write(
            s.interaction_id,
            actor=Actor.CONTROL,
            type=EventType.AUTH_PASSED,
            auth_level=int(s.auth_level),
            result_summary=summary,
        )
        return ToolResult.ok({"verified": True}, say=phrases.verified(ctx.hindi, s.first_name))

    s.failed_attempts += 1
    await ctx.sessions.save(s, "failed_attempts")
    limit = ctx.policy.limits.verification_attempts
    await ctx.audit.write(
        s.interaction_id,
        actor=Actor.CONTROL,
        type=EventType.AUTH_FAILED,
        auth_level=int(s.auth_level),
        result_summary={**summary, "attempt": s.failed_attempts},
    )
    if s.failed_attempts >= limit:
        await ctx.sessions.lock_customer(s, ctx.policy.limits.verification_lockout_minutes)
        s.awaiting = None
        await ctx.sessions.save(s, "awaiting")
        await ctx.audit.write(
            s.interaction_id,
            actor=Actor.CONTROL,
            type=EventType.AUTH_LOCKED,
            auth_level=int(s.auth_level),
        )
        return ToolResult.refused(
            ResultStatus.DENIED,
            ReasonCode.VERIFICATION_LOCKED,
            say=phrases.verify_locked(ctx.hindi),
        )
    return ToolResult.refused(
        ResultStatus.DENIED,
        ReasonCode.VERIFICATION_FAILED,
        say=phrases.verify_failed(ctx.hindi),
        data={"attempts_left": limit - s.failed_attempts},
    )


async def issue_otp(ctx: ToolContext) -> ToolResult:
    """Step-up to L3: a 6-digit code in the simulated SMS inbox, typed on the keypad."""
    s = ctx.session
    if s.auth_level >= AuthLevel.L3_STEP_UP:
        return ToolResult.ok({"step_up": True}, say=phrases.step_up_passed(ctx.hindi))
    challenge_id = uuid.uuid4()
    code = f"{secrets.randbelow(1_000_000):06d}"
    ttl = ctx.policy.limits.otp_ttl_seconds
    async with ctx.db.acquire() as conn:
        await conn.execute(
            "INSERT INTO control.otp_challenges (challenge_id, call_id, cif_id, code_hash,"
            " expires_at) VALUES ($1, $2, $3, $4, now() + make_interval(secs => $5))",
            challenge_id,
            s.call_id,
            s.cif_id,
            ctx.keys.keyed_hash("otp", f"{challenge_id}:{code}"),
            float(ttl),
        )
    inbox.send(
        s.cif_id,
        f"SIMULATED SMS: {code} is your AU one-time code. Valid for {ttl // 60} minutes. "
        "Never share it with anyone, including bank staff.",
        ttl,
    )
    s.awaiting = "otp"
    await ctx.sessions.save(s, "awaiting")
    await ctx.audit.write(
        s.interaction_id,
        actor=Actor.CONTROL,
        type=EventType.AUTH_CHALLENGED,
        auth_level=int(s.auth_level),
        result_summary={"factors": ["otp"], "method": "keypad"},
    )
    return ToolResult.ok({"expect_keypad": True}, say=phrases.step_up_sent(ctx.hindi))


async def check_otp(ctx: ToolContext, digits: str) -> ToolResult:
    s = ctx.session
    async with ctx.db.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT challenge_id, code_hash, attempts FROM control.otp_challenges"
            " WHERE call_id = $1 AND passed_at IS NULL AND expires_at > now()"
            " ORDER BY created_at DESC LIMIT 1",
            s.call_id,
        )
        limit = ctx.policy.limits.otp_attempts
        if row is None or row["attempts"] >= limit:
            return ToolResult.refused(
                ResultStatus.DENIED,
                ReasonCode.PENDING_EXPIRED,
                say=phrases.step_up_failed(ctx.hindi),
            )
        expected = ctx.keys.keyed_hash("otp", f"{row['challenge_id']}:{digits}")
        ok = hmac.compare_digest(bytes(row["code_hash"]), expected)
        await conn.execute(
            "UPDATE control.otp_challenges SET attempts = attempts + 1,"
            " passed_at = CASE WHEN $2 THEN now() END WHERE challenge_id = $1",
            row["challenge_id"],
            ok,
        )
    summary = {"factor": "otp", "method": "keypad"}
    if ok:
        await ctx.sessions.raise_level(s, AuthLevel.L3_STEP_UP, "otp:keypad")
        await ctx.audit.write(
            s.interaction_id,
            actor=Actor.CONTROL,
            type=EventType.AUTH_PASSED,
            auth_level=int(s.auth_level),
            result_summary=summary,
        )
        return ToolResult.ok({"step_up": True}, say=phrases.step_up_passed(ctx.hindi))
    await ctx.audit.write(
        s.interaction_id,
        actor=Actor.CONTROL,
        type=EventType.AUTH_FAILED,
        auth_level=int(s.auth_level),
        result_summary={**summary, "attempt": row["attempts"] + 1},
    )
    return ToolResult.refused(
        ResultStatus.DENIED, ReasonCode.VERIFICATION_FAILED, say=phrases.step_up_failed(ctx.hindi)
    )


async def keypad(ctx: ToolContext, digits: str) -> ToolResult:
    """Digits typed on the phone keypad, routed here by the agent's keypad router."""
    digits = digits.rstrip("#").replace("*", "")
    awaiting = ctx.session.awaiting
    if awaiting == "otp":
        return await check_otp(ctx, digits)
    if awaiting == "verification":
        factor = factor_for_keypad(digits)
        if factor is None:  # wrong length counts as a failed attempt, with the same message
            factor = VerificationFactor.DEBIT_CARD_LAST4
        return await check_factor(ctx, factor, digits, CaptureMethod.KEYPAD)
    return ToolResult.refused(ResultStatus.DENIED, ReasonCode.INVALID_REQUEST)
