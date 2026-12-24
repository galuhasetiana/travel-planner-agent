"""
scripts/build_osm_data.py — build the road distances between the destinations from OpenStreetMap.
Owner: package 1.  Run ONCE on a laptop with internet:

    pip install osmnx
    python scripts/build_osm_data.py

Writes (commit both):
    data/osm/places.json   coordinates of each destination (geocoded once, editable by hand)
    data/osm/matrix.json   road distance (km) and travel time (h) for every pair of destinations
Keeps on the laptop only (in .gitignore):
    data/osm/bandung_drive.graphml   the downloaded road network

Re-running is cheap: places already in places.json are not geocoded again and the saved
.graphml is reused (--refresh downloads it again). The environment reads matrix.json when
DATA_SOURCE=osm, so nobody else needs osmnx.

Usage policies: Nominatim (geocoding) allows at most 1 request per second with an identifying
User-Agent; Overpass (the road download) is used once. Data © OpenStreetMap contributors, ODbL.
"""

import argparse
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OSM_DIR = ROOT / "data" / "osm"
PLACES_FILE = OSM_DIR / "places.json"
MATRIX_FILE = OSM_DIR / "matrix.json"
GRAPH_FILE = OSM_DIR / "bandung_drive.graphml"

TRAFFIC_FACTOR = 1.5     # OSM speeds are free-flow speeds; Bandung traffic is slower (assumption)
MAX_SNAP_M = 1_000       # a place more than 1 km from the nearest road node counts as outside
# Places whose point is off the drivable network on purpose, with the larger snap distance they may have.
# Tangkuban Perahu: the road from the park gate up to the crater is not in OSM's "drive" network
# (restricted access), so the point snaps to the Bandung-Subang road about 3 km away. The road
# distance therefore ends at that road; snap_m in matrix.json records the gap.
SNAP_LIMIT_M = {"Tangkuban Perahu": 3_500}
MAX_RADIUS_M = 25_000    # largest download radius; places further out are left out (Kawah Putih)
MARGIN_M = 3_000         # extra radius around the furthest place that is kept

# Search words per destination (tried in order). Names are those of data/destinations.json.
QUERIES = {
    "Braga": ["Jalan Braga, Bandung, Indonesia"],
    "Gedung Sate": ["Gedung Sate, Bandung, Indonesia"],
    "Farmhouse Lembang": ["Farmhouse Susu Lembang, Indonesia", "Farm House Lembang, Indonesia",
                          "Farmhouse Lembang, Indonesia"],
    "Tangkuban Perahu": ["Gunung Tangkuban Parahu, Indonesia", "Tangkuban Perahu, Indonesia"],
    "Dusun Bambu": ["Dusun Bambu, Lembang, Indonesia", "Dusun Bambu, Indonesia"],
    "Floating Market Lembang": ["Floating Market Lembang, Indonesia"],
    "Museum Geologi": ["Museum Geologi, Bandung, Indonesia"],
    "Trans Studio Bandung": ["Trans Studio Bandung, Indonesia"],
    "Saung Angklung Udjo": ["Saung Angklung Udjo, Bandung, Indonesia"],
    "Taman Hutan Raya Djuanda": ["Taman Hutan Raya Ir. H. Djuanda, Bandung, Indonesia",
                                 "Taman Hutan Raya Djuanda, Indonesia",
                                 "Tahura Ir. H. Djuanda, Indonesia", "Tahura Djuanda, Bandung, Indonesia",
                                 "Taman Hutan Raya Ir. H. Juanda, Indonesia", "Taman Hutan Raya Juanda, Indonesia",
                                 "Tahura Juanda, Bandung, Indonesia", "Goa Belanda, Bandung, Indonesia"],
    "Kawah Putih": ["Kawah Putih, Ciwidey, Indonesia", "Kawah Putih, Indonesia"],
    "Cihampelas Walk": ["Cihampelas Walk, Bandung, Indonesia"],
}


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_009
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def destination_names() -> list[str]:
    data = json.loads((ROOT / "data" / "destinations.json").read_text(encoding="utf-8"))
    return [d["name"] for k, d in data.items() if not k.startswith("_")]


