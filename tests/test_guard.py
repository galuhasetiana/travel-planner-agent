"""S3 — the budget guard refuses a booking that would exceed the budget. Owner: package 3."""

import environment as env
from common.budget import budget_check


def setup_s1_route():
    env.reset("S1")
    env.get_routes(["Braga", "Gedung Sate", "Farmhouse Lembang"], "08:00")  # RT1: Rp60.000 + Rp40.000 entry fees


def test_hotel_within_budget_passes():
    setup_s1_route()
    check = budget_check("hotel", "H2", "RT1", 500_000)   # 60.000 + 40.000 + 200.000
    assert check["ok"] and check["total_after"] == 300_000


def test_hotel_over_budget_is_refused():
    setup_s1_route()
    check = budget_check("hotel", "H3", "RT1", 500_000)   # 60.000 + 40.000 + 480.000 = 580.000
    assert not check["ok"] and check["total_after"] == 580_000


def test_confirmed_bookings_count_towards_total():
    setup_s1_route()
    env.book_accommodation("H2", "RT1")
    check = budget_check("hotel", "H2", "RT1", 500_000)   # 60.000 + 40.000 + 200.000 + 200.000
    assert check["committed"] == 300_000 and check["ok"] is True
