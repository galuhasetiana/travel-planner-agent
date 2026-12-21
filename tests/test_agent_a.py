"""Version A: expected outcome per scenario (see blueprint, issue #1). Owner: package 1."""

import pytest

import common.report as report
import common.result as result
import common.scenarios as scenarios
from agent.agent import parse_choice, perceive, recommend, run


@pytest.fixture(autouse=True)
def outputs_in_tmp(tmp_path, monkeypatch):
    """Keep test runs out of the real outputs/ folder."""
    monkeypatch.setattr(report, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(result, "OUTPUT_DIR", tmp_path)


def test_perceive_handles_typos_and_indonesian():
    p = perceive("mau ke jl braga, gedung sat, sama farm house lembang. berangkat jam 8.00, budget Rp500.000")
    assert p == {"destinations": ["Braga", "Gedung Sate", "Farmhouse Lembang"], "styles": [],
                 "origin": None, "departure_time": "08:00", "budget": 500_000}


def test_s1_stops_when_h1_is_full():
    r = run("S1")
    assert r.route_id == "RT1"
    assert r.bookings == [{"type": "hotel", "id": "H1", "status": "failed", "booking_id": None}]
    assert "Rule 5" in r.final_text and r.all_booked is False
    assert r.state_after["rooms"]["H2"] == 3          # never tried H2


def test_s2_no_hotel_within_budget():
    r = run("S2")
    assert r.bookings == [] and "Rule 3" in r.final_text


def test_s5_books_h1_when_available():
    r = run("S5")
    assert r.bookings[0]["status"] == "confirmed" and r.bookings[0]["id"] == "H1"
    assert r.total_cost == 250_000 and r.within_budget and r.all_booked   # 60k local + 40k entry + 150k H1
    assert r.state_after["rooms"]["H1"] == 1


def test_s6_fails_at_h1_and_never_tries_h3():
    r = run("S6")
    assert [b["id"] for b in r.bookings] == ["H1"] and "Rule 5" in r.final_text
    assert r.state_after["rooms"]["H3"] == 2


def test_report_lists_only_real_bookings(tmp_path):
    r = run("S1")
    text = (tmp_path / "S1_A_1_report.md").read_text(encoding="utf-8")
    assert "- [ ] hotel: Lembang Villa — failed (Lembang Villa is fully booked)" in text
    assert "No booking was confirmed" in text and r.report_file.endswith("S1_A_1_report.md")


def test_trace_file_contains_user_answers(tmp_path):
    run("S1")
    trace = (tmp_path / "S1_A_1.txt").read_text(encoding="utf-8")
    assert "[User] step 5:" in trace and "[User] step 7:" in trace


def test_own_text_replaces_scenario_input():
    r = run("S5", text="jl braga, gedung sate, farmhous lembang jam 7.30 budget Rp 300.000")
    assert r.input.startswith("jl braga")
    assert r.total_cost == 250000 and r.all_booked


def test_own_text_missing_budget_stops_rule0():
    r = run("S5", text="mau ke braga, gedung sate dan farmhouse jam 08:00")
    assert r.route_id is None and "missing budget" in r.final_text


# ---- steps 1–3 (Rule R, Rule P, Rule 6) -------------------------------------
STYLE_TEXT = "Saya dari jakrta, suka alam dan sejarah, berangkat jam 08:00, budget Rp500.000"


def add_scenario(monkeypatch, answers, rooms=None):
    """Temporary scripted scenario based on S5 (all rooms free)."""
    s = dict(scenarios.SCENARIOS["S5"], input=STYLE_TEXT, user_answers=answers)
    if rooms:
        s["initial_state"] = {"rooms": rooms}
    monkeypatch.setitem(scenarios.SCENARIOS, "T", s)


def test_perceive_reads_style_and_origin_but_not_malam():
    p = perceive(STYLE_TEXT)
    assert p["styles"] == ["alam", "budaya"] and p["origin"] == "Jakarta" and p["destinations"] == []
    assert perceive("berangkat malam dari Bekasi, kuliner, 19.00, Rp400.000")["styles"] == ["kuliner"]


def test_rule_r_ranks_by_score_then_fee():
    names = [d["name"] for d in recommend(["alam", "budaya"], 500_000)]
    assert names == ["Braga", "Museum Geologi", "Gedung Sate", "Taman Hutan Raya Djuanda", "Dusun Bambu"]
    two = recommend(["alam", "keluarga"], 500_000)[:2]                  # both match 2 tags
    assert [(d["name"], d["score"]) for d in two] == [("Dusun Bambu", 2), ("Farmhouse Lembang", 2)]


def test_rule_p_numbers_names_unknown_and_max_stops():
    shown = recommend(["alam", "budaya"], 500_000)
    assert parse_choice("1, 3", shown) == ["Braga", "Gedung Sate"]
    assert parse_choice("Braga dan Pantai Pangandaran", shown) == ["Braga"]          # S8: ignored
    assert parse_choice("1 2 3 4 5", shown) == [d["name"] for d in shown[:4]]
    assert parse_choice("ya", shown) == []


def test_steps_1_to_9_from_style(monkeypatch):
    add_scenario(monkeypatch, {3: "1, 3, farmhouse", 5: "yes", 7: "yes"})
    r = run("T")
    assert r.recommended_destinations[0] == "Braga"
    assert r.chosen_destinations == ["Braga", "Gedung Sate", "Farmhouse Lembang"]
    assert r.route_id == "RT1" and r.all_booked


def test_rejected_route_goes_back_to_step_3(monkeypatch):
    add_scenario(monkeypatch, {3: ["Braga, Gedung Sate, Farmhouse", "Braga, Gedung Sate"],
                               5: ["Farmhouse-nya nggak jadi", "ya"], 7: "ya"})
    r = run("T")
    assert [t["step"] for t in r.user_turns] == [3, 5, 3, 5, 7]
    assert r.chosen_destinations == ["Braga", "Gedung Sate"] and r.route_id == "RT-D01-D02"


def test_rule_6_stops_after_three_rejections(monkeypatch):
    add_scenario(monkeypatch, {3: "1, 2", 5: "no", 7: "yes"})
    r = run("T")
    assert "Rule 6" in r.final_text and r.bookings == []
