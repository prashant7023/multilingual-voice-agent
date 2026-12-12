"""Plivo XML documents. See docs/research/telephony.md, sections 1 and 3."""

from xml.sax.saxutils import escape, quoteattr


def answer_xml(stream_url: str, status_callback_url: str | None = None) -> str:
    """Bidirectional mu-law 8 kHz stream. With keepCallAlive, Plivo moves to the next element
    when our stream closes, so the call hangs up as soon as the agent ends it. A transfer is
    made with the Transfer API before the stream closes, which replaces this document."""
    callback = (
        f' statusCallbackUrl={quoteattr(status_callback_url)} statusCallbackMethod="POST"'
        if status_callback_url
        else ""
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        '  <Stream bidirectional="true" keepCallAlive="true" audioTrack="inbound"'
        ' contentType="audio/x-mulaw;rate=8000" streamTimeout="900"'
        f"{callback}>{escape(stream_url)}</Stream>\n"
        "  <Hangup/>\n"
        "</Response>"
    )


def transfer_xml(desk_number: str, caller_id: str, announce: str, action_url: str) -> str:
    """Returned by the aleg_url after the Transfer API moves the call to a human desk."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        f"  <Speak>{escape(announce)}</Speak>\n"
        f"  <Dial callerId={quoteattr(caller_id)} action={quoteattr(action_url)}>\n"
        f"    <Number>{escape(desk_number)}</Number>\n"
        "  </Dial>\n"
        "</Response>"
    )


def stream_url_for(public_base_url: str) -> str:
    base = public_base_url.rstrip("/")
    if base.startswith("https://"):
        return "wss://" + base.removeprefix("https://") + "/plivo/ws"
    if base.startswith("http://"):
        return "ws://" + base.removeprefix("http://") + "/plivo/ws"
    raise ValueError(f"public_base_url must start with http(s)://, got {public_base_url!r}")
