"""Tickets to Bandung, local transport, entry fees and the budget with them (#9, #27). Owner: package 1."""

from datetime import datetime, timedelta

import pytest

import common.scenarios as scenarios
import environment as env
from common.budget import budget_check, item_cost, trip_total

TRIO = ["Braga", "Gedung Sate", "Farmhouse Lembang"]


@pytest.fixture(autouse=True)
def s1():
    env.reset("P1")
    env.get_routes(TRIO, "08:00")          # RT1 30 km, 7 h


def finish_after(arrive: str, hours: float) -> str:
    return (datetime.strptime(arrive, "%H:%M") + timedelta(hours=hours)).strftime("%H:%M")


# ---- the data keeps the scenarios working ------------------------------------
def test_s9_only_the_0730_ticket_lets_rt1_finish_before_1530():
    rt1 = env.get_route("RT1")
    cheapest = env.search_transport("intercity")[0]
    assert cheapest["id"] == "T01" and cheapest["arrive"] == "09:00"
    assert finish_after(cheapest["arrive"], rt1["duration_h"]) == "16:00"           # A: too late
    on_time = [t["id"] for t in env.search_transport("intercity")
               if finish_after(t["arrive"], rt1["duration_h"]) < "15:30"]
    assert on_time == ["T02"] and finish_after("07:30", rt1["duration_h"]) == "14:30"


def test_s11_next_cheapest_ticket_arrives_late():
    """With T01 sold out, the next cheapest (T04) arrives 10:30: only reading arrival times helps."""
    prices = env.search_transport("intercity")
    assert [t["id"] for t in prices[:2]] == ["T01", "T04"] and prices[1]["arrive"] == "10:30"


def test_s1_budget_still_makes_h1_full_matter():
    """Rp500.000: H1 and H2 fit with the cheapest ticket, H3 does not."""
    env.book_transport("T01")
    assert budget_check("hotel", "H1", "RT1", 500_000)["total_after"] == 335_000
    assert budget_check("hotel", "H2", "RT1", 500_000)["total_after"] == 385_000
    assert budget_check("hotel", "H3", "RT1", 500_000)["ok"] is False


# ---- search ---------------------------------------------------------------------
def test_search_intercity_hides_seats_and_filters_origin():
    found = env.search_transport("intercity", origin=" jakarta ")
    assert len(found) == 5 and "seats_available" not in found[0]
    assert env.search_transport("intercity", origin="Surabaya") == []


def test_search_local_is_priced_per_km_of_the_route():
    assert [(l["id"], l["price"]) for l in env.search_transport("local", route_id="RT1")] == \
        [("L01", 60_000), ("L02", 75_000), ("L03", 105_000)]
    with pytest.raises(ValueError):
        env.search_transport("local")
    with pytest.raises(ValueError):
        env.search_transport("plane")


# ---- booking ---------------------------------------------------------------------
def test_book_ticket_takes_a_seat():
    r = env.book_transport("T02")
    assert r["status"] == "confirmed" and r["booking_id"] == "BK-001" and r["arrive"] == "07:30"
    assert env.snapshot()["seats"]["T02"] == 29


def test_sold_out_ticket_is_recorded_as_failed(monkeypatch):
    s11 = dict(scenarios.SCENARIOS["P1"], initial_state={"rooms": {"H1": 0}, "seats": {"T01": 0}})
    monkeypatch.setitem(scenarios.SCENARIOS, "S11x", s11)
    env.reset("S11x")
    r = env.book_transport("T01")
    assert r["status"] == "failed" and "sold out" in r["reason"]
    assert env.snapshot()["bookings"][0]["status"] == "failed"
    assert env.book_transport("T03")["booking_id"] == "BK-001"        # ids count confirmed only


def test_local_booking_needs_a_route_and_replaces_the_planned_cost():
    assert env.book_transport("L03")["status"] == "failed"              # no route
    env.book_transport("T01")
    before = trip_total("RT1")                                          # 85k + planned 60k + 40k
    env.book_transport("L03", "RT1")                                    # 105k instead of planned 60k
    assert before == 185_000 and trip_total("RT1") == 230_000
    assert env.book_transport("X9")["status"] == "failed"


def test_entry_fees_and_item_costs():
    assert env.get_entry_fees("RT1") == 40_000 and env.get_entry_fees("RT9") == 0
    assert item_cost("intercity", "T02", "RT1") == 150_000
    assert item_cost("local", "L02", "RT1") == 75_000


def test_full_s1_trip_total():
    env.book_transport("T01")
    env.book_transport("L01", "RT1")
    env.book_accommodation("H1", "RT1")                                 # full
    env.book_accommodation("H2", "RT1")
    assert trip_total("RT1") == 385_000                                 # 85k + 60k + 40k + 200k
