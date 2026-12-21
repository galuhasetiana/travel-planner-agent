"""Simulated environment: destinations and routes. Owner: package 1."""

import itertools

import networkx as nx

import environment as env

TRIO = ["Braga", "Gedung Sate", "Farmhouse Lembang"]


def test_document_numbers_are_kept():
    env.reset("P5")
    got = {r["id"]: (r["distance_km"], r["finish"], r["transport_cost"])
           for r in env.get_routes(TRIO, "08:00")}
    assert got == {"RT1": (30.0, "15:00", 60_000), "RT3": (40.0, "15:30", 80_000),
                   "RT2": (45.0, "16:00", 90_000)}


def test_new_places_create_no_shortcut_between_the_trio():
    for a, b in itertools.combinations(TRIO, 2):
        assert nx.dijkstra_path_length(env.GRAPH, a, b, weight="km") == env.GRAPH[a][b]["km"]


def test_every_destination_is_reachable_and_has_aliases():
    for d in env.DESTINATIONS.values():
        assert d["name"] in env.GRAPH
        assert env.LOCATION_ALIASES[d["name"].lower()] == d["name"]


def test_get_routes_other_places_and_unknown():
    routes = env.get_routes(["Gedung Sate", "Museum Geologi"], "08:00")
    assert routes == [{"id": "RT-D02-D07", "stops": ["Gedung Sate", "Museum Geologi"],
                       "distance_km": 2.0, "duration_h": 2.75, "finish": "10:45",
                       "transport_cost": 4_000}]
    assert len(env.get_routes(["Braga", "Gedung Sate", "Farmhouse Lembang", "Dusun Bambu"], "08:00")) == 12
    assert env.get_routes(["Pantai Pangandaran"], "08:00") == []


def test_search_destinations_filters_style_and_fee():
    found = env.search_destinations(["keluarga"], max_fee=50_000)
    assert {d["name"] for d in found} == {"Farmhouse Lembang", "Dusun Bambu",
                                          "Floating Market Lembang", "Museum Geologi"}
    assert "rooms_available" not in found[0] and "aliases" not in found[0]
