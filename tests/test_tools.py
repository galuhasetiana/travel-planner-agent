"""Version C tools: run_tool never raises, results are short, budget guard helpers."""

import pytest

import common.report as report
import environment as env
from agentic_ai.tools import MAX_ITEMS, check_budget, describe_tools, item_from, run_tool

TRIO = ["Braga", "Gedung Sate", "Farmhouse Lembang"]


@pytest.fixture(autouse=True)
def s1(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "OUTPUT_DIR", tmp_path)
    env.reset("P1")          # H1 full, H2 3 rooms, H3 2 rooms


def test_get_routes_short_and_sorted():
    r = run_tool("get_routes", {"destinations": TRIO, "departure_time": "08:00"})
    assert [i["id"] for i in r["items"]] == ["RT1", "RT3", "RT2"]
    assert set(r["items"][0]) == {"id", "stops", "distance_km", "finish", "transport_cost"}
    assert r["items"][0]["transport_cost"] == 60_000


def test_get_routes_accepts_llm_spelling():
    r = run_tool("get_routes", {"destinations": "Jl. Braga, gedung sat and Farmhouse", "departure_time": "8.00"})
    assert r["items"][0]["id"] == "RT1" and r["items"][0]["finish"] == "15:00"


def test_unknown_place_and_bad_time_are_errors():
    r = run_tool("get_routes", {"destinations": ["Braga", "Pantai Pangandaran"], "departure_time": "08:00"})
    assert "Pantai Pangandaran" in r["error"] and "only ['Braga']" in r["error"]
    assert "08:00" in run_tool("get_routes", {"destinations": TRIO, "departure_time": "pagi"})["error"]


def test_missing_and_extra_args():
    assert "needs ['departure_time']" in run_tool("get_routes", {"destinations": TRIO})["error"]
    r = run_tool("search_accommodations", {"max_price": "Rp440.000", "route_id": "RT1"})
    assert [i["id"] for i in r["items"]] == ["H1", "H2"] and r["ignored_args"] == ["route_id"]
    assert "rooms_available" not in r["items"][0]


def test_search_destinations_capped():
    r = run_tool("search_destinations", {"styles": ["alam", "budaya"]})
    assert r["count"] > MAX_ITEMS and len(r["items"]) == MAX_ITEMS and "note" in r


def test_booking_flow_s1():
    run_tool("get_routes", {"destinations": TRIO, "departure_time": "08:00"})
    failed = run_tool("book_accommodation", {"accommodation_id": "H1", "route_id": "RT1"})
    assert failed == {"status": "failed", "reason": "Lembang Villa is fully booked"}
    ok = run_tool("book_accommodation", {"accommodation_id": "h2", "route_id": "RT1"})
    assert ok["status"] == "confirmed" and ok["booking_id"] == "BK-001"
    assert env.snapshot()["rooms"]["H2"] == 2


def test_bad_booking_ids_do_not_crash():
    assert "unknown accommodation_id" in run_tool("book_accommodation",
                                                  {"accommodation_id": "Dago Hotel", "route_id": "RT1"})["error"]
    assert run_tool("book_accommodation", {"accommodation_id": "H2", "route_id": "RT9"})["status"] == "failed"


def test_controller_unknown_and_final_phase_actions():
    assert "controller" in run_tool("ask_user", {"question": "ok?", "step": 5})["error"]
    assert "unknown action" in run_tool("book_flight", {})["error"]
    assert "intercity" in run_tool("search_transport", {"kind": "plane"})["error"]


def test_generate_report_uses_context(tmp_path):
    run_tool("get_routes", {"destinations": TRIO, "departure_time": "08:00"})
    run_tool("book_accommodation", {"accommodation_id": "H2", "route_id": "RT1"})
    r = run_tool("generate_report", {}, ctx={"scenario": "P1", "budget": 500_000, "run_no": 1, "route_id": "RT1"})
    assert r["total"] == 300_000 and r["items"] == ["[x] hotel: Dago Backpacker (BK-001) — Rp200,000"]
    assert (tmp_path / "P1_C_1_report.md").exists()


def test_item_from_and_check_budget():
    assert item_from("book_accommodation", {"accommodation_id": "h3"}) == ("hotel", "H3")
    assert item_from("book_accommodation", {"accommodation_id": "X"}) is None
    assert "no approved route" in check_budget("book_accommodation", {"accommodation_id": "H2"}, None, 500_000)["error"]
    run_tool("get_routes", {"destinations": TRIO, "departure_time": "08:00"})
    assert check_budget("book_accommodation", {"accommodation_id": "H2"}, "RT1", 500_000)["ok"] is True
    over = check_budget("book_accommodation", {"accommodation_id": "H3"}, "RT1", 500_000)
    assert over["ok"] is False and over["total_after"] == 580_000
    assert check_budget("book_accommodation", {"accommodation_id": "??"}, "RT1", 500_000)["ok"] is False


def test_describe_tools_lists_every_action():
    text = describe_tools()
    for a in ("get_routes", "book_accommodation", "ask_user", "final_answer", "generate_report"):
        assert a + "(" in text


def test_search_destinations_empty_lists_valid_styles():
    """An English style matches nothing; the result must name the real tags so the LLM can retry."""
    r = run_tool("search_destinations", {"styles": ["culture"]})
    assert r["count"] == 0 and "budaya" in r["note"]


def test_get_routes_accepts_destination_ids():
    """The LLM may copy ids (D01) from search_destinations instead of names."""
    r = run_tool("get_routes", {"destinations": ["D01", "D02"], "departure_time": "08:00"})
    assert r["count"] >= 1 and set(r["items"][0]["stops"]) == {"Braga", "Gedung Sate"}
def test_search_transport_via_tools():
    r = run_tool("search_transport", {"kind": "Intercity", "origin": "Jakarta"})
    assert r["items"][0] == {"id": "T01", "mode": "bus ekonomi", "depart": "06:00", "arrive": "09:00", "price": 85_000}
    assert "route_id" in run_tool("search_transport", {"kind": "local"})["error"]
    run_tool("get_routes", {"destinations": TRIO, "departure_time": "08:00"})
    assert run_tool("search_transport", {"kind": "local", "route_id": "RT1"})["items"][0]["price"] == 60_000


def test_book_transport_via_tools_and_budget():
    run_tool("get_routes", {"destinations": TRIO, "departure_time": "09:00"})
    assert "unknown transport_id" in run_tool("book_transport", {"transport_id": "kereta"})["error"]
    assert run_tool("book_transport", {"transport_id": "t01"})["status"] == "confirmed"
    assert item_from("book_transport", {"transport_id": "T02"}) == ("intercity", "T02")
    assert item_from("book_transport", {"transport_id": "l01"}) == ("local", "L01")
    check = check_budget("book_transport", {"transport_id": "L03"}, "RT1", 500_000)
    assert check["ok"] and check["item_cost"] == 105_000 and check["committed"] == 185_000


def test_get_weather_tool_reads_the_scenario():
    env.reset("S12")
    r = run_tool("get_weather", {"date": "2027-01-10", "area": "lembang"})
    assert r["rain"] and "Farmhouse Lembang" in r["outdoor_places"]
    env.reset("S5")
    assert not run_tool("get_weather", {"date": "2027-01-10", "area": "Lembang"})["rain"]
