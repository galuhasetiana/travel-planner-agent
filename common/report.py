"""
common/report.py — step 9: the final checklist report.
Owner: package 2.

The checklist is built from environment.snapshot(), never from LLM text,
so it only lists bookings that really happened.
"""

from datetime import datetime, timedelta
from pathlib import Path

import environment as env
from common.budget import trip_total

OUTPUT_DIR = Path("outputs")
TRIP_DATE = "20270110"            # the simulated day of the trip (the date in the request is not parsed)
EMAIL_TO = "traveler@example.com"  # simulated recipient: the email is only written to a file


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
    calendar = export_calendar(scenario, version, route_id, run)
    email = send_email(EMAIL_TO, scenario, version, lines, run)
    return {"path": str(path), "items": items, "total": total, "calendar": calendar, "email": email}


def _stamp(clock: str, days: int = 0) -> str:
    """'09:00' on the trip date (+days) -> '20270110T090000' (iCalendar local time)."""
    moment = datetime.strptime(TRIP_DATE + clock, "%Y%m%d%H:%M") + timedelta(days=days)
    return moment.strftime("%Y%m%dT%H%M%S")


def calendar_events(route_id: str | None) -> list[tuple[str, str, str]]:
    """(title, start, end) of what really happened: the ticket, the tour and the hotel night."""
    bookings = [b for b in env.snapshot()["bookings"] if b["status"] == "confirmed"]
    route = env.get_route(route_id) if route_id else None
    events = []
    ticket = next((b for b in bookings if b["type"] == "intercity"), None)
    if ticket:
        events.append((f"Trip to Bandung: {ticket['name']}", _stamp(ticket["depart"]), _stamp(ticket["arrive"])))
    if route and any(b["type"] == "local" for b in bookings):
        start = ticket["arrive"] if ticket else None
        if start:
            end = (datetime.strptime(start, "%H:%M") + timedelta(hours=route["duration_h"])).strftime("%H:%M")
            events.append(("Tour: " + " > ".join(route["stops"]), _stamp(start), _stamp(end)))
    for b in bookings:
        if b["type"] == "hotel" and b.get("checkin"):
            events.append((f"Hotel check-in: {b['name']}", _stamp(b["checkin"]), _stamp("12:00", days=1)))
    return events


def export_calendar(scenario: str, version: str, route_id: str | None, run: int = 1) -> str:
    """P1: write outputs/<scenario>_<version>_<run>.ics with the confirmed bookings. Returns the path."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//travel-planner-agent//simulation//EN"]
    for n, (title, start, end) in enumerate(calendar_events(route_id), 1):
        lines += ["BEGIN:VEVENT", f"UID:{scenario}-{version}-{run}-{n}@travel-planner.local",
                  f"DTSTAMP:{TRIP_DATE}T000000", f"DTSTART:{start}", f"DTEND:{end}",
                  f"SUMMARY:{title}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    path = OUTPUT_DIR / f"{scenario}_{version}_{run}.ics"
    path.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    return str(path)


def send_email(to: str, scenario: str, version: str, report_lines: list[str], run: int = 1) -> str:
    """P1: the email is NOT sent; it is written to outputs/<scenario>_<version>_<run>_email.txt."""
    body = "\n".join(report_lines)
    path = OUTPUT_DIR / f"{scenario}_{version}_{run}_email.txt"
    path.write_text(f"To: {to}\nSubject: Your Bandung trip plan ({scenario})\n\n{body}\n", encoding="utf-8")
    return str(path)
