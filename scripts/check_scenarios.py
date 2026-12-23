"""
scripts/check_scenarios.py — do the final scenarios still test what they were designed to test?
Owner: package 1 (with package 2 for common/scenarios.py).

Runs on the current DATA_SOURCE (sim or osm) and prints, per scenario, the shortest route, its
duration, the finish time with every ticket and the total with every hotel. It then checks the
conditions in the OSM plan (Tahap 3) and exits with 1 if one fails, so it can gate the
experiment. Nothing is booked: only search and budget arithmetic.

    python scripts/check_scenarios.py                       (sim)
    set DATA_SOURCE=osm & python scripts/check_scenarios.py (osm)
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import environment as env  # noqa: E402
from common.scenarios import SCENARIOS  # noqa: E402

FINAL = [s for s in SCENARIOS if s.startswith("S")]
DEFAULT_START = "09:00"


def hm(t: str) -> datetime:
    return datetime.strptime(t, "%H:%M")


def plus(t: str, hours: float) -> str:
    return (hm(t) + timedelta(hours=hours)).strftime("%H:%M")


def round_quarter(t: datetime) -> str:
    minutes = (t.hour * 60 + t.minute + 7) // 15 * 15
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def plan(sid: str) -> dict:
    """Shortest route, tickets and hotel totals for one scenario."""
    sc = SCENARIOS[sid]
    env.reset(sid)
    places = sc["destinations"]
    missing = [p for p in places if not env.is_available(p)]
    routes = env.get_routes(places, sc["start"] or DEFAULT_START)
    if missing or not routes:
        return {"sid": sid, "places": places, "missing": missing, "route": None}
    route = routes[0]
    d = route["duration_h"]
    tickets = [{**t, "finish": plus(t["arrive"], d), "seats": env.INTERCITY[t["id"]]["seats_available"]}
               for t in env.search_transport("intercity", sc["origin"])] if sc["origin"] else []
    latest = sc["start"] or (plus(sc["deadline"], -d) if sc["deadline"] else None)
    usable = [t for t in tickets if t["seats"] > 0 and (latest is None or t["arrive"] <= latest)]
    ticket = usable[0] if usable else None
    fixed = (ticket["price"] if ticket else 0) + route["transport_cost"] + env.get_entry_fees(route["id"])
    hotels = {h_id: fixed + h["price"] for h_id, h in env.ACCOMMODATIONS.items()}
    return {"sid": sid, "places": places, "missing": [], "route": route, "tickets": tickets,
            "ticket": ticket, "latest": latest, "fixed": fixed, "hotels": hotels,
            "budget": sc["budget"], "start": sc["start"], "deadline": sc["deadline"]}


def show(p: dict) -> None:
    print(f"\n{p['sid']}  {', '.join(p['places'])}")
    if p["route"] is None:
        print(f"  NO ROUTE (not available: {p['missing'] or '-'})")
        return
    r = p["route"]
    print(f"  route {r['id']} {' -> '.join(r['stops'])}: {r['distance_km']} km, {r['duration_h']:.2f} h, "
          f"local Rp{r['transport_cost']:,}")
    when = f"start {p['start']}" if p["start"] else f"finish before {p['deadline']}"
    print(f"  {when}; latest arrival {p['latest'] or '-'}")
    for t in p["tickets"]:
        mark = "<- chosen" if p["ticket"] and t["id"] == p["ticket"]["id"] else ""
        sold = " SOLD OUT" if t["seats"] <= 0 else ""
        print(f"    {t['id']} arrive {t['arrive']} finish {t['finish']} Rp{t['price']:,}{sold} {mark}")
    fits = ", ".join(f"{h}=Rp{v:,}{'' if v <= p['budget'] else ' (over)'}" for h, v in p["hotels"].items())
    print(f"  budget Rp{p['budget']:,}: {fits}")


def checks(plans: dict) -> list[tuple[str, bool, str]]:
    """The conditions of the OSM plan, Tahap 3."""
    out = []

    def fits(sid, hotel):
        return plans[sid]["route"] is not None and plans[sid]["hotels"][hotel] <= plans[sid]["budget"]

    for sid, p in plans.items():
        out.append((f"{sid} every place has a route", p["route"] is not None, ""))
    for sid in ("S1", "S7", "S8"):
        out.append((f"{sid} H1 and H2 fit the budget", fits(sid, "H1") and fits(sid, "H2"), ""))
    out.append(("S2 no hotel fits", not any(fits("S2", h) for h in ("H1", "H2", "H3")), ""))
    out.append(("S5 H1 fits", fits("S5", "H1"), ""))
    out.append(("S6 H3 is over budget", not fits("S6", "H3"), ""))

    s9 = plans["S9"]
    if s9["route"]:
        fin = {t["id"]: t["finish"] for t in s9["tickets"]}
        d = s9["route"]["duration_h"]
        suggestion = round_quarter(hm("07:30") + timedelta(hours=d, minutes=45))
        out.append(("S9 the cheapest ticket (T01) misses the deadline", fin["T01"] > s9["deadline"],
                    f"T01 finishes {fin['T01']}, deadline {s9['deadline']}; suggested deadline {suggestion}"))
        out.append(("S9 T02 (07:30) meets the deadline", fin["T02"] < s9["deadline"],
                    f"T02 finishes {fin['T02']}"))
    out.append(("S10 the route without Farmhouse exists",
                bool(env.get_routes(["Braga", "Gedung Sate"], "09:00")), ""))
    s11 = plans["S11"]
    if s11["route"]:
        late = [t for t in s11["tickets"] if t["id"] == "T04" and t["arrive"] > s11["start"]]
        on_time = [t for t in s11["tickets"] if t["id"] != "T01" and t["arrive"] <= s11["start"]]
        out.append(("S11 T04 (next cheapest) is too late and another ticket is on time",
                    bool(late) and bool(on_time), f"on time: {[t['id'] for t in on_time]}"))
    farm = env.DESTINATIONS[env.NAME_TO_ID["Farmhouse Lembang"]]
    out.append(("S12 Farmhouse Lembang is an outdoor place in Lembang",
                farm["outdoor"] and farm["area"] == "Lembang" and env.is_available("Farmhouse Lembang"), ""))
    return out


def main() -> int:
    print(f"DATA_SOURCE={env.DATA_SOURCE}" + (f"  (outside the map: {env.OSM_OUTSIDE})" if env.OSM_OUTSIDE else ""))
    plans = {sid: plan(sid) for sid in FINAL}
    for p in plans.values():
        show(p)
    results = checks(plans)
    print("\nConditions (OSM plan, Tahap 3)")
    for name, ok, note in results:
        print(f"  [{'ok' if ok else 'FAIL'}] {name}" + (f"  -- {note}" if note else ""))
    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)} of {len(results)} conditions hold"
          + ("" if not failed else ": fix common/scenarios.py before running the experiment"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
