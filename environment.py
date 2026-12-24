"""
environment.py — shared simulated environment for Version A and Version C.
Owner: package 1.  Version B (LLM-only) must NOT import this file.

Data: data/destinations.json, data/hotels.json, data/transport.json (simulated).
Road graph, chosen by the environment variable DATA_SOURCE:
  sim (default)  the hand-made graph SIM_EDGES below (numbers of the assignment document)
  osm            road distances and travel times from OpenStreetMap, read from
                 data/osm/matrix.json (built once by scripts/build_osm_data.py); places outside
                 the downloaded area are not available in this mode
The function signatures (the contract in the blueprint) are the same in both modes.

All prices, rooms, seats, opening hours and style tags are SIMULATED.
"""

import copy
import itertools
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import networkx as nx

from common.scenarios import SCENARIOS

DATA_DIR = Path(__file__).parent / "data"
DATA_SOURCE = os.getenv("DATA_SOURCE", "sim").strip().lower() or "sim"
OSM_MATRIX = Path(os.getenv("OSM_MATRIX", str(DATA_DIR / "osm" / "matrix.json")))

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

OSM_OUTSIDE: list[str] = []   # osm mode: destinations outside the downloaded map area


def _osm_graph() -> tuple[nx.Graph, list[str]]:
    """One edge per pair of destinations: the shortest road between them (see the matrix file)."""
    if not OSM_MATRIX.exists():
        raise FileNotFoundError(f"DATA_SOURCE=osm but {OSM_MATRIX} is missing: run python scripts/build_osm_data.py")
    matrix = json.loads(OSM_MATRIX.read_text(encoding="utf-8"))
    graph = nx.Graph()
    for name, place in matrix["places"].items():
        if name in NAME_TO_ID:
            graph.add_node(name)
            DESTINATIONS[NAME_TO_ID[name]]["lat"] = place["lat"]
            DESTINATIONS[NAME_TO_ID[name]]["lon"] = place["lon"]
    for pair in matrix["pairs"]:
        if pair["a"] in graph and pair["b"] in graph:
            graph.add_edge(pair["a"], pair["b"], km=pair["km"], hours=pair["hours"])
    return graph, list(matrix.get("outside", []))


if DATA_SOURCE == "osm":
    GRAPH, OSM_OUTSIDE = _osm_graph()
    KNOWN_ROUTE_IDS = {}          # RT1-RT3 are the document's numbers: sim mode only
elif DATA_SOURCE != "sim":
    raise ValueError(f'DATA_SOURCE must be "sim" or "osm", got {DATA_SOURCE!r}')


def is_available(name: str) -> bool:
    """True if routes can be planned to this destination in the current DATA_SOURCE."""
    return name in GRAPH

# ---------------------------------------------------------------------------
# 2. Hotels and transport (data/hotels.json, data/transport.json — simulated)
# ---------------------------------------------------------------------------
def _load(name: str) -> dict:
    data = json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


_BASE_ACCOMMODATIONS: dict = _load("hotels.json")
_TRANSPORT = _load("transport.json")
_BASE_INTERCITY: dict = _TRANSPORT["intercity"]   # tickets to Bandung, with seats_available
LOCAL: dict = _TRANSPORT["local"]                # transport during the tour, priced per km

# State that actions change. Always initialise through reset().
ACCOMMODATIONS: dict = {}
INTERCITY: dict = {}
BOOKINGS: list = []
LAST_ROUTES: dict = {}
WEATHER: dict = {}   # area -> "rain" / "sunny", from the scenario (S12); an area not listed is sunny


