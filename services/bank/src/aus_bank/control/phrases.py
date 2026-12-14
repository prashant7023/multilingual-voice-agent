"""Sentences the server writes and the agent speaks exactly as given.

Read-backs, outcomes and verification prompts come from here, never from the LLM, so the agent
cannot announce an action the bank did not perform. Hindi follows the project convention:
Devanagari for Hindi, English banking words in Latin script, digits for numbers.
"""

from aus_shared.banking import CardAction, CardChannel, CardKind

KEYPAD_HINT_EN = "Say yes or no, or press 1 for yes and 2 for no."
KEYPAD_HINT_HI = "हाँ या ना बोलिए, या yes के लिए 1 और no के लिए 2 दबाइए।"

CHANNEL_EN = {CardChannel.ECOM: "online payments", CardChannel.POS: "shop (POS) payments",
              CardChannel.ATM: "ATM withdrawals"}  # fmt: skip
CHANNEL_HI = {CardChannel.ECOM: "online payment", CardChannel.POS: "दुकान पर (POS) payment",
              CardChannel.ATM: "ATM से पैसे निकालना"}  # fmt: skip


def _digits(last4: str) -> str:
    return " ".join(last4)


def card_label(kind: CardKind, last4: str, card_type: str) -> str:
    return f"{kind.value} card ending {_digits(last4)} ({card_type})"


# --- verification --------------------------------------------------------------


def verify_instructions(hindi: bool) -> str:
    if hindi:
        return (
            "आपकी सुरक्षा के लिए एक छोटी सी जाँच। अपनी date of birth keypad पर 8 अंकों में डालिए, "
            "दिन, महीना, साल, फिर hash दबाइए। या अपने debit card के आख़िरी 4 अंक डालिए।"
        )
    return (
        "For your security, a quick check. Please enter your date of birth on the keypad as "
        "8 digits, day, month, year, then press hash. Or enter the last 4 digits of your "
        "debit card."
    )


def verified(hindi: bool, first_name: str | None) -> str:
    name = f" {first_name}" if first_name else ""
    if hindi:
        return f"धन्यवाद{name} जी, आपकी पहचान हो गई है।"
    return f"Thank you{name}, you're verified."


def verify_failed(hindi: bool) -> str:
    if hindi:
        return "ये details match नहीं हुईं। कृपया एक बार फिर कोशिश कीजिए।"
    return "Those details didn't match. Please try once more."


def verify_locked(hindi: bool) -> str:
    if hindi:
        return "मैं अभी आपकी पहचान नहीं कर पा रही। मैं आपको एक colleague से जोड़ सकती हूँ।"
    return "I'm not able to verify you right now. I can connect you to a colleague."


def not_registered(hindi: bool) -> str:
    if hindi:
        return (
            "Personal जानकारी के लिए कृपया अपने registered mobile number से call कीजिए। "
            "Products के सवालों में मैं अभी मदद कर सकती हूँ, या आपको colleague से जोड़ सकती हूँ।"
        )
    return (
        "For personal details, please call from your registered mobile number. I can still "
        "help with product questions, or connect you to a colleague."
    )


def step_up_sent(hindi: bool) -> str:
    if hindi:
        return (
            "आपके registered mobile पर एक one-time code भेजा गया है। उसे keypad पर डालिए, "
            "बोलकर मत बताइए।"
        )
    return (
        "I've sent a one-time code to your registered mobile. Please type it on the keypad; "
        "don't say it aloud."
    )


def step_up_passed(hindi: bool) -> str:
    return "धन्यवाद, code सही है।" if hindi else "Thank you, that code is correct."


def step_up_failed(hindi: bool) -> str:
    return "ये code सही नहीं है।" if hindi else "That code isn't right."


def secret_refused(hindi: bool) -> str:
    if hindi:
        return "कृपया OTP, PIN या CVV किसी को न बताएँ। AU कभी call पर इन्हें नहीं माँगता।"
    return "Please never share an OTP, PIN or CVV with anyone. AU never asks for them on a call."


# --- card actions ----------------------------------------------------------------


def readback(
    hindi: bool, action: CardAction, kind: CardKind, last4: str, channel: CardChannel | None
) -> str:
    d = _digits(last4)
    if hindi:
        card = f"आपका {kind.value} card जो {d} पर ख़त्म होता है"
        text = {
            CardAction.BLOCK_TEMPORARY: f"मैं {card}, उसे temporarily block कर रही हूँ। बाद में "
            "आप इसे unblock करवा सकते हैं।",
            CardAction.BLOCK_PERMANENT: f"मैं {card}, उसे permanently block कर रही हूँ। यह वापस "
            "नहीं होगा और आपको नया card लेना होगा।",
            CardAction.UNBLOCK: f"मैं {card}, उसे unblock कर रही हूँ ताकि वह फिर से चले।",
            CardAction.CHANNEL_OFF: f"मैं {card}, उस पर {CHANNEL_HI.get(channel, '')} बंद कर रही हूँ।",
            CardAction.CHANNEL_ON: f"मैं {card}, उस पर {CHANNEL_HI.get(channel, '')} चालू कर रही हूँ।",
        }[action]
        return f"{text} क्या मैं आगे बढ़ूँ? {KEYPAD_HINT_HI}"
    card = f"your {kind.value} card ending {d}"
    text = {
        CardAction.BLOCK_TEMPORARY: f"I'll temporarily block {card}. You can unblock it later.",
        CardAction.BLOCK_PERMANENT: f"I'll permanently block {card}. This can't be undone, and "
        "you'll need a replacement card.",
        CardAction.UNBLOCK: f"I'll unblock {card} so it works again.",
        CardAction.CHANNEL_OFF: f"I'll switch off {CHANNEL_EN.get(channel, '')} on {card}.",
        CardAction.CHANNEL_ON: f"I'll switch on {CHANNEL_EN.get(channel, '')} on {card}.",
    }[action]
    return f"{text} Shall I go ahead? {KEYPAD_HINT_EN}"


