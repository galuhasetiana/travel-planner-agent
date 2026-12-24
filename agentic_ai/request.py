"""
agentic_ai/request.py — the facts of the user's request that the controller's guards need (Version C).
Owner: package 3.

Four facts feed the guards: where the user lives (a ticket is needed), when the tour starts,
when it must be finished, and the budget. Following the blueprint ("Version C: LLM reads the
text"), the LLM reads them from the request, so everyday wording works ("setengah 9",
"700rb", "jam 2 siang"). Code then does what a 7B model is bad at:

  - validate: a time must be a real HH:MM, a budget a plausible amount in rupiah, the city one
    the data knows;
  - fill gaps: a fact the LLM left out or got invalid is taken from the fixed patterns in
    common/text_rules.py when they find it;
  - compare: where the LLM and the patterns disagree, the LLM's value is used and the
    difference is written to the trace ([Check]) for the analysis;
  - all arithmetic (deadline minus tour duration, budget totals) stays in code.

If the LLM cannot be reached or keeps replying invalid JSON, the patterns alone are used.
"""

import re
from datetime import datetime, timedelta

from pydantic import BaseModel
from rapidfuzz import fuzz

from agentic_ai import llm
from common.text_rules import find_budget, start_and_deadline

CITIES = ("jakarta", "bekasi", "bogor", "depok", "tangerang", "cirebon")
SHORT_CITY_NAMES = {"jkt": "Jakarta", "dki": "Jakarta", "bks": "Bekasi", "tng": "Tangerang", "crb": "Cirebon"}
MIN_BUDGET, MAX_BUDGET = 10_000, 100_000_000    # rupiah; outside this the number was misread
EXTRACT_TRIES = 2                                # one retry after an invalid reply
FIELDS = ("origin", "start", "deadline", "budget")


class RequestFacts(BaseModel):
    origin: str | None = None
    start: str | None = None
    deadline: str | None = None
    budget: int | None = None


EXTRACT_PROMPT = """You read one travel request and return its facts as JSON: origin, start, deadline, budget.
- origin: the city the user lives in or travels from; null if not said.
- start: when the tour should start, HH:MM in 24-hour time; null if not said.
- deadline: when the tour must be finished at the latest, HH:MM in 24-hour time; null if not said.
- budget: the total budget in rupiah as a whole number; null if not said.
Indonesian wording: "setengah 9" = 08:30, "jam 9 pagi" = 09:00, "jam 2 siang" = 14:00, "jam 4 sore" = 16:00,
"1 juta" = 1000000, "1,5 jt" = 1500000, "700rb" or "700 ribu" = 700000, "750k" = 750000.
Only copy what the user said. Do not guess a missing fact."""

EXAMPLES = [
    ("dari bekasi, pengen ke Lembang, berangkat setengah 8, pulang sebelum jam 5 sore, dana 750rb",
     '{"origin": "Bekasi", "start": "07:30", "deadline": "17:00", "budget": 750000}'),
    ("I want to see museums in Bandung, start at 10:00.",
     '{"origin": null, "start": "10:00", "deadline": null, "budget": null}'),
]


def latest_arrival(request: dict, duration_h: float | None) -> str | None:
    """The latest time the ticket may arrive: the start time, or deadline minus the tour duration."""
    limits = []
    if request["start"]:
        limits.append(request["start"])
    if request["deadline"] and duration_h is not None:
        end = datetime.strptime(request["deadline"], "%H:%M") - timedelta(hours=duration_h)
        limits.append(end.strftime("%H:%M"))
    return min(limits) if limits else None


# ---- the fixed patterns (gap filler and fallback) ----------------------------------
def known_city(text: str | None) -> str | None:
    """The data's city named in the text (typos allowed), or None."""
    if not text:
        return None
    lowered = text.lower()
    words = set(re.findall(r"[a-z]+", lowered))
    short = next((city for name, city in SHORT_CITY_NAMES.items() if name in words), None)  # whole word only
    return short or next((c.title() for c in CITIES if fuzz.partial_ratio(c, lowered) >= 85), None)


def parse_request(text: str) -> dict:
    """origin, start and deadline from the fixed patterns only."""
    start, deadline = start_and_deadline(text)
    return {"origin": known_city(text), "start": start, "deadline": deadline}


def facts_from_rules(text: str) -> dict:
    return {**parse_request(text), "budget": find_budget(text)[0]}


# ---- validation of what the LLM returned -------------------------------------------
def clock(value) -> str | None:
    m = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})(?::\d{2})?\s*", str(value or ""))
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def validate(raw: RequestFacts) -> tuple[dict, list[str]]:
    """Keep only values that make sense; say what was dropped."""
    facts, dropped = {}, []
    facts["origin"] = known_city(raw.origin)
    if raw.origin and not facts["origin"]:
        dropped.append(f"origin {raw.origin!r} is not a city with tickets in the data")
    for field in ("start", "deadline"):
        facts[field] = clock(getattr(raw, field))
        if getattr(raw, field) and not facts[field]:
            dropped.append(f"{field} {getattr(raw, field)!r} is not a clock time")
    budget = raw.budget
    facts["budget"] = budget if budget is not None and MIN_BUDGET <= budget <= MAX_BUDGET else None
    if budget is not None and facts["budget"] is None:
        dropped.append(f"budget {budget} is not a plausible amount in rupiah")
    return facts, dropped


def ask_llm(text: str) -> tuple[RequestFacts | None, int, str]:
    """(facts or None, LLM calls made, problem text)."""
    messages = [{"role": "system", "content": EXTRACT_PROMPT}]
    for user, answer in EXAMPLES:
        messages += [{"role": "user", "content": user}, {"role": "assistant", "content": answer}]
    messages.append({"role": "user", "content": text})
    problem = ""
    for n in range(1, EXTRACT_TRIES + 1):
        try:
            facts, error, _ = llm.ask_json(messages, RequestFacts)
        except Exception as e:                       # Ollama down or model missing: use the patterns
            return None, n - 1, f"LLM not reachable ({type(e).__name__})"
        if facts is not None:
            return facts, n, ""
        problem = error or "invalid reply"
    return None, EXTRACT_TRIES, problem


def read_request(text: str) -> tuple[dict, dict]:
    """The guard facts of a request: (facts, info).

    facts = {origin, start, deadline, budget}
    info  = {source: "llm" | "rules", llm_calls, notes: [...]} — notes go to the trace as [Check].
    """
    rules = facts_from_rules(text)
    raw, calls, problem = ask_llm(text)
    if raw is None:
        return rules, {"source": "rules", "llm_calls": calls,
                       "notes": [f"{problem}: facts read with the fixed patterns"]}
    facts, notes = validate(raw)
    for field in FIELDS:
        if facts[field] is None and rules[field] is not None:
            notes.append(f"{field}: the LLM gave none, the patterns found {rules[field]!r}; using it")
            facts[field] = rules[field]
        elif rules[field] is not None and facts[field] != rules[field]:
            notes.append(f"{field}: LLM {facts[field]!r}, patterns {rules[field]!r}; using the LLM's")
    return facts, {"source": "llm", "llm_calls": calls, "notes": notes}