def reset(scenario: str = "S1") -> None:
    """Restore the initial state of a scenario. Call at the start of every run.

    SCENARIOS[s]["initial_state"] may override "rooms" (hotel id -> rooms) and
    "seats" (ticket id -> seats), e.g. S11: {"seats": {"T01": 0}}.
    """
    global ACCOMMODATIONS, INTERCITY, BOOKINGS, LAST_ROUTES, WEATHER
    ACCOMMODATIONS = copy.deepcopy(_BASE_ACCOMMODATIONS)
    INTERCITY = copy.deepcopy(_BASE_INTERCITY)
    state = SCENARIOS[scenario].get("initial_state", {})
    for acc_id, n in state.get("rooms", {}).items():
        ACCOMMODATIONS[acc_id]["rooms_available"] = n
    for ticket_id, n in state.get("seats", {}).items():
        INTERCITY[ticket_id]["seats_available"] = n
    WEATHER = dict(state.get("weather", {}))
    BOOKINGS = []
    LAST_ROUTES = {}


def snapshot() -> dict:
    """Current state: rooms, ticket seats and every booking attempt."""
    return {
        "rooms": {k: v["rooms_available"] for k, v in ACCOMMODATIONS.items()},
        "seats": {k: v["seats_available"] for k, v in INTERCITY.items()},
        "bookings": copy.deepcopy(BOOKINGS),
    }


def _next_booking_id() -> str:
    """Booking ids count confirmed bookings only: BK-001, BK-002, ..."""
    confirmed = sum(1 for b in BOOKINGS if b["status"] == "confirmed")
    return f"BK-{confirmed + 1:03d}"


