"""
agentic_ai/request.py — the facts the controller reads from the user's request (Version C).
Owner: package 3.

The LLM plans, but three facts are checked in code because a 7B model gets time arithmetic
wrong: where the user lives (a ticket is needed), when the tour must start, and when it must
be finished. They only feed the guards in the controller; the LLM never sees this parser.
"""

import re
from datetime import datetime, timedelta

from rapidfuzz import fuzz

CITIES = ("jakarta", "bekasi", "bogor", "depok", "tangerang", "cirebon")
BUDGET_RE = re.compile(r"Rp\s?[\d.,]+", re.IGNORECASE)
DEADLINE_RE = re.compile(r"\b(?:before|sebelum|by)\s+(\d{1,2})[:.](\d{2})\b", re.IGNORECASE)
TIME_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")


def parse_request(text: str) -> dict:
    """origin (city or None), start ("HH:MM" or None) and deadline ("HH:MM" or None)."""
    rest = BUDGET_RE.sub(" ", text)                   # "500.000" is not a time
    deadline_m = DEADLINE_RE.search(rest)
    rest = DEADLINE_RE.sub(" ", rest)                 # the deadline is not the start time
    start_m = TIME_RE.search(rest)
    lowered = text.lower()
    origin = next((c.title() for c in CITIES if fuzz.partial_ratio(c, lowered) >= 85), None)
    return {
        "origin": origin,
        "start": f"{int(start_m.group(1)):02d}:{start_m.group(2)}" if start_m else None,
        "deadline": f"{int(deadline_m.group(1)):02d}:{deadline_m.group(2)}" if deadline_m else None,
    }


def latest_arrival(request: dict, duration_h: float | None) -> str | None:
    """The latest time the ticket may arrive: the start time, or deadline minus the tour duration."""
    limits = []
    if request["start"]:
        limits.append(request["start"])
    if request["deadline"] and duration_h is not None:
        end = datetime.strptime(request["deadline"], "%H:%M") - timedelta(hours=duration_h)
        limits.append(end.strftime("%H:%M"))
    return min(limits) if limits else None
