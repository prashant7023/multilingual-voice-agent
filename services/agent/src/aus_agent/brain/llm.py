"""One client for both LLM providers, through the OpenAI-compatible chat API.

OpenAI is called directly; Gemini through Google's OpenAI-compatible endpoint, so prompts, tool
schemas and parsing are identical and switching providers is a setting (decision 50).
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any

from openai import AsyncOpenAI

from aus_agent.config import AgentSettings, LLMProvider

GEMINI_OPENAI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai/"


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    raw_arguments: str


@dataclass
class LLMReply:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    latency_ms: float = 0.0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0


class MissingKey(RuntimeError):
    pass


def _strict_if_possible(tool: dict[str, Any]) -> dict[str, Any]:
    """OpenAI strict mode guarantees the arguments match the schema. It needs every property
    required, so it applies to tools whose arguments are all mandatory (e.g. transfer).
    Observed 12 Dec: without it, Luna sometimes called transfer_to_human with no arguments."""
    fn = tool["function"]
    params = fn.get("parameters", {})
    props = set(params.get("properties", {}))
    if props and props == set(params.get("required", [])):
        return {**tool, "function": {**fn, "strict": True}}
    return tool


class ChatLLM:
    def __init__(self, settings: AgentSettings, provider: LLMProvider | None = None) -> None:
        self.provider = provider or settings.llm_primary
        if self.provider is LLMProvider.GOOGLE:
            key = settings.google_api_key.get_secret_value()
            self.model = settings.google_model
            self.client = AsyncOpenAI(api_key=key, base_url=GEMINI_OPENAI_BASE, max_retries=4)
            self.extra: dict[str, Any] = {"reasoning_effort": settings.google_reasoning_effort}
        else:
            key = settings.openai_api_key.get_secret_value()
            self.model = settings.openai_model
            self.client = AsyncOpenAI(api_key=key, max_retries=4)
            # Function tools on chat completions need reasoning off for the Luna models.
            self.extra = {"reasoning_effort": "none"}
        if not key:
            raise MissingKey(f"no API key for {self.provider.value}; see .env.example")

    @property
    def label(self) -> str:
        return f"{self.provider.value}:{self.model}"

    async def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], max_tokens: int = 400
    ) -> LLMReply:
        if self.provider is LLMProvider.OPENAI:
            tools = [_strict_if_possible(t) for t in tools]
        started = time.perf_counter()
        r = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools or None,
            max_completion_tokens=max_tokens,
            **self.extra,
        )
        latency = (time.perf_counter() - started) * 1000
        msg = r.choices[0].message
        calls = []
        for tc in msg.tool_calls or []:
            raw = tc.function.arguments or "{}"
            try:
                args = json.loads(raw)
            except json.JSONDecodeError:
                args = {}
            args = args if isinstance(args, dict) else {}
            calls.append(ToolCall(tc.id, tc.function.name, args, raw))
        usage = r.usage
        details = getattr(usage, "prompt_tokens_details", None) if usage else None
        return LLMReply(
            text=(msg.content or "").strip(),
            tool_calls=calls,
            latency_ms=latency,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            cached_tokens=(getattr(details, "cached_tokens", 0) or 0) if details else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
        )
