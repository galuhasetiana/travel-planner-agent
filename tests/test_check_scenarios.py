"""The simulated scenarios still test what they were designed for (scripts/check_scenarios.py)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_all_conditions_hold_on_the_simulated_graph(capsys):
    spec = importlib.util.spec_from_file_location("check_scenarios", ROOT / "scripts" / "check_scenarios.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main() == 0
    assert "21 of 21 conditions hold" in capsys.readouterr().out