def _failed(item_type: str, item_id: str, name: str, price: int, route_id: str | None, reason: str) -> dict:
    """Record a failed attempt (the report shows it; totals only count confirmed ones)."""
    BOOKINGS.append({"booking_id": None, "type": item_type, "item_id": item_id, "name": name,
                     "price": price, "route_id": route_id, "status": "failed", "reason": reason})
    return {"status": "failed", "reason": reason}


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
    if not stops_wanted or any(name not in NAME_TO_ID or not is_available(name) for name in stops_wanted):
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
        return _failed("hotel", accommodation_id, acc["name"], acc["price"], route_id,
                       f"{acc['name']} is fully booked")

    acc["rooms_available"] -= 1
    booking = {
        "booking_id": _next_booking_id(),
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
# 4. Destinations, transport, entry fees
# ---------------------------------------------------------------------------
def search_destinations(styles: list[str], max_fee: int | None = None) -> list[dict]:
    """Observe: destinations with at least one matching style tag and entry fee <= max_fee.

    Returned in id order; ranking is the caller's decision (Version A: Rule R).
    """
    wanted = {s.lower() for s in styles}
    found = []
    for dest_id, d in DESTINATIONS.items():
        if not wanted & set(d["styles"]) or not is_available(d["name"]):
            continue
        if max_fee is not None and d["entry_fee"] > max_fee:
            continue
        found.append({"id": dest_id, "name": d["name"], "area": d["area"], "styles": d["styles"],
                      "entry_fee": d["entry_fee"], "open": d["open"], "close": d["close"],
                      "visit_h": d["visit_h"], "outdoor": d["outdoor"]})
    return found


def ticket_name(ticket_id: str) -> str:
    t = INTERCITY[ticket_id]
    return f"{t['mode']} {t['origin']} {t['depart']}–{t['arrive']}"


def local_price(local_id: str, route_id: str) -> int:
    """Local transport for a whole route: price_per_km × route distance."""
    route = get_route(route_id)
    if route is None:
        raise ValueError("local transport needs the route_id of a route from get_routes")
    return int(LOCAL[local_id]["price_per_km"] * route["distance_km"])


def search_transport(kind: str, origin: str | None = None, route_id: str | None = None) -> list[dict]:
    """Observe: kind="intercity" → tickets to Bandung (cheapest first; seats hidden),
    optionally only from `origin`. kind="local" → transport during the tour, priced for route_id.
    """
    if kind == "intercity":
        found = [{"id": t_id, "mode": t["mode"], "origin": t["origin"], "depart": t["depart"],
                  "arrive": t["arrive"], "price": t["price"]}
                 for t_id, t in INTERCITY.items()
                 if origin is None or t["origin"].lower() == origin.strip().lower()]
        return sorted(found, key=lambda t: (t["price"], t["arrive"], t["id"]))
    if kind == "local":
        route = get_route(route_id) if route_id else None
        if route is None:
            raise ValueError("local transport needs the route_id of a route from get_routes")
        found = [{"id": l_id, "mode": l["mode"], "price_per_km": l["price_per_km"],
                  "distance_km": route["distance_km"], "price": local_price(l_id, route_id)}
                 for l_id, l in LOCAL.items()]
        return sorted(found, key=lambda l: (l["price"], l["id"]))
    raise ValueError(f'kind must be "intercity" or "local", got {kind!r}')


def book_transport(transport_id: str, route_id: str | None = None) -> dict:
    """Act: book a ticket to Bandung (T..) or local transport for a route (L.., needs route_id).

    Returns the item price only, no totals. A sold-out ticket is recorded as a failed attempt.
    """
    if transport_id in INTERCITY:
        t = INTERCITY[transport_id]
        name = ticket_name(transport_id)
        if t["seats_available"] <= 0:
            return _failed("intercity", transport_id, name, t["price"], route_id, f"{name} is sold out")
        t["seats_available"] -= 1
        booking = {"booking_id": _next_booking_id(), "type": "intercity", "item_id": transport_id,
                   "name": name, "price": t["price"], "route_id": route_id,
                   "depart": t["depart"], "arrive": t["arrive"], "status": "confirmed"}
    elif transport_id in LOCAL:
        if get_route(route_id) is None:
            return {"status": "failed", "reason": f"unknown route {route_id}; local transport needs a route from get_routes"}
        route = get_route(route_id)
        booking = {"booking_id": _next_booking_id(), "type": "local", "item_id": transport_id,
                   "name": LOCAL[transport_id]["mode"], "price": local_price(transport_id, route_id),
                   "route_id": route_id, "distance_km": route["distance_km"], "status": "confirmed"}
    else:
        return {"status": "failed", "reason": f"unknown transport {transport_id}"}
    BOOKINGS.append(booking)
    return {"status": "confirmed", **{k: v for k, v in booking.items() if k != "status"}}


def get_weather(date: str, area: str) -> dict:
    """Observe (P1): simulated forecast for an area on a date. The scenario decides, the date is echoed.

    The contract says (date, lat, lon); our destinations have no coordinates before the OSM step,
    so the area name ("Lembang") is the key. Outdoor places are marked in destinations.json.
    """
    forecast = WEATHER.get(area, "sunny")
    return {"date": date, "area": area, "forecast": forecast, "rain": forecast == "rain",
            "outdoor_places": [d["name"] for d in DESTINATIONS.values() if d["area"] == area and d["outdoor"]]}


def get_entry_fees(route_id: str) -> int:
    """Sum of the destination entry fees on a route (0 for an unknown route)."""
    route = get_route(route_id)
    if route is None:
        return 0
    return sum(DESTINATIONS[NAME_TO_ID[name]]["entry_fee"] for name in route["stops"])


if __name__ == "__main__":
    reset("S1")
    print(search_destinations(["alam", "budaya"], max_fee=500_000))
    print(get_routes(["Gedung Sate", "Museum Geologi"], "08:00"))
    for r in get_routes(["Braga", "Gedung Sate", "Farmhouse Lembang"], "08:00"):
        print(r)
    print(search_accommodations(440_000))
    print(search_transport("intercity", "Jakarta"))
    print(search_transport("local", route_id="RT1"))
    print(book_transport("T01"), book_transport("L01", "RT1"))
    print(book_accommodation("H1", "RT1"))
    print(book_accommodation("H2", "RT1"))
    print("entry fees RT1:", get_entry_fees("RT1"))
    print(snapshot())
