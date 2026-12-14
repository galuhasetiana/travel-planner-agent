"""
agent/agent.py — Version A: classical rule-based agent (no LLM).
Owner: package 1.

Perception is pattern matching (regex + RapidFuzz), decisions are fixed rules,
tools are called in a fixed order, and the agent does not observe again after acting.

Progress scope (18 Dec): steps 4–9 with the destinations found in the user's text.
Final scope (issue #12): steps 1–3 (Rule R), intercity ticket and local transport.

Rules
  Rule 0  missing destinations/time/budget, or no route for them  -> report, stop
  Rule 1  step 4: choose the shortest route (Dijkstra distance)
  Rule 2  step 6: choose the cheapest hotel that passes budget_check
  Rule 3  step 6: no hotel fits the budget                         -> report, stop
  Rule 4  step 8: book only after the user approves at step 7, fixed order
  Rule 5  step 8: a booking fails                                   -> report, stop (no retry)
"""

import argparse
import re
import time

from rapidfuzz import fuzz

import environment as env
from common.budget import budget_check, trip_total
from common.report import generate_report
from common.result import RunResult, save
from common.scenarios import SCENARIOS, is_affirmative
from common.user import User

TIME_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")
BUDGET_RE = re.compile(r"Rp\s?([\d.,]+)", re.IGNORECASE)
FUZZ_THRESHOLD = 85


def perceive(text: str) -> dict:
    """Step 1 perception: budget, departure time and place names from free text."""
    budget_m = BUDGET_RE.search(text)
    budget = int(re.sub(r"[.,]", "", budget_m.group(1))) if budget_m else None
    rest = BUDGET_RE.sub(" ", text)  # remove the budget so "500.000" is not read as a time
    time_m = TIME_RE.search(rest)
    departure = f"{int(time_m.group(1)):02d}:{time_m.group(2)}" if time_m else None

    lowered = text.lower()
    places = []
    for alias, place in env.LOCATION_ALIASES.items():
        if fuzz.partial_ratio(alias, lowered) >= FUZZ_THRESHOLD and place not in places:
            places.append(place)
    return {"destinations": places, "departure_time": departure, "budget": budget}


class Trace:
    """Collects the [Tag] lines that are printed and saved to the .txt output."""

    def __init__(self):
        self.lines: list[str] = []

    def __call__(self, tag: str, msg: str) -> None:
        line = f"[{tag}] {msg}"
        print(line)
        self.lines.append(line)

    def text(self) -> str:
        return "\n".join(self.lines)


