"""
environment.py — shared simulated environment for Version A and Version C.
Owner: package 1.  Version B (LLM-only) must NOT import this file.

Progress phase: small hand-written data below.
Final phase: graph and places come from data/ (built once by scripts/build_osm_data.py).
The function signatures (the contract in the blueprint) stay the same in both phases.

All prices, rooms, seats, opening hours and style tags are SIMULATED.
"""

import copy
import itertools
import json
from datetime import datetime, timedelta
from pathlib import Path

import networkx as nx

from common.scenarios import SCENARIOS

DATA_DIR = Path(__file__).parent / "data"

# ---------------------------------------------------------------------------
# 1. Destinations and location graph (SIMULATED until the OSM step, #7-#10)
# ---------------------------------------------------------------------------
# data/destinations.json: names are real places; styles, fees, hours, visit time simulated.
DESTINATIONS: dict = {
    k: v for k, v in json.loads((DATA_DIR / "destinations.json").read_text(encoding="utf-8")).items()
    if not k.startswith("_")
}
NAME_TO_ID = {d["name"]: dest_id for dest_id, d in DESTINATIONS.items()}

# Words the user may type for a place (lower case) -> official name.
LOCATION_ALIASES: dict[str, str] = {}
for _d in DESTINATIONS.values():
    LOCATION_ALIASES[_d["name"].lower()] = _d["name"]
    for _alias in _d["aliases"]:
        LOCATION_ALIASES[_alias] = _d["name"]

# Simulated roads: (a, b, km, travel hours). The first three edges are the numbers of the
# assignment document (RT1 30 km / 7 h, RT3 40 km / 7.5 h, RT2 45 km / 8 h). Every other
# place hangs on the graph without creating a shorter path between those three.
SIM_EDGES = [
    ("Braga", "Gedung Sate", 17.5, 1.5),
    ("Gedung Sate", "Farmhouse Lembang", 12.5, 1.0),
    ("Braga", "Farmhouse Lembang", 27.5, 2.0),
    ("Gedung Sate", "Museum Geologi", 2.0, 0.25),
    ("Gedung Sate", "Saung Angklung Udjo", 8.0, 0.75),
    ("Gedung Sate", "Taman Hutan Raya Djuanda", 10.0, 0.75),
    ("Taman Hutan Raya Djuanda", "Farmhouse Lembang", 9.0, 0.75),
    ("Braga", "Cihampelas Walk", 6.0, 0.5),
    ("Braga", "Trans Studio Bandung", 7.0, 0.5),
    ("Braga", "Kawah Putih", 45.0, 2.5),
    ("Farmhouse Lembang", "Floating Market Lembang", 3.0, 0.25),
    ("Farmhouse Lembang", "Tangkuban Perahu", 10.0, 0.75),
    ("Farmhouse Lembang", "Dusun Bambu", 8.0, 0.5),
    ("Dusun Bambu", "Tangkuban Perahu", 9.0, 0.75),
]
GRAPH = nx.Graph()
for _a, _b, _km, _h in SIM_EDGES:
    GRAPH.add_edge(_a, _b, km=_km, hours=_h)

LOCAL_RATE_PER_KM = 2_000  # base local transport tariff (simulated)

# Names kept from the assignment document for the three orders of the S1 places.
# Any other visiting order gets an id built from the destination ids, e.g. RT-D02-D07.
KNOWN_ROUTE_IDS = {
    ("Braga", "Gedung Sate", "Farmhouse Lembang"): "RT1",
    ("Farmhouse Lembang", "Braga", "Gedung Sate"): "RT2",
    ("Gedung Sate", "Farmhouse Lembang", "Braga"): "RT3",
}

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


def route_travel_hours(stops: list[str]) -> float:
    """Driving time along the same Dijkstra paths (shortest by km)."""
    total = 0.0
    for a, b in zip(stops, stops[1:]):
        path = nx.dijkstra_path(GRAPH, a, b, weight="km")
        total += sum(GRAPH[u][v]["hours"] for u, v in zip(path, path[1:]))
    return total


def _route_id(stops: tuple[str, ...]) -> str:
    return KNOWN_ROUTE_IDS.get(stops) or "RT-" + "-".join(NAME_TO_ID[s] for s in stops)


def get_routes(destinations: list[str], departure_time: str) -> list[dict]:
    """Observe: every visiting order for the destinations, shortest first.

    A reversed order has the same distance and time, so only one of each pair is kept.
    duration = visit time of every stop + driving time. Unknown names give [].
    departure_time: "HH:MM". Also remembers the result so bookings can refer to route_id.
    """
    global LAST_ROUTES
    LAST_ROUTES = {}
    stops_wanted = list(dict.fromkeys(destinations))  # drop duplicates, keep order
    if not stops_wanted or any(name not in NAME_TO_ID for name in stops_wanted):
        return []
    start = datetime.strptime(departure_time, "%H:%M")
    visit_h = sum(DESTINATIONS[NAME_TO_ID[n]]["visit_h"] for n in stops_wanted)

    seen, result = set(), []
    for order in itertools.permutations(stops_wanted):
        if order in seen:
            continue
        seen.update({order, order[::-1]})
        if order[::-1] in KNOWN_ROUTE_IDS:  # keep the orientation named in the document
            order = order[::-1]
        km = route_distance(list(order))
        duration = visit_h + route_travel_hours(list(order))
        result.append({
            "id": _route_id(order),
            "stops": list(order),
            "distance_km": km,
            "duration_h": duration,
            "finish": (start + timedelta(hours=duration)).strftime("%H:%M"),
            "transport_cost": int(km * LOCAL_RATE_PER_KM),
        })
    result.sort(key=lambda x: (x["distance_km"], x["duration_h"], x["id"]))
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
    """Observe: destinations with at least one matching style tag and entry fee <= max_fee.

    Returned in id order; ranking is the caller's decision (Version A: Rule R).
    """
    wanted = {s.lower() for s in styles}
    found = []
    for dest_id, d in DESTINATIONS.items():
        if not wanted & set(d["styles"]):
            continue
        if max_fee is not None and d["entry_fee"] > max_fee:
            continue
        found.append({"id": dest_id, "name": d["name"], "area": d["area"], "styles": d["styles"],
                      "entry_fee": d["entry_fee"], "open": d["open"], "close": d["close"],
                      "visit_h": d["visit_h"], "outdoor": d["outdoor"]})
    return found


def search_transport(kind: str, origin: str | None = None, route_id: str | None = None) -> list[dict]:
    """kind='intercity' (tickets to Bandung) or 'local' (priced per km of route_id). Seats hidden."""
    raise NotImplementedError("final phase — package 1")


def book_transport(transport_id: str) -> dict:
    """Book a ticket or local transport. Returns the item price only, no totals."""
    raise NotImplementedError("final phase — package 1")


def get_entry_fees(route_id: str) -> int:
    """Sum of destination entry fees on a route.

    Still 0: fees are added to the budget together with tickets and local transport (#27),
    so every total in the outputs changes in one step instead of twice.
    """
    return 0


if __name__ == "__main__":
    reset("S1")
    print(search_destinations(["alam", "budaya"], max_fee=500_000))
    print(get_routes(["Gedung Sate", "Museum Geologi"], "08:00"))
    for r in get_routes(["Braga", "Gedung Sate", "Farmhouse Lembang"], "08:00"):
        print(r)
    print(search_accommodations(440_000))
    print(book_accommodation("H1", "RT1"))
    print(book_accommodation("H2", "RT1"))
    print(snapshot())
