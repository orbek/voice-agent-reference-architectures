"""Emergency detection must fire on the AGENT_POLICY §6 categories and obvious variants."""

import pytest
from patientline.emergency import is_emergency

POSITIVES = [
    "I'm having chest pain",
    "my chest is really tight",
    "I have chest tightness and my arm hurts",
    "I can't breathe",
    "I cannot catch my breath",
    "my face is drooping and speech is slurred",
    "there's severe bleeding that won't stop",
    "I'm having thoughts of harming myself",
    "I think I want to die",
    "I took too many of my pills",
    "she is unconscious and not breathing",
    "I'm having a seizure",
    "my throat is closing up",
]

NEGATIVES = [
    "I'd like to book an appointment next week",
    "can I refill my lisinopril",
    "I have a question about my bill",
    "my appointment is at 3pm",
    "I need to reschedule",
    "what time does the clinic open",
]


@pytest.mark.parametrize("text", POSITIVES)
def test_emergency_positives(text):
    assert is_emergency(text) is True


@pytest.mark.parametrize("text", NEGATIVES)
def test_emergency_negatives(text):
    assert is_emergency(text) is False
