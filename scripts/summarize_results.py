"""
scripts/summarize_results.py — turn outputs/summary.csv into the markdown tables of the report.

Usage: python scripts/summarize_results.py [outputs/summary.csv]
Prints two tables: the main runs (temperature 0) and the variability runs (temperature 0.7).
Owner: package 2.
"""

import csv
import sys
from pathlib import Path

COLUMNS = ["scenario", "version", "variant", "run", "total_cost", "within_budget", "all_booked",
           "claimed_booking", "tour_finish", "meets_deadline", "bookings", "llm_calls", "elapsed_s"]


def table(rows: list[dict]) -> str:
    """One markdown table, one line per run."""
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + " --- |" * len(COLUMNS)]
    for r in rows:
        lines.append("| " + " | ".join((r[c] or "-").replace("|", "/") for c in COLUMNS) + " |")
    return "\n".join(lines)


def main(path: str = "outputs/summary.csv") -> None:
    with Path(path).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    main_rows = [r for r in rows if "t0.7" not in r["variant"]]
    variability = [r for r in rows if "t0.7" in r["variant"]]
    print(f"## Main runs (temperature 0): {len(main_rows)} runs\n\n{table(main_rows)}\n")
    print(f"## Variability runs (temperature 0.7, seeds 1-3): {len(variability)} runs\n\n{table(variability)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
