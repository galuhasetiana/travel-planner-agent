"""
environment.py — shared simulated environment for Version A and Version C.
Owner: package 1.  Version B (LLM-only) must NOT import this file.

Progress phase: small hand-written data below.
Final phase: graph and places come from data/ (built once by scripts/build_osm_data.py).
The function signatures (the contract in the blueprint) stay the same in both phases.

All prices, rooms, seats, opening hours and style tags are SIMULATED.
"""

import copy
from datetime import datetime, timedelta

import networkx as nx

from common.scenarios import SCENARIOS

# ---------------------------------------------------------------------------
# 1. Location graph (progress phase: simulated km, chosen to match the report)
# ---------------------------------------------------------------------------
GRAPH = nx.Graph()
GRAPH.add_edge("Braga", "Gedung Sate", km=17.5)
GRAPH.add_edge("Gedung Sate", "Farmhouse Lembang", km=12.5)
GRAPH.add_edge("Braga", "Farmhouse Lembang", km=27.5)

LOCATION_ALIASES = {
    "braga": "Braga",
    "jalan braga": "Braga",
    "jl braga": "Braga",
    "gedung sate": "Gedung Sate",
    "farmhouse": "Farmhouse Lembang",
    "farm house": "Farmhouse Lembang",
    "farmhouse lembang": "Farmhouse Lembang",
}

LOCAL_RATE_PER_KM = 2_000  # base local transport tariff (simulated)

# Progress phase: three fixed visiting orders.
ROUTES = [
    {"id": "RT1", "stops": ["Braga", "Gedung Sate", "Farmhouse Lembang"], "duration_h": 7.0},
    {"id": "RT2", "stops": ["Farmhouse Lembang", "Braga", "Gedung Sate"], "duration_h": 8.0},
    {"id": "RT3", "stops": ["Gedung Sate", "Farmhouse Lembang", "Braga"], "duration_h": 7.5},
]

# ---------------------------------------------------------------------------
# 2. Accommodations (progress phase: fictional hotels; final: data/hotels.json)
# ---------------------------------------------------------------------------
_BASE_ACCOMMODATIONS = {
    "H1": {"name": "Lembang Villa", "price": 150_000, "rooms_available": 0},
    "H2": {"name": "Dago Backpacker", "price": 200_000, "rooms_available": 3},
    "H3": {"name": "Braga Heritage", "price": 480_000, "rooms_available": 2},
}

# State that actions change. Always initialise through reset().
ACCOMMODATIONS: dict = {}
BOOKINGS: list = []
LAST_ROUTES: dict = {}


def reset(scenario: str = "S1") -> None:
    """Restore the initial state of a scenario. Call at the start of every run."""
    global ACCOMMODATIONS, BOOKINGS, LAST_ROUTES
    ACCOMMODATIONS = copy.deepcopy(_BASE_ACCOMMODATIONS)
    rooms = SCENARIOS[scenario].get("initial_state", {}).get("rooms", {})
    for acc_id, n in rooms.items():
        ACCOMMODATIONS[acc_id]["rooms_available"] = n
    BOOKINGS = []
    LAST_ROUTES = {}


def snapshot() -> dict:
    """Current state: rooms (and seats in the final phase) + bookings."""
    return {
        "rooms": {k: v["rooms_available"] for k, v in ACCOMMODATIONS.items()},
        "seats": {},  # final phase: transport seats
        "bookings": copy.deepcopy(BOOKINGS),
    }


# ---------------------------------------------------------------------------
# 3. Tools
# ---------------------------------------------------------------------------
def route_distance(stops: list[str]) -> float:
    """Sum of Dijkstra shortest-path distances between consecutive stops."""
    return sum(
        nx.dijkstra_path_length(GRAPH, a, b, weight="km")
        for a, b in zip(stops, stops[1:])
    )


