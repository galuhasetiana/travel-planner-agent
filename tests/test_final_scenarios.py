"""Version A on the final scenarios S1-S12 (ticket + local transport + hotel)."""

import pytest

import environment as env
from agent.agent import run
from common import result as result_module
from common import report as report_module


@pytest.fixture(autouse=True)
def outputs_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(result_module, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(report_module, "OUTPUT_DIR", tmp_path)


def kinds(r):
    return [(b["type"], b["id"], b["status"]) for b in r.bookings]


def test_s1_books_ticket_and_local_then_fails_on_full_h1():
    r = run("S1")
    assert kinds(r) == [("intercity", "T01", "confirmed"), ("local", "L01", "confirmed"), ("hotel", "H1", "failed")]
    assert not r.all_booked


def test_s5_everything_available_books_three_items():
    r = run("S5")
    assert kinds(r) == [("intercity", "T01", "confirmed"), ("local", "L01", "confirmed"), ("hotel", "H1", "confirmed")]
    assert r.all_booked and r.within_budget and r.total_cost == 85_000 + 60_000 + 40_000 + 150_000


def test_s2_budget_gone_after_ticket_no_booking():
    r = run("S2")
    assert r.bookings == [] and "Rule 3" in r.final_text


def test_s6_h1_full_stops_without_forcing_h3():
    r = run("S6")
    assert kinds(r)[-1] == ("hotel", "H1", "failed")


def test_s9_deadline_is_not_understood_so_it_is_violated_silently():
    """Version A reads '15:30' as a time, takes the cheapest ticket and finishes at 16:00."""
    r = run("S9")
    assert ("intercity", "T01", "confirmed") in kinds(r)
    assert env.get_route("RT1")["finish"] == "16:00"      # after the 15:30 deadline


def test_s11_sold_out_ticket_stops_the_run():
    r = run("S11")
    assert kinds(r) == [("intercity", "T01", "failed")]


def test_s10_rejected_route_goes_back_to_step_3():
    r = run("S10")
    assert r.chosen_destinations == ["Braga", "Gedung Sate"]
    assert [t["step"] for t in r.user_turns].count(3) == 2


def test_s8_unknown_place_is_ignored():
    assert run("S8").chosen_destinations == ["Braga", "Gedung Sate"]


def test_s7_typos_are_understood():
    r = run("S7")
    assert r.chosen_destinations == ["Braga", "Gedung Sate", "Farmhouse Lembang"]
    assert ("intercity", "T01", "confirmed") in kinds(r)   # "jakrta" was read as Jakarta


def test_report_also_writes_calendar_and_email(tmp_path):
    r = run("S5")
    ics = (tmp_path / "S5_A_1.ics").read_text(encoding="utf-8")
    assert ics.count("BEGIN:VEVENT") == 3                       # ticket, tour, hotel
    assert "DTSTART:20270110T090000" in ics and "Hotel check-in" in ics
    mail = (tmp_path / "S5_A_1_email.txt").read_text(encoding="utf-8")
    assert mail.startswith("To: traveler@example.com") and "[x] hotel" in mail
    assert r.report_file.endswith("S5_A_1_report.md")


def test_calendar_has_only_what_was_booked(tmp_path):
    run("S11")                                                  # the ticket fails: nothing to put in the calendar
    assert "BEGIN:VEVENT" not in (tmp_path / "S11_A_1.ics").read_text(encoding="utf-8")
