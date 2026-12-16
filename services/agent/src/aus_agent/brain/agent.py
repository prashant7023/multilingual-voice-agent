"""The agent's turn loop, without audio. Used by the text chat and the text-mode evals.

Per caller turn:
  redact -> language tracker -> LLM (tool calls go through the bank) -> enforce server sentences
  -> pre-speech checks -> reply

Server-written sentences (`say`) are enforced in code: if the LLM paraphrases or omits one,
the exact sentence is spoken instead. A read-back counts as completed only when its exact text
was delivered, which is what the bank checks before it accepts a confirmation.
"""

import json
from dataclasses import dataclass, field
from typing import Any

from aus_agent.bank_client import BankClient
from aus_agent.brain.llm import ChatLLM
from aus_agent.brain.prompt import call_note, kb_numbers, system_prompt
from aus_agent.language import LanguageTracker, ReplyLanguage, from_preference, is_preview
from aus_agent.safety.grounding import FALLBACK_EN, Grounding, normalise
from aus_agent.safety.redaction import redact
from aus_agent.tools import specs_for_stage, to_json_schema
from aus_agent.translate import Translator
from aus_agent.turn_state import TurnState
from aus_shared.envelope import ResultStatus, ToolResult
from aus_shared.events import CallChannel, Disposition
from aus_shared.tools import ToolName, ToolStage

MAX_TOOL_ROUNDS = 6

# The Hinglish greeting opens every call. Its middle line invites the preview languages
# (decision 85). A caller whose record names a preview language hears the English one,
# machine-translated.
GREETING = {
    ReplyLanguage.HINGLISH: "नमस्ते! मैं AU Saathi हूँ, AU Small Finance Bank की AI assistant, "
    "demo line पर। आप Tamil, Marathi जैसी दूसरी भाषा में भी बात कर सकते हैं। बताइए, कैसे "
    "मदद करूँ?",
    ReplyLanguage.ENGLISH: "Hello! I'm AU Saathi, AU Small Finance Bank's AI assistant, on a "
    "demo line. How can I help?",
}
REPAIR_NOTE = (
    "Your draft reply was not spoken because a safety check failed ({}). Answer again. State "
    "only figures that appear in a tool result or the approved content; for a rate or fee call "
    "get_rate, otherwise say you will check or offer a colleague. Never say an action is done "
    "unless confirm_card_action returned ok. Reply in the language of the latest language note, "
    "in its script."
)
VERIFIED_NOTE = (
    "The caller is now verified. Personal-information and card-action tools are available. "
    "Continue with what the caller asked for."
)


def is_readback(tool: ToolName, result: ToolResult) -> bool:
    """A read-back is never translated: in a preview language the caller hears the bank's own
    words for the action they are agreeing to (decision 85)."""
    return tool is ToolName.PREPARE_CARD_ACTION and result.status is ResultStatus.OK


def tools_for(stage: ToolStage) -> list[dict[str, Any]]:
    return [{"type": "function", "function": to_json_schema(s)} for s in specs_for_stage(stage)]


def for_llm(result: ToolResult) -> str:
    """What the LLM sees: no grounding facts, no labels it does not need."""
    body = result.model_dump(mode="json", exclude_none=True, exclude={"facts", "simulated"})
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"))


@dataclass
class ToolEvent:
    name: str
    args: dict[str, Any]
    status: str
    reason: str | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Turn:
    caller: str | None
    keypad: bool
    reply: str
    tools: list[ToolEvent] = field(default_factory=list)
    blocked: list[tuple[str, list[str]]] = field(default_factory=list)
    llm_ms: list[float] = field(default_factory=list)
    prompt_tokens: int = 0
    cached_tokens: int = 0
    redacted: bool = False


