"""
scripts/build_osm_data.py — run ONCE (final phase) to build data/ from OpenStreetMap.
Owner: package 1.  Requires: pip install osmnx

Steps (see blueprint, section "Data"):
1. ox.graph_from_point(<centre Bandung–Lembang>, dist=15000, network_type="drive")
   → ox.add_edge_speeds, ox.add_edge_travel_times → ox.save_graphml(G, "data/bandung.graphml")
2. ox.features_from_point(..., tags={"tourism": ["hotel", "guest_house", "hostel"]})
   → pick 5–8 named hotels → add SIMULATED price / rooms → data/hotels.json
3. ox.features_from_point(..., tags={"tourism": ["attraction", "museum", "viewpoint", "theme_park"]})
   → pick 10–12 (must include Braga, Gedung Sate, Farmhouse Lembang)
   → add SIMULATED styles / entry_fee / hours / visit_h / outdoor → data/destinations.json

Check the Overpass API usage policy before running. Run it once and commit the output files.
Attribution: © OpenStreetMap contributors, ODbL.
"""

if __name__ == "__main__":
    raise NotImplementedError("final phase — package 1")
