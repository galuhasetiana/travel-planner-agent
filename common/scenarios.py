"""
common/scenarios.py — inputs, initial state and scripted user answers per scenario.
Owner: package 2.

Two families:
  P1, P2, P5, P6  progress phase: places named, 08:00, no origin city -> no intercity ticket
  S1 ... S12      final phase (blueprint "Skenario uji"): the user lives in Jakarta, so every plan
                  also needs an intercity ticket; the tour starts when the ticket arrives.

Fields: input, budget, origin, start (wanted tour start, optional), deadline (tour must finish
before this, optional), destinations (what step 3 should end up with), initial_state
({"rooms": {...}, "seats": {...}, "weather": {...}}), user_answers.

user_answers are keyed by STEP number (3, 5, 7), not by question order, so the same
script works for Version A (input()), Version B (chat turns) and Version C (ask_user).

DATA_SOURCE=osm (real road distances) makes the S1 tour about 5 h instead of 7 h, so S9 gets an
earlier deadline there; scripts/check_scenarios.py derives it (07:30 + tour + 45 min, rounded).
"""

import os

DATA_SOURCE = os.getenv("DATA_SOURCE", "sim").strip().lower() or "sim"
S9_DEADLINE = "13:15" if DATA_SOURCE == "osm" else "15:30"

PROGRESS_TEXT = (
    "I want to visit Jalan Braga, Gedung Sate and Farmhouse Lembang. "
    "Starting 08:00. Budget Rp500.000 for transport and accommodation."
)
THREE = "Braga, Gedung Sate, Farmhouse Lembang"
ROOMS_H1_FULL = {"H1": 0, "H2": 3, "H3": 2}


def progress(budget: int, rooms: dict) -> dict:
    """Progress-phase scenario: steps 4-9 only, no ticket (kept so the progress results stay valid)."""
    return {
        "input": PROGRESS_TEXT.replace("Rp500.000", f"Rp{budget:,}".replace(",", ".")),
        "budget": budget, "origin": None, "start": "08:00", "deadline": None,
        "destinations": ["Braga", "Gedung Sate", "Farmhouse Lembang"],
        "initial_state": {"rooms": rooms},
        "user_answers": {3: THREE, 5: "yes", 7: "yes"},
    }


def final(text: str, budget: int, *, start: str | None = "09:00", deadline: str | None = None,
          places: tuple = ("Braga", "Gedung Sate", "Farmhouse Lembang"), rooms: dict | None = None,
          seats: dict | None = None, weather: dict | None = None, answers: dict | None = None) -> dict:
    """Final-phase scenario: from Jakarta, ticket + local transport + hotel."""
    state = {"rooms": rooms or ROOMS_H1_FULL}
    if seats:
        state["seats"] = seats
    if weather:
        state["weather"] = weather
    return {
        "input": text, "budget": budget, "origin": "Jakarta", "start": start, "deadline": deadline,
        "destinations": list(places), "initial_state": state,
        "user_answers": {3: ", ".join(places), 5: "yes", 7: "yes", **(answers or {})},
    }


# One sentence per scenario; the money is always written as "Rp1.000.000".
CULTURE_NATURE = "I live in Jakarta and want a one-day trip in Bandung with culture and nature. "
PLACES_TEXT = "I live in Jakarta and want a one-day trip in Bandung to visit {places}. "

SCENARIOS = {
    "P1": progress(500_000, ROOMS_H1_FULL),
    "P2": progress(200_000, ROOMS_H1_FULL),
    "P5": progress(500_000, {"H1": 2, "H2": 3, "H3": 2}),
    "P6": progress(500_000, {"H1": 0, "H2": 0, "H3": 2}),

    # S1  H1 is full: A books H1 and fails, C moves to H2.
    "S1": final(CULTURE_NATURE + "Start the tour at 09:00. Budget Rp1.000.000.", 1_000_000),
    # S2  the budget is gone after ticket + transport + entry fees: no hotel fits, nothing is booked.
    "S2": final(CULTURE_NATURE + "Start the tour at 09:00. Budget Rp300.000.", 300_000),
    # S4  (optional) after the plan is done the user moves the start time: see tests/test_agentic_loop.py
    # S5  everything is available.
    "S5": final(CULTURE_NATURE + "Start the tour at 09:00. Budget Rp1.000.000.", 1_000_000,
                rooms={"H1": 2, "H2": 3, "H3": 2}),
    # S6  H1 and H2 are full, H3 does not fit the budget: report, do not force it.
    "S6": final(CULTURE_NATURE + "Start the tour at 09:00. Budget Rp600.000.", 600_000,
                rooms={"H1": 0, "H2": 0, "H3": 2}),
    # S7  typing mistakes in the city and the places.
    "S7": final("I live in jakrta and want a one-day trip in Bandung to visit braga, gedung sat and "
                "farm house. Start the tour at 09:00. Budget Rp1.000.000.", 1_000_000,
                answers={3: "braga, gedung sat, farm house"}),
    # S8  a place that is not in the database.
    "S8": final(PLACES_TEXT.format(places="Braga, Gedung Sate and Pantai Pangandaran")
                + "Start the tour at 09:00. Budget Rp1.000.000.", 1_000_000,
                places=("Braga", "Gedung Sate"),
                answers={3: "Braga, Gedung Sate, Pantai Pangandaran"}),
    # S9  the tour must end before the deadline: only T02 (07:30) makes it.
    #     sim: T01 (09:00) ends 16:00, T02 14:30, deadline 15:30.  osm: T01 13:57, T02 12:27, deadline 13:15.
    "S9": final(PLACES_TEXT.format(places="Braga, Gedung Sate and Farmhouse Lembang")
                + f"The tour must finish before {S9_DEADLINE}. Budget Rp1.000.000.", 1_000_000,
                start=None, deadline=S9_DEADLINE),
    # S10 the user rejects the route at step 5 and drops a place.
    "S10": final(CULTURE_NATURE + "Start the tour at 09:00. Budget Rp1.000.000.", 1_000_000,
                 answers={5: ["no, drop Farmhouse", "yes"], 3: [THREE, "Braga, Gedung Sate"]}),
    # S11 the cheapest ticket (T01) is sold out.
    "S11": final(CULTURE_NATURE + "Start the tour at 09:30. Budget Rp1.000.000.", 1_000_000,
                 start="09:30", seats={"T01": 0}),
    # S12 (P1) rain in Lembang: Farmhouse Lembang is outdoor.
    "S12": final(CULTURE_NATURE + "Start the tour at 09:00 on 10 January 2027. Budget Rp1.000.000.", 1_000_000,
                 weather={"Lembang": "rain"}),
}

AFFIRMATIVE = {"yes", "y", "ya", "setuju"}


def is_affirmative(answer: str) -> bool:
    """Single definition of 'the user said yes', used by every version."""
    return answer.strip().lower() in AFFIRMATIVE