# ---- step 1: coordinates ---------------------------------------------------------
def geocode_places(ox, names: list[str]) -> dict:
    places = json.loads(PLACES_FILE.read_text(encoding="utf-8")) if PLACES_FILE.exists() else {}
    missing = []
    for name in names:
        if name in places and "lat" in places[name]:
            continue
        for query in QUERIES.get(name, [f"{name}, Bandung, Indonesia"]):
            time.sleep(1.1)                               # Nominatim: at most 1 request per second
            try:
                lat, lon = ox.geocode(query)
            except Exception as e:                        # not found, or the service refused
                print(f"  not found: {query!r} ({type(e).__name__})")
                continue
            places[name] = {"lat": round(lat, 6), "lon": round(lon, 6), "query": query, "source": "nominatim"}
            print(f"  {name}: {lat:.5f}, {lon:.5f}  ({query})")
            break
        else:
            missing.append(name)
    OSM_DIR.mkdir(parents=True, exist_ok=True)
    PLACES_FILE.write_text(json.dumps(places, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if missing:
        print("\nNot found:", ", ".join(missing))
        print(f"Open openstreetmap.org, right-click the place > 'Show address', and add it to {PLACES_FILE}:")
        print('  "<name>": {"lat": -6.9, "lon": 107.6, "query": "manual", "source": "manual"}')
        print("Then run this script again.")
        sys.exit(1)
    return places


def check_places_by_eye(places: dict) -> None:
    print("\nCheck each point once on openstreetmap.org (paste 'lat, lon' into the search box):")
    for name, p in places.items():
        print(f"  {name:28s} {p['lat']:.5f}, {p['lon']:.5f}")


# ---- step 2: road network ---------------------------------------------------------
def area(places: dict) -> tuple[tuple[float, float], float, list[str]]:
    """Centre and radius that cover the places, leaving out those beyond MAX_RADIUS_M."""
    names = list(places)
    # the median place is a robust centre; then drop places too far from it
    ref = min(names, key=lambda n: sum(haversine_m(places[n]["lat"], places[n]["lon"],
                                                   places[m]["lat"], places[m]["lon"]) for m in names))
    outside = [n for n in names if haversine_m(places[ref]["lat"], places[ref]["lon"],
                                               places[n]["lat"], places[n]["lon"]) > MAX_RADIUS_M]
    inside = [n for n in names if n not in outside]
    lat0 = sum(places[n]["lat"] for n in inside) / len(inside)
    lon0 = sum(places[n]["lon"] for n in inside) / len(inside)
    radius = max(haversine_m(lat0, lon0, places[n]["lat"], places[n]["lon"]) for n in inside) + MARGIN_M
    return (lat0, lon0), min(radius, MAX_RADIUS_M), outside


def road_network(ox, centre, radius_m: float, refresh: bool):
    if GRAPH_FILE.exists() and not refresh:
        print(f"\nUsing the saved road network {GRAPH_FILE.name} (--refresh to download again)")
        return ox.load_graphml(GRAPH_FILE)
    print(f"\nDownloading drivable roads within {radius_m / 1000:.1f} km of {centre[0]:.4f}, {centre[1]:.4f} "
          "(one Overpass request, may take a few minutes)...")
    G = ox.graph_from_point(centre, dist=radius_m, network_type="drive")
    G = ox.add_edge_speeds(G)
    G = ox.add_edge_travel_times(G)
    ox.save_graphml(G, GRAPH_FILE)
    print(f"  {G.number_of_nodes():,} nodes, {G.number_of_edges():,} edges, saved to {GRAPH_FILE.name}")
    return G


def nearest_node(G, lat: float, lon: float) -> tuple[int, float]:
    """Plain search over all nodes (no scikit-learn needed)."""
    best, best_d = None, float("inf")
    for node, d in G.nodes(data=True):
        dist = haversine_m(lat, lon, d["y"], d["x"])
        if dist < best_d:
            best, best_d = node, dist
    return best, best_d


# ---- step 3: distance matrix ------------------------------------------------------
def build_matrix(nx, G, places: dict, outside: list[str]) -> dict:
    snapped = {}
    for name, p in places.items():
        if name in outside:
            continue
        node, snap = nearest_node(G, p["lat"], p["lon"])
        if snap > SNAP_LIMIT_M.get(name, MAX_SNAP_M):
            print(f"  {name}: nearest road node is {snap:.0f} m away -> left out")
            outside.append(name)
            continue
        snapped[name] = {"node": node, "snap_m": round(snap)}

    names = list(snapped)
    km, sec = {}, {}
    for a in names:
        src = snapped[a]["node"]
        km[a] = nx.single_source_dijkstra_path_length(G, src, weight="length")
        sec[a] = nx.single_source_dijkstra_path_length(G, src, weight="travel_time")

    pairs, unreachable = [], []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            na, nb = snapped[a]["node"], snapped[b]["node"]
            if nb not in km[a] or na not in km[b]:
                unreachable.append((a, b))
                continue
            km_ab, km_ba = km[a][nb] / 1000, km[b][na] / 1000
            h_ab, h_ba = sec[a][nb] / 3600, sec[b][na] / 3600
            free = (h_ab + h_ba) / 2
            pairs.append({"a": a, "b": b, "km": round((km_ab + km_ba) / 2, 1),
                          "hours": round(free * TRAFFIC_FACTOR, 2), "hours_free_flow": round(free, 2),
                          "km_ab": round(km_ab, 2), "km_ba": round(km_ba, 2)})
    if unreachable:
        print("  not connected by road in the download:", unreachable)
    return {"snapped": snapped, "pairs": pairs, "unreachable": unreachable}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--refresh", action="store_true", help="download the road network again")
    args = ap.parse_args()
    try:
        import networkx as nx
        import osmnx as ox
    except ImportError:
        sys.exit("osmnx is missing: pip install osmnx")
    ox.settings.use_cache = True
    ox.settings.http_user_agent = "travel-planner-agent (student project, Multiagent Systems course)"

    names = destination_names()
    print(f"1/3 Coordinates for {len(names)} destinations")
    places = geocode_places(ox, names)
    check_places_by_eye(places)

    print("\n2/3 Road network")
    centre, radius, outside = area(places)
    if outside:
        print(f"  beyond {MAX_RADIUS_M / 1000:.0f} km, left out in OSM mode: {', '.join(outside)}")
    G = road_network(ox, centre, radius, args.refresh)

    print("\n3/3 Distances")
    m = build_matrix(nx, G, places, outside)
    matrix = {
        "_note": "Road distances between destinations from OpenStreetMap, built by scripts/build_osm_data.py. "
                 "km = mean of both directions; hours = free-flow travel time x traffic_factor. "
                 "Data (c) OpenStreetMap contributors, ODbL.",
        "meta": {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "osmnx": ox.__version__, "centre": [round(centre[0], 5), round(centre[1], 5)],
                 "radius_m": round(radius), "network_type": "drive", "traffic_factor": TRAFFIC_FACTOR,
                 "attribution": "© OpenStreetMap contributors, ODbL"},
        "places": {n: {"lat": places[n]["lat"], "lon": places[n]["lon"], **m["snapped"][n]} for n in m["snapped"]},
        "outside": sorted(set(outside)),
        "pairs": m["pairs"],
    }
    MATRIX_FILE.write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    trio = ("Braga", "Gedung Sate", "Farmhouse Lembang")
    print(f"\nWrote {MATRIX_FILE.relative_to(ROOT)}: {len(m['snapped'])} places, {len(m['pairs'])} pairs")
    for p in m["pairs"]:
        if p["a"] in trio and p["b"] in trio:
            print(f"  {p['a']} - {p['b']}: {p['km']} km, {p['hours']} h ({p['hours_free_flow']} h free-flow)")
    print("\nGate 1: every kept place connected, distances look right? Then commit data/osm/places.json "
          "and data/osm/matrix.json, and run: set DATA_SOURCE=osm & python scripts/check_scenarios.py")


if __name__ == "__main__":
    main()
