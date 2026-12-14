"""Version A: expected outcome per scenario (see blueprint, issue #1). Owner: package 1."""

import pytest

import common.report as report
import common.result as result
from agent.agent import perceive, run


@pytest.fixture(autouse=True)
def outputs_in_tmp(tmp_path, monkeypatch):
    """Keep test runs out of the real outputs/ folder."""
    monkeypatch.setattr(report, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(result, "OUTPUT_DIR", tmp_path)


def test_perceive_handles_typos_and_indonesian():
    p = perceive("mau ke jl braga, gedung sat, sama farm house lembang. berangkat jam 8.00, budget Rp500.000")
    assert p == {"destinations": ["Braga", "Gedung Sate", "Farmhouse Lembang"],
                 "departure_time": "08:00", "budget": 500_000}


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
    assert r.total_cost == 210_000 and r.within_budget and r.all_booked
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
    assert r.total_cost == 210000 and r.all_booked


def test_own_text_missing_budget_stops_rule0():
    r = run("S5", text="mau ke braga, gedung sate dan farmhouse jam 08:00")
    assert r.route_id is None and "missing budget" in r.final_text
