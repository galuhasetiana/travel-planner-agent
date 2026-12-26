"""DATA_SOURCE=osm: the environment reads road distances from data/osm/matrix.json. Owner: package 1.

The fixture matrix below is MADE UP for the test (not OSM data); the last test checks the real
file when it exists.
"""

import importlib
import importlib.util
import json
from pathlib import Path

import networkx as nx
import pytest

import environment as env

pytestmark = pytest.mark.osm
ROOT = Path(__file__).resolve().parents[1]
TRIO = ["Braga", "Gedung Sate", "Farmhouse Lembang"]
FAKE_KM = {("Braga", "Gedung Sate"): 2.0, ("Gedung Sate", "Farmhouse Lembang"): 13.0,
           ("Braga", "Farmhouse Lembang"): 14.0}


def fake_matrix() -> dict:
    names = [d["name"] for d in env.DESTINATIONS.values() if d["name"] != "Kawah Putih"]
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            km = FAKE_KM.get((a, b), FAKE_KM.get((b, a), 10.0))
            pairs.append({"a": a, "b": b, "km": km, "hours": round(km / 20, 2)})
    places = {n: {"lat": -6.9, "lon": 107.6, "node": i, "snap_m": 5} for i, n in enumerate(names)}
    return {"meta": {}, "places": places, "outside": ["Kawah Putih"], "pairs": pairs}


@pytest.fixture
def osm(tmp_path, monkeypatch):
    path = tmp_path / "matrix.json"
    path.write_text(json.dumps(fake_matrix()), encoding="utf-8")
    monkeypatch.setenv("DATA_SOURCE", "osm")
    monkeypatch.setenv("OSM_MATRIX", str(path))
    importlib.reload(env)
    yield env
    monkeypatch.setenv("DATA_SOURCE", "sim")
    importlib.reload(env)                      # back to the simulated graph for the other tests


def test_osm_graph_routes_and_ids(osm):
    osm.reset("S1")
    routes = osm.get_routes(TRIO, "09:00")
    assert len(routes) == 3 and all(r["id"].startswith("RT-") for r in routes)   # no RT1-RT3 here
    best = routes[0]
    assert best["distance_km"] == 15.0 and best["transport_cost"] == 30_000     # 2 + 13 km
    assert best["stops"][1] == "Gedung Sate"


def test_places_outside_the_map_are_not_offered(osm):
    from agentic_ai.tools import run_tool
    assert not osm.is_available("Kawah Putih") and osm.OSM_OUTSIDE == ["Kawah Putih"]
    assert "Kawah Putih" not in {d["name"] for d in osm.search_destinations(["alam"])}
    assert osm.get_routes(["Braga", "Kawah Putih"], "09:00") == []
    err = run_tool("get_routes", {"destinations": ["Braga", "Kawah Putih"], "departure_time": "09:00"})["error"]
    assert "outside the map area" in err and "only ['Braga']" in err
    err = run_tool("get_routes", {"destinations": ["Kawah Putih"], "departure_time": "09:00"})["error"]
    assert "Kawah Putih," not in err.split("Use names")[1]      # not in the list of places to use instead


def test_coordinates_are_filled_in(osm):
    assert osm.DESTINATIONS[osm.NAME_TO_ID["Gedung Sate"]]["lat"] == -6.9


def test_missing_matrix_and_bad_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_SOURCE", "osm")
    monkeypatch.setenv("OSM_MATRIX", str(tmp_path / "none.json"))
    with pytest.raises(FileNotFoundError):
        importlib.reload(env)
    monkeypatch.setenv("DATA_SOURCE", "maps")
    with pytest.raises(ValueError):
        importlib.reload(env)
    monkeypatch.setenv("DATA_SOURCE", "sim")
    importlib.reload(env)


def test_sim_mode_is_unchanged():
    if env.DATA_SOURCE != "sim":
        pytest.skip("checks the default mode")
    assert env.get_routes(TRIO, "08:00")[0]["id"] == "RT1"


