"""
common/result.py — shared output format for every run (see blueprint, "Format output").
Owner: package 2.
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

OUTPUT_DIR = Path("outputs")


@dataclass
class RunResult:
    version: str                      # "A", "B" or "C"
    scenario: str
    run: int = 1
    variant: str = ""                 # Version B prompt name ("simple"/"structured"); "" otherwise
    model: str | None = None          # None for Version A
    input: str = ""
    user_turns: list = field(default_factory=list)
    recommended_destinations: list = field(default_factory=list)
    chosen_destinations: list = field(default_factory=list)
    route_id: str | None = None
    bookings: list = field(default_factory=list)   # empty for Version B
    claimed_booking: bool = False                   # Version B only
    total_cost: int | None = None                   # from common.budget.trip_total
    within_budget: bool | None = None
    all_booked: bool = False
    report_file: str | None = None
    tool_calls: int = 0
    llm_calls: int | None = None      # None for Version A
    elapsed_s: float = 0.0
    state_after: dict = field(default_factory=dict)
    final_text: str = ""


def save(result: RunResult, trace: str = "") -> Path:
    """Write <scenario>_<version>[-<variant>]_<run>.json and the trace .txt into outputs/."""
    OUTPUT_DIR.mkdir(exist_ok=True)
    version = f"{result.version}-{result.variant}" if result.variant else result.version
    stem = f"{result.scenario}_{version}_{result.run}"
    path = OUTPUT_DIR / f"{stem}.json"
    path.write_text(json.dumps(asdict(result), indent=2, ensure_ascii=False), encoding="utf-8")
    if trace:
        (OUTPUT_DIR / f"{stem}.txt").write_text(trace, encoding="utf-8")
    return path
