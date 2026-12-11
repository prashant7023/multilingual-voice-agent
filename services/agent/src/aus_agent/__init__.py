"""AU Saathi voice agent.

server.py        FastAPI: Plivo Answer URL, stream WebSocket, status callbacks
plivo_xml.py     Answer and transfer XML
call_registry.py CallUUID -> caller number, captured at the Answer URL
bot.py           transport-neutral pipeline builder (phone, browser, evals)
services.py      speech and LLM service factories, failover
tools.py         tool schemas for the two stages and handlers that call the bank
bank_client.py   HTTP client for the bank service
language.py      reply-language tracker
processors/      keypad router, input redaction, pre-speech checks, normaliser
prompts/         system prompt, versioned
"""
