"""Entry points that run a VoiceCall on a given transport. The pipeline lives in voice/call.py.

The phone line (Plivo or Vobiz WebSocket) and the browser (WebRTC) both end up here.
"""

from loguru import logger
from pipecat.pipeline.worker import PipelineWorker
from pipecat.transports.base_transport import BaseTransport
from pipecat.workers.runner import WorkerRunner

from aus_agent.voice.call import VoiceCall


async def run_call(call: VoiceCall, transport: BaseTransport, handle_sigint: bool = False) -> None:
    """Start the bank session, build the pipeline, greet when the caller connects, and close
    the session however the call ends."""
    await call.start_session()
    worker: PipelineWorker = call.build(transport)
    runner = WorkerRunner(handle_sigint=handle_sigint)

    @transport.event_handler("on_client_connected")
    async def _connected(transport, client) -> None:
        await call.greet()

    @transport.event_handler("on_client_disconnected")
    async def _disconnected(transport, client) -> None:
        logger.info(f"Caller disconnected from {call.call_id}")
        await runner.cancel()

    try:
        await runner.add_workers(worker)
        await runner.run()
    finally:
        await call.end_session()
