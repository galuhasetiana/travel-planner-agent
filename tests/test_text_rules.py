"""Fixed patterns for budget and time (common/text_rules.py): Version A's perception and C's fallback."""

import pytest

from agent.agent import perceive
from common.scenarios import SCENARIOS
from common.text_rules import find_budget, find_times, start_and_deadline


@pytest.mark.parametrize("text, amount", [
    ("Budget Rp1.000.000.", 1_000_000), ("Rp 800.000", 800_000), ("Rp1,5 juta", 1_500_000),
    ("budget 1 juta", 1_000_000), ("1.5jt aja", 1_500_000), ("dana 700rb", 700_000),
    ("800 ribu", 800_000), ("750k", 750_000), ("1 million rupiah", 1_000_000),
])
def test_budget_wordings(text, amount):
    assert find_budget(text)[0] == amount


def test_no_budget_and_no_false_money():
    assert find_budget("berangkat jam 9 ke Lembang")[0] is None
    assert find_budget("Rp800.000 ke Lembang")[0] == 800_000          # "k" of "ke" is not a unit


@pytest.mark.parametrize("text, start", [
    ("Start the tour at 09:00.", "09:00"), ("mulai 9.30", "09:30"), ("berangkat jam 9", "09:00"),
    ("jam setengah 9", "08:30"), ("jam 2 siang", "14:00"), ("pukul 8.30", "08:30"),
    ("jam 8 lewat 15", "08:15"), ("9 pagi", "09:00"), ("9am", "09:00"), ("3 pm", "15:00"),
])
def test_time_wordings(text, start):
    assert start_and_deadline(text) == (start, None)


def test_deadlines_are_told_apart_from_the_start():
    assert start_and_deadline("The tour must finish before 15:30.") == (None, "15:30")
    assert start_and_deadline("harus selesai sebelum jam 4 sore") == (None, "16:00")
    assert start_and_deadline("mulai 09:00, pulang paling lambat 17:00") == ("09:00", "17:00")


def test_money_is_not_read_as_a_time_and_words_are_not_times():
    assert find_times("Budget Rp1.000.000, 1.5jt") == []
    assert find_times("7 amazing places, a weekend trip") == []


def test_what_rules_cannot_read():
    """The limit of rules (for the report): wordings nobody wrote a pattern for."""
    assert start_and_deadline("berangkat habis subuh")[0] is None
    assert find_budget("2 juta 500 ribu")[0] == 2_000_000          # only the first amount


def test_version_a_reads_everyday_wording():
    p = perceive("dari Jakarta, suka alam, jam setengah 9, dana 700rb")
    assert (p["origin"], p["styles"], p["departure_time"], p["budget"]) == ("Jakarta", ["alam"], "08:30", 700_000)


def test_version_a_perception_of_the_scenarios_is_unchanged():
    """The scenario sentences use Rp... and HH:MM; the old patterns read them like this."""
    expected = {"S1": ("09:00", 1_000_000), "S2": ("09:00", 300_000), "S9": ("15:30", 1_000_000),
                "S11": ("09:30", 1_000_000), "S12": ("09:00", 1_000_000), "P2": ("08:00", 200_000)}
    for s, (time, budget) in expected.items():
        p = perceive(SCENARIOS[s]["input"])
        assert (p["departure_time"], p["budget"]) == (time, budget), s