def outcome(
    hindi: bool,
    action: CardAction,
    kind: CardKind,
    last4: str,
    channel: CardChannel | None,
    reference: str,
) -> str:
    d = _digits(last4)
    if hindi:
        done = {
            CardAction.BLOCK_TEMPORARY: "temporarily block हो गया है",
            CardAction.BLOCK_PERMANENT: "permanently block हो गया है। नया card मँगवाने के लिए मैं "
            "मदद कर सकती हूँ",
            CardAction.UNBLOCK: "unblock हो गया है और अब चल रहा है",
            CardAction.CHANNEL_OFF: f"पर {CHANNEL_HI.get(channel, '')} बंद हो गया है",
            CardAction.CHANNEL_ON: f"पर {CHANNEL_HI.get(channel, '')} चालू हो गया है",
        }[action]
        return (
            f"हो गया। आपका {kind.value} card जो {d} पर ख़त्म होता है, {done}। "
            f"Reference number {reference} है। SMS भी भेज दिया गया है।"
        )
    done = {
        CardAction.BLOCK_TEMPORARY: "is now temporarily blocked",
        CardAction.BLOCK_PERMANENT: "is now permanently blocked. I can help you order a "
        "replacement",
        CardAction.UNBLOCK: "is unblocked and working again",
        CardAction.CHANNEL_OFF: f"now has {CHANNEL_EN.get(channel, '')} switched off",
        CardAction.CHANNEL_ON: f"now has {CHANNEL_EN.get(channel, '')} switched on",
    }[action]
    return (
        f"Done. Your {kind.value} card ending {d} {done}. Your reference number is "
        f"{reference}. An SMS confirmation has been sent."
    )


def declined(hindi: bool) -> str:
    return "ठीक है, मैंने कोई बदलाव नहीं किया।" if hindi else "Okay, I haven't made any change."


def unclear_reply(hindi: bool) -> str:
    return (
        f"माफ़ कीजिए, {KEYPAD_HINT_HI}" if hindi else f"Sorry, I didn't catch that. {KEYPAD_HINT_EN}"
    )


def goodbye(hindi: bool) -> str:
    """The closing line. The call is hung up as soon as it has played."""
    if hindi:
        return "AU Small Finance Bank को call करने के लिए धन्यवाद। आपका दिन शुभ हो, नमस्ते!"
    return "Thank you for calling AU Small Finance Bank. Have a good day. Goodbye!"


def browser_handoff(hindi: bool) -> str:
    """A call from the demo page asked for a person. A browser call cannot be moved to a desk
    phone, so the handoff stays on the agent desk as a callback with its context packet."""
    if hindi:
        return (
            "यह demo page की call है, इसलिए मैं इसे किसी colleague के phone पर नहीं भेज सकती। "
            "आपकी बात और इस call का summary हमारी team के पास पहुँच गया है। " + goodbye(True)
        )
    return (
        "This is a call from the demo page, so I can't move it to a colleague's phone. "
        "Your request and a summary of this call are now with our team. " + goodbye(False)
    )


def desk_unreachable(hindi: bool) -> str:
    """The phone line could not be moved to a person. The context packet is already saved."""
    if hindi:
        return (
            "माफ़ कीजिए, अभी मैं आपको team से नहीं जोड़ पाई। आपकी बात note कर ली गई है, "
            "थोड़ी देर बाद फिर call कीजिए। " + goodbye(True)
        )
    return (
        "Sorry, I couldn't connect you to the team just now. Your request is noted, so please "
        "call again in a little while. " + goodbye(False)
    )


def readback_incomplete(hindi: bool) -> str:
    if hindi:
        return "मैं पहले पूरी बात दोहरा देती हूँ, फिर आप बताइए।"
    return "Let me read that back in full first, then please tell me."


def action_failed(hindi: bool) -> str:
    if hindi:
        return (
            "माफ़ कीजिए, bank system ने यह पूरा नहीं किया, इसलिए कुछ नहीं बदला है। मैं फिर से "
            "कोशिश कर सकती हूँ या आपको colleague से जोड़ सकती हूँ।"
        )
    return (
        "Sorry, the bank system didn't complete this, so nothing has changed. I can try again "
        "or connect you to a colleague."
    )


def sms_body(action: CardAction, kind: CardKind, last4: str, channel: CardChannel | None,
             reference: str) -> str:  # fmt: skip
    what = {
        CardAction.BLOCK_TEMPORARY: "temporarily blocked",
        CardAction.BLOCK_PERMANENT: "permanently blocked",
        CardAction.UNBLOCK: "unblocked",
        CardAction.CHANNEL_OFF: f"{CHANNEL_EN.get(channel, '')} switched OFF",
        CardAction.CHANNEL_ON: f"{CHANNEL_EN.get(channel, '')} switched ON",
    }[action]
    return (
        f"SIMULATED SMS: Your AU {kind.value} card ending {last4} is {what}. Ref {reference}. "
        "Not you? Call 1800 1200 1200."
    )
