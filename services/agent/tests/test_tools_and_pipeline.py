import pytest
from pydantic import SecretStr

from aus_agent.bank_client import BankClient
from aus_agent.config import AgentSettings
from aus_agent.tools import SPECS, specs_for_stage, to_json_schema
from aus_agent.voice.call import VoiceCall, schemas
from aus_shared.events import CallChannel
from aus_shared.tools import ToolName, ToolStage, tools_for_stage

FORBIDDEN_ARG_WORDS = ("cif", "customer_id", "token", "auth", "level", "confirmed", "said_yes")


def test_every_tool_has_a_schema():
    assert set(SPECS) == set(ToolName)


@pytest.mark.parametrize("stage", list(ToolStage))
def test_stage_lists_match_shared_contract(stage):
    assert {s.name for s in specs_for_stage(stage)} == tools_for_stage(stage)


def test_no_tool_argument_can_carry_identity_or_consent():
    for spec in SPECS.values():
        for arg in spec.properties:
            assert not any(word in arg.lower() for word in FORBIDDEN_ARG_WORDS), (spec.name, arg)


def test_schemas_are_stable_and_closed():
    a = [to_json_schema(s) for s in specs_for_stage(ToolStage.VERIFIED)]
    b = [to_json_schema(s) for s in specs_for_stage(ToolStage.VERIFIED)]
    assert a == b
    assert all(s["parameters"]["additionalProperties"] is False for s in a)


def test_pipecat_function_schemas_build():
    assert len(schemas(ToolStage.PUBLIC).standard_tools) == len(tools_for_stage(ToolStage.PUBLIC))


class _FakeTransport:
    """Stands in for a Plivo or browser transport; build_worker only needs input()/output()."""

    def __init__(self) -> None:
        from pipecat.processors.frame_processor import FrameProcessor

        self._in, self._out = FrameProcessor(name="fake-in"), FrameProcessor(name="fake-out")

    def input(self):
        return self._in

    def output(self):
        return self._out


@pytest.mark.parametrize(("fallback", "rate"), [(None, 8000), ("google", 16000)])
async def test_pipeline_builds_with_dummy_keys(fallback, rate):
    """Constructs every service with today's Pipecat API. Nothing connects until the worker runs."""
    settings = AgentSettings(
        _env_file=None,
        sarvam_api_key=SecretStr("dummy"),
        openai_api_key=SecretStr("dummy"),
        google_api_key=SecretStr("dummy"),
        llm_fallback=fallback,
    )
    bank = BankClient("http://localhost:1", "t")
    try:
        call = VoiceCall(bank, settings, "c1", None, CallChannel.BROWSER, sample_rate=rate)
        worker = call.build(_FakeTransport())
        assert worker is not None and call.worker is worker
    finally:
        await bank.aclose()