def get_routes(destinations: list[str], departure_time: str) -> list[dict]:
    """Observe: every available visiting order for the destinations, shortest first.

    departure_time: "HH:MM". Also remembers the result so bookings can refer to route_id.
    """
    global LAST_ROUTES
    start = datetime.strptime(departure_time, "%H:%M")
    wanted = set(destinations)
    result = []
    for r in ROUTES:
        if set(r["stops"]) != wanted:
            continue
        km = route_distance(r["stops"])
        result.append({
            "id": r["id"],
            "stops": r["stops"],
            "distance_km": km,
            "duration_h": r["duration_h"],
            "finish": (start + timedelta(hours=r["duration_h"])).strftime("%H:%M"),
            "transport_cost": int(km * LOCAL_RATE_PER_KM),
        })
    result.sort(key=lambda x: x["distance_km"])
    LAST_ROUTES = {r["id"]: r for r in result}
    return result


def get_route(route_id: str) -> dict | None:
    """Route from the last get_routes call (used by booking and budget_check)."""
    return LAST_ROUTES.get(route_id)


def search_accommodations(max_price: int | None = None) -> list[dict]:
    """Observe: id, name and price only. rooms_available is deliberately hidden."""
    result = [
        {"id": acc_id, "name": a["name"], "price": a["price"]}
        for acc_id, a in ACCOMMODATIONS.items()
        if max_price is None or a["price"] <= max_price
    ]
    return sorted(result, key=lambda x: x["price"])


def book_accommodation(accommodation_id: str, route_id: str) -> dict:
    """Act: book one room. Check-in = finish time of the route. Returns the item price only."""
    route = get_route(route_id)
    if route is None:
        return {"status": "failed", "reason": f"unknown route {route_id}; call get_routes first"}
    acc = ACCOMMODATIONS.get(accommodation_id)
    if acc is None:
        return {"status": "failed", "reason": f"unknown accommodation {accommodation_id}"}
    if acc["rooms_available"] <= 0:
        reason = f"{acc['name']} is fully booked"
        # Failed attempts are recorded too, so the report can show them.
        # Totals only count status == "confirmed" (common/budget.py).
        BOOKINGS.append({"booking_id": None, "type": "hotel", "item_id": accommodation_id,
                         "name": acc["name"], "price": acc["price"], "route_id": route_id,
                         "status": "failed", "reason": reason})
        return {"status": "failed", "reason": reason}

    acc["rooms_available"] -= 1
    confirmed = sum(1 for b in BOOKINGS if b["status"] == "confirmed")
    booking = {
        "booking_id": f"BK-{confirmed + 1:03d}",
        "type": "hotel",
        "item_id": accommodation_id,
        "name": acc["name"],
        "price": acc["price"],
        "route_id": route_id,
        "checkin": route["finish"],
        "status": "confirmed",
    }
    BOOKINGS.append(booking)
    return {"status": "confirmed", **{k: v for k, v in booking.items() if k != "status"}}


# ---------------------------------------------------------------------------
# 4. Final-phase tools (same contract; implement after the progress demo)
# ---------------------------------------------------------------------------
def search_destinations(styles: list[str], max_fee: int | None = None) -> list[dict]:
    """Destinations with at least one matching style tag (data/destinations.json)."""
    raise NotImplementedError("final phase — package 1")


def search_transport(kind: str, origin: str | None = None, route_id: str | None = None) -> list[dict]:
    """kind='intercity' (tickets to Bandung) or 'local' (priced per km of route_id). Seats hidden."""
    raise NotImplementedError("final phase — package 1")


def book_transport(transport_id: str) -> dict:
    """Book a ticket or local transport. Returns the item price only, no totals."""
    raise NotImplementedError("final phase — package 1")


def get_entry_fees(route_id: str) -> int:
    """Sum of destination entry fees on a route. Progress phase: no fee data yet → 0."""
    return 0


if __name__ == "__main__":
    reset("S1")
    for r in get_routes(["Braga", "Gedung Sate", "Farmhouse Lembang"], "08:00"):
        print(r)
    print(search_accommodations(440_000))
    print(book_accommodation("H1", "RT1"))
    print(book_accommodation("H2", "RT1"))
    print(snapshot())
