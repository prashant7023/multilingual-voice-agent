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


DESK_RING_SECONDS = 25

# Plivo's own voice speaks these, after our stream has gone, so they stay short and English.
DESK_MISSED = (
    "Sorry, no one from our team could take your call right now. Your request has been noted. "
    "Please call again in a little while. Goodbye."
)


def transfer_xml(
    desk_number: str,
    caller_id: str,
    action_url: str,
    announce: str | None = None,
    ring_seconds: int = DESK_RING_SECONDS,
) -> str:
    """Returned by the aleg_url after the Transfer API moves the call to a human desk. The
    agent has already said 'connecting you', so there is no announcement by default; the
    caller hears ringing."""
    speak = f"  <Speak>{escape(announce)}</Speak>\n" if announce else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        f"{speak}"
        f"  <Dial callerId={quoteattr(caller_id)} action={quoteattr(action_url)}"
        f' method="POST" timeout="{ring_seconds}">\n'
        f"    <Number>{escape(desk_number)}</Number>\n"
        "  </Dial>\n"
        "</Response>"
    )


def after_dial_xml(answered: bool) -> str:
    """Run when the desk call ends: hang up, or apologise first if nobody picked up."""
    speak = "" if answered else f"  <Speak>{escape(DESK_MISSED)}</Speak>\n"
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<Response>\n{speak}  <Hangup/>\n</Response>'


def stream_url_for(public_base_url: str) -> str:
    base = public_base_url.rstrip("/")
    if base.startswith("https://"):
        return "wss://" + base.removeprefix("https://") + "/plivo/ws"
    if base.startswith("http://"):
        return "ws://" + base.removeprefix("http://") + "/plivo/ws"
    raise ValueError(f"public_base_url must start with http(s)://, got {public_base_url!r}")
