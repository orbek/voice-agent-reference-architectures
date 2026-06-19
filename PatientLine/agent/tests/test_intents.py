"""Intent classification cascade — emergency wins; refills/clinical/scheduling routed."""

import pytest
from patientline.intents import Intent, classify

CASES = [
    ("I'm having chest pain", Intent.EMERGENCY),
    ("just let me talk to a real person", Intent.HUMAN_REQUEST),
    ("I don't want to be recorded", Intent.HUMAN_REQUEST),
    ("should I take ibuprofen for this", Intent.CLINICAL_QUESTION),
    ("do I have an infection", Intent.CLINICAL_QUESTION),
    ("can you refill my lisinopril", Intent.REFILL),
    ("I'm out of my medication", Intent.REFILL),
    ("I need to reschedule my appointment", Intent.SCHEDULE_CHANGE),
    ("cancel my appointment please", Intent.SCHEDULE_CHANGE),
    ("I want to book an appointment", Intent.SCHEDULE_NEW),
    ("can I schedule a routine visit", Intent.SCHEDULE_NEW),
    ("I'd like to come in for a physical", Intent.SCHEDULE_NEW),
    ("I have a question about my bill", Intent.BILLING),
    ("I need to update my address", Intent.INTAKE),
    ("uh, hello?", Intent.OTHER),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_classify(text, expected):
    assert classify(text) == expected


def test_emergency_beats_everything():
    # an emergency mentioned alongside scheduling still classifies as emergency
    assert classify("I want to book a visit but my chest is really tight") == Intent.EMERGENCY
