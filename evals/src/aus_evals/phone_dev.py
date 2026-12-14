"""Run the agent's phone endpoint locally, with the bank in-process, for a real phone call.

    uv run poe phone          # serves http://localhost:8000 (/plivo/answer, /plivo/ws)
                              # and the bank + console API on http://127.0.0.1:8001
    ngrok http 8000           # in another terminal; put the https URL in PUBLIC_BASE_URL

The Plivo number's application must point its Answer URL at
    {PUBLIC_BASE_URL}/plivo/answer   (POST)
which `uv run poe plivo-link` sets up (it asks before changing anything).
"""

import asyncio
import sys

import uvicorn
from loguru import logger

from aus_agent.config import get_settings
from aus_agent.server import app as agent_app
from aus_evals.local import CONSOLE_PORT, local_bank

PORT = 8000


async def main_async() -> None:
    s = get_settings()
    if not s.public_base_url.startswith("https://"):
        logger.warning("PUBLIC_BASE_URL is not an https URL; Plivo will not reach this server. "
                       "Run `ngrok http 8000` and set PUBLIC_BASE_URL in .env.")  # fmt: skip
    async with local_bank(serve_port=CONSOLE_PORT) as bank:
        agent_app.state.bank = bank
        logger.info(f"Phone endpoint on http://localhost:{PORT}; public: {s.public_base_url}")
        server = uvicorn.Server(uvicorn.Config(agent_app, host="0.0.0.0", port=PORT,
                                               ws="websockets", log_level="info"))  # fmt: skip
        await server.serve()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