# ---- the build script, on a tiny made-up road network (no internet) -----------------
def load_build_script():
    spec = importlib.util.spec_from_file_location("build_osm_data", ROOT / "scripts" / "build_osm_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_matrix_on_a_tiny_graph():
    b = load_build_script()
    G = nx.MultiDiGraph()
    for n, (y, x) in {1: (-6.90, 107.60), 2: (-6.91, 107.61), 3: (-6.83, 107.61)}.items():
        G.add_node(n, y=y, x=x)
    for u, v, length, tt in [(1, 2, 2000, 300), (2, 1, 2200, 330), (2, 3, 12000, 1200), (3, 2, 12000, 1200)]:
        G.add_edge(u, v, length=length, travel_time=tt)
    places = {"A": {"lat": -6.9001, "lon": 107.6001}, "B": {"lat": -6.9101, "lon": 107.6101},
              "C": {"lat": -6.8301, "lon": 107.6101}, "Far": {"lat": -7.17, "lon": 107.40}}
    outside = ["Far"]
    m = b.build_matrix(nx, G, places, outside)
    pairs = {(p["a"], p["b"]): p for p in m["pairs"]}
    assert pairs[("A", "B")]["km"] == 2.1                            # mean of 2.0 and 2.2 km
    assert pairs[("A", "C")]["km"] == 14.1 and pairs[("A", "C")]["hours_free_flow"] == round((1500 + 1530) / 2 / 3600, 2)
    assert pairs[("A", "B")]["hours"] == round((300 + 330) / 2 / 3600 * b.TRAFFIC_FACTOR, 2)
    assert "Far" not in m["snapped"]


def test_area_leaves_out_far_places():
    b = load_build_script()
    places = {"Braga": {"lat": -6.917, "lon": 107.609}, "Lembang": {"lat": -6.833, "lon": 107.606},
              "Dago": {"lat": -6.857, "lon": 107.632}, "Ciwidey": {"lat": -7.166, "lon": 107.402}}
    centre, radius, outside = b.area(places)
    assert outside == ["Ciwidey"] and radius < b.MAX_RADIUS_M


# ---- the real file, once it is built ---------------------------------------------------
REAL = ROOT / "data" / "osm" / "matrix.json"


@pytest.mark.skipif(not REAL.exists(), reason="data/osm/matrix.json not built yet")
def test_real_matrix_is_complete_and_plausible():
    m = json.loads(REAL.read_text(encoding="utf-8"))
    kept = list(m["places"])
    assert set(TRIO) <= set(kept)
    assert len(m["pairs"]) == len(kept) * (len(kept) - 1) // 2          # every pair connected
    for p in m["pairs"]:
        assert 0 < p["km"] < 60 and 0 < p["hours"] < 5
        assert abs(p["km_ab"] - p["km_ba"]) < max(3.0, 0.5 * p["km"])   # one-way streets, not a wrong place


# ---- scripts/check_scenarios.py ---------------------------------------------------------
def load_check_script():
    spec = importlib.util.spec_from_file_location("check_scenarios", ROOT / "scripts" / "check_scenarios.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_check_scenarios_flags_s9_on_short_roads(osm, capsys, monkeypatch):
    """With the made-up short roads, 15:30 no longer separates T01 from T02: the check must fail."""
    import common.scenarios as scenarios
    monkeypatch.setitem(scenarios.SCENARIOS["S9"], "deadline", "15:30")   # the simulated deadline
    assert load_check_script().main() == 1
    out = capsys.readouterr().out
    assert "[FAIL] S9 the cheapest ticket (T01) misses the deadline" in out and "suggested deadline" in out


@pytest.mark.skipif(not REAL.exists(), reason="data/osm/matrix.json not built yet")
def test_scenarios_hold_on_the_real_osm_roads(capsys):
    """Gate 3 on the real data (only in osm mode, where common.scenarios uses the OSM deadline)."""
    if env.DATA_SOURCE != "osm":
        pytest.skip("run with DATA_SOURCE=osm")
    assert load_check_script().main() == 0, capsys.readouterr().out
