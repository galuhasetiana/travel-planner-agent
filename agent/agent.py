"""
agent/agent.py — Version A: classical rule-based agent (no LLM).
Owner: package 1.

Perception is pattern matching (regex + RapidFuzz), decisions are fixed rules,
tools are called in a fixed order, and the agent does not observe again after acting.

Progress target (18 Dec): steps 4–9 of S1 with fixed destinations.
Final target: steps 1–3 (recommendation rule), tickets and local transport.
"""

import argparse
import re

from rapidfuzz import fuzz

import environment as env
from common.scenarios import SCENARIOS, is_affirmative
from common.user import User

TIME_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")
BUDGET_RE = re.compile(r"Rp\s?([\d.,]+)", re.IGNORECASE)
FUZZ_THRESHOLD = 85


def perceive(text: str) -> dict:
    """Step 1 perception: budget, departure time and place names from free text."""
    budget_m = BUDGET_RE.search(text)
    budget = int(re.sub(r"[.,]", "", budget_m.group(1))) if budget_m else None
    rest = BUDGET_RE.sub(" ", text)  # remove the budget so "500.000" is not read as a time
    time_m = TIME_RE.search(rest)
    departure = f"{int(time_m.group(1)):02d}:{time_m.group(2)}" if time_m else None

    lowered = text.lower()
    places = []
    for alias, place in env.LOCATION_ALIASES.items():
        if fuzz.partial_ratio(alias, lowered) >= FUZZ_THRESHOLD and place not in places:
            places.append(place)
    return {"destinations": places, "departure_time": departure, "budget": budget}


def log(trace: list[str], tag: str, msg: str) -> None:
    line = f"[{tag}] {msg}"
    print(line)
    trace.append(line)


def run(scenario: str, interactive: bool = False) -> None:
    env.reset(scenario)
    user = User(None if interactive else scenario)
    trace: list[str] = []
    text = SCENARIOS[scenario]["input"]

    p = perceive(text)
    log(trace, "Perception", str(p))

    # TODO Rule 0: stop if destinations, time or budget are missing
    # TODO Rule 1 (step 4): routes = env.get_routes(...); pick the shortest
    # TODO step 5: user.answer(..., step=5); if not is_affirmative → back to step 3
    # TODO Rule 2/3 (step 6): cheapest hotel within budget (use common.budget.budget_check)
    # TODO step 7: user.answer(..., step=7)
    # TODO Rule 4/5 (step 8): book in fixed order; on failure report and stop
    # TODO step 9: common.report.generate_report(...)
    # TODO save the result with common.result.save(...)
    raise NotImplementedError("package 1")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1")
    ap.add_argument("--interactive", action="store_true")
    args = ap.parse_args()
    run(args.scenario, args.interactive)