def run(scenario: str, interactive: bool = False, run_no: int = 1, text: str | None = None) -> RunResult:
    """scenario sets the world (rooms available) and the scripted answers.
    text replaces the scenario's request sentence when given (own input)."""
    env.reset(scenario)
    user = User(None if interactive else scenario)
    log = Trace()
    t0 = time.perf_counter()
    text = text or SCENARIOS[scenario]["input"]
    result = RunResult(version="A", scenario=scenario, run=run_no, input=text)
    tool_calls = 0

    def finish(message: str, route_id: str | None, budget: int) -> RunResult:
        """Step 9 and the output file, whatever path the rules took."""
        log("Result", message)
        report = generate_report(scenario, "A", route_id, budget or 0, run_no)
        log("Action", f"generate_report -> {report['path']}")
        state = env.snapshot()
        result.route_id = route_id
        result.bookings = result.bookings or []
        result.total_cost = trip_total(route_id) if route_id else None
        result.within_budget = (result.total_cost is not None and budget is not None
                                and result.total_cost <= budget)
        result.all_booked = bool(result.bookings) and all(b["status"] == "confirmed" for b in result.bookings)
        result.report_file = report["path"]
        result.tool_calls = tool_calls
        result.user_turns = user.log
        result.elapsed_s = round(time.perf_counter() - t0, 4)
        result.state_after = {"rooms": state["rooms"], "seats": state["seats"]}
        result.final_text = message
        save(result, log.text())
        return result

    # ---- Step 1: perception -------------------------------------------------
    p = perceive(text)
    log("Perception", str(p))
    budget = p["budget"]
    missing = [k for k in ("destinations", "departure_time", "budget") if not p[k]]
    if missing:  # Rule 0
        return finish(f"Rule 0: request incomplete, missing {', '.join(missing)}. Agent stops.", None, budget)
    result.chosen_destinations = p["destinations"]

    # ---- Step 4: route (Rule 1) ---------------------------------------------
    routes = env.get_routes(p["destinations"], p["departure_time"])
    tool_calls += 1
    log("Action", f"get_routes -> {[(r['id'], r['distance_km']) for r in routes]}")
    if not routes:  # Rule 0
        return finish(f"Rule 0: no route covers exactly {p['destinations']}. Agent stops.", None, budget)
    route = min(routes, key=lambda r: r["distance_km"])
    log("Decision", f"Rule 1: shortest route {route['id']} ({route['distance_km']} km), "
                    f"finish {route['finish']}, local transport Rp{route['transport_cost']:,}")

    # ---- Step 5: user approves the route ------------------------------------
    question = f"Route {route['id']} {' -> '.join(route['stops'])}, finish {route['finish']}. OK?"
    answer = user.answer(question, 5)
    log("User", f"step 5: {question} -> {answer!r}")
    if not is_affirmative(answer):
        return finish("User rejected the route. Choosing other destinations (step 3) "
                      "is part of the final phase. Agent stops.", route["id"], budget)

    # ---- Step 6: final plan (Rules 2 and 3) ---------------------------------
    remaining = budget - route["transport_cost"]
    hotels = env.search_accommodations(max_price=remaining)
    tool_calls += 1
    log("Action", f"search_accommodations(max_price={remaining}) -> {[(h['id'], h['price']) for h in hotels]}")
    hotel = next((h for h in hotels if budget_check("hotel", h["id"], route["id"], budget)["ok"]), None)
    if hotel is None:  # Rule 3
        return finish(f"Rule 3: no accommodation within budget (Rp{remaining:,} left). Agent stops.",
                      route["id"], budget)
    check = budget_check("hotel", hotel["id"], route["id"], budget)
    log("Decision", f"Rule 2: cheapest hotel within budget {hotel['id']} {hotel['name']} "
                    f"Rp{hotel['price']:,}; planned total Rp{check['total_after']:,} of Rp{budget:,}")

    # ---- Step 7: user approves the final plan -------------------------------
    question = f"Final plan: {route['id']} + {hotel['name']}, total Rp{check['total_after']:,}. Book it?"
    answer = user.answer(question, 7)
    log("User", f"step 7: {question} -> {answer!r}")
    if not is_affirmative(answer):  # Rule 4
        return finish("Rule 4: user did not approve the final plan. Plan shown only, nothing booked.",
                      route["id"], budget)

    # ---- Step 8: booking (Rules 4 and 5) ------------------------------------
    booking = env.book_accommodation(hotel["id"], route["id"])
    tool_calls += 1
    log("Action", f"book_accommodation({hotel['id']}, {route['id']}) -> {booking}")
    result.bookings.append({"type": "hotel", "id": hotel["id"], "status": booking["status"],
                            "booking_id": booking.get("booking_id")})
    if booking["status"] != "confirmed":  # Rule 5
        return finish(f"Rule 5: booking failed ({booking['reason']}). Agent stops without retrying.",
                      route["id"], budget)

    # ---- Step 9: final report -----------------------------------------------
    return finish(f"Plan complete: {route['id']} finish {route['finish']}, {booking['name']} "
                  f"({booking['booking_id']}), total Rp{trip_total(route['id']):,} of Rp{budget:,}.",
                  route["id"], budget)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1", help="world state: S1 H1 full, S5 all rooms free, ...")
    ap.add_argument("--interactive", action="store_true",
                    help="type the request and answer steps 5 and 7 on the keyboard")
    ap.add_argument("--text", help='own request, e.g. "Braga, Gedung Sate, Farmhouse 08:00 Rp500.000"')
    args = ap.parse_args()
    request = args.text
    if args.interactive and not request:
        request = input("Your request (Enter = the scenario's example sentence):\n> ").strip() or None
    run(args.scenario, args.interactive, text=request)
