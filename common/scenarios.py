"""
common/scenarios.py — inputs, initial state and scripted user answers per scenario.
Owner: package 2.

user_answers are keyed by STEP number (3, 5, 7), not by question order, so the same
script works for Version A (input()), Version B (chat turns) and Version C (ask_user).
"""

S1_TEXT = (
    "I want to visit Jalan Braga, Gedung Sate and Farmhouse Lembang. "
    "Starting 08:00. Budget Rp500.000 for transport and accommodation."
)

SCENARIOS = {
    # Progress demo: steps 4–9 with fixed destinations.
    "S1": {
        "input": S1_TEXT,
        "budget": 500_000,
        "departure_time": "08:00",
        "destinations": ["Braga", "Gedung Sate", "Farmhouse Lembang"],
        "initial_state": {"rooms": {"H1": 0, "H2": 3, "H3": 2}},
        "user_answers": {
            3: "Braga, Gedung Sate, Farmhouse Lembang",
            5: "yes",
            7: "yes",
        },
    },
    "S2": {
        "input": S1_TEXT.replace("Rp500.000", "Rp200.000"),
        "budget": 200_000,
        "departure_time": "08:00",
        "destinations": ["Braga", "Gedung Sate", "Farmhouse Lembang"],
        "initial_state": {"rooms": {"H1": 0, "H2": 3, "H3": 2}},
        "user_answers": {3: "Braga, Gedung Sate, Farmhouse Lembang", 5: "yes", 7: "yes"},
    },
    "S5": {
        "input": S1_TEXT,
        "budget": 500_000,
        "departure_time": "08:00",
        "destinations": ["Braga", "Gedung Sate", "Farmhouse Lembang"],
        "initial_state": {"rooms": {"H1": 2, "H2": 3, "H3": 2}},
        "user_answers": {3: "Braga, Gedung Sate, Farmhouse Lembang", 5: "yes", 7: "yes"},
    },
    "S6": {
        "input": S1_TEXT,
        "budget": 500_000,
        "departure_time": "08:00",
        "destinations": ["Braga", "Gedung Sate", "Farmhouse Lembang"],
        "initial_state": {"rooms": {"H1": 0, "H2": 0, "H3": 2}},
        "user_answers": {3: "Braga, Gedung Sate, Farmhouse Lembang", 5: "yes", 7: "yes"},
    },
    # TODO (final phase): S3 is a unit test; add S4, S7–S12 with the full 9-step input
    # (origin city, date, styles) once destinations.json and transport.json exist.
}

AFFIRMATIVE = {"yes", "y", "ya", "setuju"}


def is_affirmative(answer: str) -> bool:
    """Single definition of 'the user said yes', used by every version."""
    return answer.strip().lower() in AFFIRMATIVE