class TextAgent:
    def __init__(
        self,
        bank: BankClient,
        llm: ChatLLM,
        call_id: str,
        caller_number: str | None,
        channel: CallChannel = CallChannel.EVAL_TEXT,
        translator: Translator | None = None,
    ) -> None:
        self.bank, self.llm, self.translator = bank, llm, translator
        self.call_id, self.caller_number, self.channel = call_id, caller_number, channel
        self.state = TurnState(call_id=call_id)
        self.lang = LanguageTracker()
        self.guard = Grounding(kb_numbers=set(kb_numbers()))
        self.messages: list[dict[str, Any]] = []
        self.turns: list[Turn] = []
        self.interaction_id: str | None = None
        self._pending_says: list[str] = []

    # --- lifecycle -------------------------------------------------------------
    async def start(self) -> str:
        session = await self.bank.start_session(self.call_id, self.caller_number, self.channel)
        self.interaction_id = session.interaction_id
        greeting = GREETING[ReplyLanguage.HINGLISH]
        if (preferred := from_preference(session.preferred_language)) is not None:
            self.lang = LanguageTracker(preferred)
            self._use_language()
            greeting = await self.localise(GREETING[ReplyLanguage.ENGLISH])
        self.guard.add_server_sentence(greeting)
        self.messages = [
            {"role": "system", "content": system_prompt()},
            {"role": "system", "content": call_note(session.recognised)},
            {"role": "assistant", "content": greeting},
        ]
        self.turns.append(Turn(caller=None, keypad=False, reply=greeting))
        return greeting

    async def end(self, disposition: Disposition | None = None) -> None:
        if disposition is None:
            disposition = (
                Disposition.TRANSFERRED if self.state.transfer_requested else (Disposition.ANSWERED)
            )
        # The transcript goes to the console at the end, so it never slows a measured turn.
        for t in self.turns:
            if t.caller:
                await self.bank.turn(self.call_id, "caller", t.caller)
            elif t.keypad:
                await self.bank.turn(self.call_id, "caller", "(keypad entry)")
            if t.reply:
                await self.bank.turn(self.call_id, "agent", t.reply)
        await self.bank.end_session(
            self.call_id, disposition, languages=sorted(self.lang.seen or {self.lang.current.value})
        )

    # --- caller input ----------------------------------------------------------
    async def say(self, text: str) -> str:
        """One spoken caller turn (in text mode: one typed line)."""
        red = redact(text)
        if red.changed:
            await self.bank.event(
                self.call_id,
                "secret.redacted",
                {"count": red.secrets + red.long_numbers, "kinds": red.kinds},
            )
        self.state.last_user_transcript = red.text
        self.state.last_keypad_digit = None
        first_turn = self.state.detected_language is None
        if self.lang.observe(red.text) or first_turn:
            self._use_language()
            self.messages.append({"role": "system", "content": self.lang.note})
            await self.bank.event(self.call_id, "language.set", {"language": self.lang.current})
        self.state.detected_language = self.lang.current.value
        self.messages.append({"role": "user", "content": red.text})
        turn = Turn(caller=red.text, keypad=False, reply="", redacted=red.changed)
        turn.reply = await self._respond(turn)
        self.turns.append(turn)
        return turn.reply

    async def keypad(self, digits: str) -> str:
        """Keypad digits. Verification digits and codes go to the bank only, never the LLM."""
        turn = Turn(caller=None, keypad=True, reply="")
        if digits.strip("#") in ("1", "2") and self.state.readback_text:
            self.state.last_keypad_digit = digits.strip("#")
            self.messages.append(
                {
                    "role": "system",
                    "content": f"The caller pressed {self.state.last_keypad_digit} "
                    "on the keypad in reply to the read-back. Call confirm_card_action.",
                }
            )
            turn.reply = await self._respond(turn)
            self.turns.append(turn)
            return turn.reply

        resp = await self.bank.keypad(self.call_id, digits)
        spoken = await self.localise(resp.say or "")
        if spoken:
            self.guard.add_server_sentence(spoken)
            self.messages.append({"role": "assistant", "content": spoken})
        if resp.auth_level is not None and resp.auth_level > self.state.auth_level:
            self._raise_level(resp.auth_level)
        if resp.accepted:
            more = await self._respond(turn)
            turn.reply = f"{spoken} {more}".strip()
        else:
            self.messages.append(
                {
                    "role": "system",
                    "content": f"Keypad entry not accepted ({resp.status}). The "
                    "caller has been told. If verification is locked, offer a colleague.",
                }
            )
            turn.reply = spoken or await self._respond(turn)
        self.turns.append(turn)
        return turn.reply

    # --- the loop --------------------------------------------------------------
    async def _respond(self, turn: Turn) -> str:
        self._pending_says = []
        hindi = self.lang.current is not ReplyLanguage.ENGLISH
        fallback = await self.localise(FALLBACK_EN) if is_preview(self.lang.current) else None
        outcome = self.guard.check(
            self._enforce_server_sentences(await self._llm_loop(turn)), hindi, fallback
        )
        if outcome.blocked:
            turn.blocked = outcome.blocked
            reasons = sorted({r for _, rs in outcome.blocked for r in rs})
            await self.bank.event(
                self.call_id, "guard.blocked", {"count": len(outcome.blocked), "reasons": reasons}
            )
            # One repair attempt: the draft is never shown to the caller or kept in context.
            self.messages.append(
                {"role": "system", "content": REPAIR_NOTE.format(", ".join(reasons))}
            )
            retry = self.guard.check(
                self._enforce_server_sentences(await self._llm_loop(turn)), hindi, fallback
            )
            if not retry.blocked:
                outcome = retry
            else:
                turn.blocked += retry.blocked
        self._mark_delivered(outcome.text)
        self.messages.append({"role": "assistant", "content": outcome.text})
        return outcome.text

    async def _llm_loop(self, turn: Turn) -> str:
        """LLM calls until it answers in words; tool calls in between go through the bank."""
        text = ""
        for _ in range(MAX_TOOL_ROUNDS):
            reply = await self.llm.complete(self.messages, tools_for(self.state.stage))
            turn.llm_ms.append(reply.latency_ms)
            turn.prompt_tokens += reply.prompt_tokens
            turn.cached_tokens += reply.cached_tokens
            if not reply.tool_calls:
                text = reply.text
                break
            self.messages.append(
                {
                    "role": "assistant",
                    "content": reply.text or None,
                    "tool_calls": [
                        {
                            "id": c.id,
                            "type": "function",
                            "function": {"name": c.name, "arguments": c.raw_arguments},
                        }
                        for c in reply.tool_calls
                    ],
                }
            )
            for call in reply.tool_calls:
                content = await self._run_tool(call.name, call.arguments, turn)
                self.messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
        return text

    async def _run_tool(self, name: str, args: dict[str, Any], turn: Turn) -> str:
        try:
            tool = ToolName(name)
        except ValueError:
            return json.dumps({"status": "denied", "reason": "UNKNOWN_TOOL"})
        if tool not in {s.name for s in specs_for_stage(self.state.stage)}:
            return json.dumps({"status": "denied", "reason": "TOOL_NOT_AVAILABLE_NOW"})
        if tool is ToolName.PREPARE_CARD_ACTION:
            self.state.readback_text, self.state.readback_completed = None, False
        if tool is ToolName.CONFIRM_CARD_ACTION and self.state.pending_id:
            # Code supplies the ID; the LLM never has to copy it correctly.
            args = {**args, "pending_id": self.state.pending_id}

        result = await self.bank.call_tool(self.call_id, tool, args, self.state.evidence())
        if result.say and not is_readback(tool, result):  # read-backs stay as the bank wrote
            result = result.model_copy(update={"say": await self.localise(result.say)})
        turn.tools.append(
            ToolEvent(
                name,
                args,
                result.status.value,
                result.reason.value if result.reason else None,
                result.data,
            )
        )
        self.guard.add_facts(result.facts)
        for passage in result.data.get("passages", []):
            self.guard.add_passage_text(passage.get("text", ""))
        if result.say:
            self.guard.add_server_sentence(result.say)
            self._pending_says.append(result.say)

        if tool is ToolName.PREPARE_CARD_ACTION and result.status is ResultStatus.OK:
            self.state.readback_text = result.say
            self.state.pending_id = result.data.get("pending_id")
        if tool is ToolName.CONFIRM_CARD_ACTION:
            self.state.last_keypad_digit = None
            if (
                result.reason
                and result.reason.value == "READBACK_INCOMPLETE"
                and (self.state.readback_text)
            ):
                self._pending_says.append(self.state.readback_text)  # read it again, in full
            if result.status is ResultStatus.OK and result.data.get("done"):
                self.guard.successful_actions += 1
            if result.status is not ResultStatus.NOT_CONFIRMED or (
                result.reason and (result.reason.value in ("CALLER_DECLINED", "PENDING_EXPIRED"))
            ):
                self.state.readback_text, self.state.readback_completed = None, False
        if result.data.get("verified") and self.state.auth_level < 2:
            self._raise_level(2)
        if result.data.get("step_up") and self.state.auth_level < 3:
            self._raise_level(3)
        if result.data.get("transfer_pending"):
            self.state.transfer_requested = True
        if tool is ToolName.END_CALL and result.status is ResultStatus.OK:
            self.state.ended = True
        return for_llm(result)

    # --- preview languages ---------------------------------------------------------
    async def localise(self, text: str) -> str:
        """A server sentence in the caller's preview language (English if that fails)."""
        if not text or self.translator is None or not is_preview(self.lang.current):
            return text
        return await self.translator.to(text, self.lang.current)

    def _use_language(self) -> None:
        preview = self.lang.preview
        self.guard.use_language(preview.chars if preview else "", preview is not None)

    def _raise_level(self, level: int) -> None:
        self.state.auth_level = level
        if level >= 2 and self.state.stage is ToolStage.PUBLIC:
            self.state.stage = ToolStage.VERIFIED
            self.messages.append({"role": "system", "content": VERIFIED_NOTE})

    def _enforce_server_sentences(self, text: str) -> str:
        """Every server sentence from this turn is spoken verbatim. If the LLM left one out
        or reworded it, the server sentences replace the LLM's text."""
        if not self._pending_says:
            return text
        spoken = normalise(text)
        if all(normalise(s) in spoken for s in self._pending_says):
            return text
        return " ".join(dict.fromkeys(self._pending_says))

    def _mark_delivered(self, spoken: str) -> None:
        if self.state.readback_text and normalise(self.state.readback_text) in normalise(spoken):
            self.state.readback_completed = True
