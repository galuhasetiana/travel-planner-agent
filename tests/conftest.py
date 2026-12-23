"""With DATA_SOURCE=osm only the tests marked @pytest.mark.osm run.

Every other test pins numbers of the simulated graph (RT1 30 km, S9 finishing 16:00, ...),
so in osm mode they are skipped, not failed. Run both:
    python -m pytest -q                       (sim, all tests)
    set DATA_SOURCE=osm & python -m pytest -q (osm, the osm tests)
"""

import os

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "osm: runs in both DATA_SOURCE modes")


def pytest_collection_modifyitems(config, items):
    if os.getenv("DATA_SOURCE", "sim").strip().lower() != "osm":
        return
    skip = pytest.mark.skip(reason="pins simulated-graph numbers; runs with DATA_SOURCE=sim")
    for item in items:
        if "osm" not in item.keywords:
            item.add_marker(skip)
