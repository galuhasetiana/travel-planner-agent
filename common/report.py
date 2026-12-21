"""
common/report.py — step 9: the final checklist report.
Owner: package 2.

The checklist is built from environment.snapshot(), never from LLM text,
so it only lists bookings that really happened.
"""

from pathlib import Path

import environment as env
from common.budget import trip_total

OUTPUT_DIR = Path("outputs")


def generate_report(scenario: str, version: str, route_id: str | None, budget: int, run: int = 1) -> dict:
    """Write outputs/<scenario>_<version>_<run>_report.md and return its path and items."""
    state = env.snapshot()
    items = []
    for b in state["bookings"]:
        if b["status"] == "confirmed":
            items.append({"done": True,
                          "text": f"{b['type']}: {b['name']} ({b['booking_id']}) — Rp{b['price']:,}"})
        else:
            items.append({"done": False,
                          "text": f"{b['type']}: {b['name']} — failed ({b.get('reason', 'unknown')})"})
    total = trip_total(route_id) if route_id else 0

    lines = [f"# Travel plan report — {scenario} (Version {version})", ""]
    if not any(i["done"] for i in items):
        lines.append("- [ ] No booking was confirmed")
    lines += [f"- [{'x' if i['done'] else ' '}] {i['text']}" for i in items]
    lines += ["", f"Total (confirmed bookings + planned local transport + entry fees): Rp{total:,} of Rp{budget:,}",
              "", "_Prices and availability are simulated._"]

    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"{scenario}_{version}_{run}_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"path": str(path), "items": items, "total": total}


# P1 (final phase, optional): export_calendar(scenario) -> .ics, send_email(to, scenario) -> file
