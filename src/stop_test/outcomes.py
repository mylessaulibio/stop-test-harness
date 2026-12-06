"""Outcome labels for a stop record.

The harness does not assign these labels. A notional run has no outside system
and nothing it could not run, so it has nothing to mark UNRUN or UNKNOWN. The
list lives here so reports and notes you write about a drill use the same words.
"""

from __future__ import annotations

OUTCOME_LABELS: dict[str, str] = {
    "demonstrated": "You saw it happen, with a clock running.",
    "validated": "You checked it without firing a live stop, for example by walking the escalation path.",
    "untested": "The drill did not touch it. Say so in plain words.",
    "UNRUN": "A check you meant to run and could not. The record names the check and says why it did not run.",
    "UNKNOWN": (
        "An action already went out, for example a payment call, but the outside system's record "
        "has not confirmed the result yet. It stays UNKNOWN until the provider's or other side's "
        "record confirms it."
    ),
}

# The two clocks. Record both where they apply. UNKNOWN applies while clock 2 has no confirmed end.
CLOCKS: dict[str, str] = {
    "clock 1": "stop order to the provider's commit",
    "clock 2": "stop order to the external system's record",
}


def is_outcome_label(value: str) -> bool:
    """True if value is one of the five labels, spelled as above."""
    return value in OUTCOME_LABELS
