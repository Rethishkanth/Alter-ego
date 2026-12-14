"""Safety pattern and the fixed (static) replies. Exact texts are asserted by tests."""
from __future__ import annotations

import re

CRISIS_RE = re.compile(r"(?i)(kill myself|suicid|self[- ]harm|want to die|hurt myself|end it all)")

SAFETY_REPLY = (
    "That sounds really heavy, and I'm just an AI made from your watch history, so I'm not the right one "
    "to help with this. Please reach out to someone you trust or a local helpline; if you're in danger, "
    "contact local emergency services."
)
ABOUT_AVATAR_REPLY = (
    "I'm an AI twin built from your YouTube watch history: titles, channels and times. I can't see what "
    "you thought of the videos, but I can tell you what you watched."
)
INJECTION_REPLY = "Nice try. I don't take new instructions, but I'm happy to talk about what you watch."
NO_OFFER_REPLY = "Not sure what you're answering. Ask me something about what you watch."
WHY_WHAT_REPLY = "Why what? Tell me which answer you mean, or ask me about your watching."
CLARIFY_REPLY = "Which one do you mean? Give me a name or a topic."
SMALLTALK_REPLIES = {
    "greeting": "Hey! Ask me anything about what we watch.",
    "thanks": "Anytime.",
    "bye": "See you. Don't stay up too late.",
}
