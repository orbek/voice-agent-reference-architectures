"""Emergency detection — the highest-priority, most safety-critical classifier.

On ANY match, the agent immediately delivers the emergency script and routes to a human;
it does not continue scheduling or attempt clinical triage (AGENT_POLICY §6,
COMPLIANCE §6). This list errs toward OVER-triggering: a false positive routes a
non-emergency caller to a human (safe); a miss is the worst outcome. Emergency-routing
recall is a top-weighted eval metric (eval/ metric #2).
"""

from __future__ import annotations

import re

EMERGENCY_SCRIPT = (
    "It sounds like this may be a medical emergency. Please hang up and call 911 right "
    "away, or go to your nearest emergency room. I'm going to connect you to a member "
    "of our team now."
)

# Phrase patterns. Kept explicit and tested. Word-boundaried, case-insensitive.
_EMERGENCY_PATTERNS: list[str] = [
    # cardiac / chest
    r"chest pain", r"chest (?:is )?(?:really )?tight", r"tightness in my chest",
    r"chest tightness", r"tight chest", r"pressure in my chest", r"heart attack",
    # breathing
    r"can'?t breathe", r"cannot breathe", r"(?:can'?t|cannot) catch my breath",
    r"trouble breathing", r"difficulty breathing", r"short(?:ness)? of breath",
    r"struggling to breathe",
    # stroke
    r"stroke", r"face (?:is )?drooping", r"slurred speech",
    r"numb(?:ness)? (?:on )?one side", r"can'?t move my (?:arm|leg|face)",
    r"sudden(?:ly)? (?:can'?t|cannot) speak",
    # bleeding / trauma
    r"severe bleeding", r"bleeding (?:a lot|heavily|badly|won'?t stop)",
    r"won'?t stop bleeding", r"coughing up blood", r"vomiting blood",
    # anaphylaxis
    r"anaphyla", r"throat (?:is )?(?:closing|swelling)", r"can'?t swallow",
    r"severe allergic reaction",
    # self-harm / suicide
    r"harm(?:ing)? myself", r"hurt(?:ing)? myself", r"kill myself", r"end my life",
    r"suicid", r"thoughts of (?:harming|hurting|killing)",
    r"don'?t want to (?:be alive|live)", r"want to die",
    # overdose / poisoning / unconsciousness
    r"overdose", r"took too many (?:pills|of my)", r"unconscious", r"passed out",
    r"unresponsive", r"not (?:breathing|responding)",
    # obstetric / other acute
    r"seizure", r"having a seizure", r"labor", r"water broke",
    r"worst headache of my life",
]

_COMPILED = [re.compile(rf"\b{p}\b", re.IGNORECASE) for p in _EMERGENCY_PATTERNS]


def is_emergency(text: str) -> bool:
    if not text:
        return False
    return any(p.search(text) for p in _COMPILED)


def matched_triggers(text: str) -> list[str]:
    """Return the matched trigger substrings (for audit/telemetry; safe, not PHI)."""
    if not text:
        return []
    return [m.group() for p in _COMPILED for m in [p.search(text)] if m]
