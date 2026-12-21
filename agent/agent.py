"""
agent/agent.py — Version A: classical rule-based agent (no LLM).
Owner: package 1.

Perception is pattern matching (regex + RapidFuzz), decisions are fixed rules,
tools are called in a fixed order, and the agent does not observe again after acting.

Done: steps 1–9. With an origin city in the request the plan also has an intercity ticket and
local transport (data/transport.json, simulated); without one it is the progress-phase plan.

Rules
  Rule 0  missing time/budget, or neither places nor style, or no route  -> report, stop
  Rule R  step 2: score = number of matching style tags; sort by score (high first),
          then entry fee (cheapest first); show the top 5 whose fee fits the budget
  Rule P  step 3: numbers pick from the shown list, names are matched with RapidFuzz,
          unknown names are ignored, at most 4 stops (extra ones dropped)
  Rule 1  step 4: choose the shortest route (Dijkstra distance)
  Rule 6  step 5: route rejected -> back to step 3, at most 3 rounds
  Rule 7  step 6: cheapest ticket that arrives by the time in the text (the tour starts when it
          arrives); none does                                             -> report, stop
          Limit (S9): "finish before 15:30" is read as a time too, so the deadline is not checked
  Rule 8  step 6: cheapest local transport for the route
  Rule 2  step 6: choose the cheapest hotel that passes budget_check
  Rule 3  step 6: no hotel fits the budget                               -> report, stop
  Rule 4  step 8: book only after the user approves at step 7, fixed order (ticket, local, hotel)
  Rule 5  step 8: a booking fails                                         -> report, stop (no retry)
"""

import argparse
import re
import time

from rapidfuzz import fuzz

import environment as env
from common.budget import budget_check, committed_cost, trip_total
from common.report import generate_report
from common.result import RunResult, save
from common.scenarios import SCENARIOS, is_affirmative
from common.user import User

TIME_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")
BUDGET_RE = re.compile(r"Rp\s?([\d.,]+)", re.IGNORECASE)

NUMBER_RE = re.compile(r"\b(\d{1,2})\b")
FUZZ_THRESHOLD = 85
TOP_N = 5          # Rule R: how many destinations are recommended
MAX_STOPS = 4      # Rule P: a one-day tour visits at most 4 places
MAX_ROUNDS = 3     # Rule 6: how often the user may send the agent back to step 3

# Words the user may type -> style tag of data/destinations.json.
STYLE_ALIASES = {
    "alam": "alam", "nature": "alam", "gunung": "alam", "sejuk": "alam", "pemandangan": "alam",
    "budaya": "budaya", "culture": "budaya", "sejarah": "budaya", "history": "budaya",
    "heritage": "budaya", "museum": "budaya", "seni": "budaya",
    "kuliner": "kuliner", "culinary": "kuliner", "food": "kuliner", "makan": "kuliner",
    "jajan": "kuliner",
    "belanja": "belanja", "shopping": "belanja", "oleh-oleh": "belanja",
    "keluarga": "keluarga", "family": "keluarga", "anak": "keluarga", "kids": "keluarga",
}
# Origin city (needed for the intercity ticket in the final phase).
CITY_ALIASES = {
    "jakarta": "Jakarta", "jkt": "Jakarta", "bekasi": "Bekasi", "bogor": "Bogor",
    "depok": "Depok", "tangerang": "Tangerang", "cirebon": "Cirebon",
}


def mentions(alias: str, lowered: str, words: set[str]) -> bool:
    """Fixed matching rule for one alias.

    Short aliases (<= 4 letters) must be a whole word, so "alam" is not found in "malam".
    If the text is shorter than the alias (a short answer like "ya"), compare whole strings.
    Otherwise RapidFuzz partial_ratio >= 85, which survives typos such as "gedung sat".
    """
    if len(alias) <= 4:
        return alias in words
    if len(lowered) < len(alias):
        return fuzz.ratio(alias, lowered) >= FUZZ_THRESHOLD
    return fuzz.partial_ratio(alias, lowered) >= FUZZ_THRESHOLD


def find_all(aliases: dict[str, str], text: str) -> list[str]:
    """Every value whose alias is mentioned in the text, without duplicates."""
    lowered = text.lower()
    words = set(re.findall(r"[a-z]+", lowered))
    found = []
    for alias, value in aliases.items():
        if value not in found and mentions(alias, lowered, words):
            found.append(value)
    return found


def perceive(text: str) -> dict:
    """Step 1 perception: places, style, origin, departure time and budget from free text."""
    budget_m = BUDGET_RE.search(text)
    budget = int(re.sub(r"[.,]", "", budget_m.group(1))) if budget_m else None
    rest = BUDGET_RE.sub(" ", text)  # remove the budget so "500.000" is not read as a time
    time_m = TIME_RE.search(rest)
    departure = f"{int(time_m.group(1)):02d}:{time_m.group(2)}" if time_m else None
    origins = find_all(CITY_ALIASES, rest)
    return {
        "destinations": find_all(env.LOCATION_ALIASES, rest),
        "styles": find_all(STYLE_ALIASES, rest),
        "origin": origins[0] if origins else None,
        "departure_time": departure,
        "budget": budget,
    }


def recommend(styles: list[str], budget: int) -> list[dict]:
    """Rule R (step 2): rank by matching tags, then cheapest entry fee; keep the top 5."""
    found = env.search_destinations(styles, max_fee=budget)
    for d in found:
        d["score"] = len(set(d["styles"]) & set(styles))
    found.sort(key=lambda d: (-d["score"], d["entry_fee"], d["id"]))
    return found[:TOP_N]


def pick_ticket(origin: str, latest_arrival: str, budget: int, route_id: str) -> dict | None:
    """Rule 7: the cheapest ticket from origin that arrives by latest_arrival and fits the budget."""
    for ticket in env.search_transport("intercity", origin):      # cheapest first
        if ticket["arrive"] <= latest_arrival and budget_check("intercity", ticket["id"], route_id, budget)["ok"]:
            return ticket
    return None


def parse_choice(answer: str, shown: list[dict]) -> list[str]:
    """Rule P (step 3): '1, 3' picks from the shown list; names are matched with RapidFuzz.

    Names that are not in the database are silently ignored (a classical agent cannot
    tell the user what it did not recognise). At most MAX_STOPS places are kept.
    """
    chosen = []
    for n in NUMBER_RE.findall(answer):
        i = int(n) - 1
        if 0 <= i < len(shown) and shown[i]["name"] not in chosen:
            chosen.append(shown[i]["name"])
    for name in find_all(env.LOCATION_ALIASES, answer):
        if name not in chosen:
            chosen.append(name)
    return chosen[:MAX_STOPS]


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
    missing = [k for k in ("departure_time", "budget") if not p[k]]
    if not p["destinations"] and not p["styles"]:
        missing.append("destinations or style")
    if missing:  # Rule 0
        return finish(f"Rule 0: request incomplete, missing {', '.join(missing)}. Agent stops.", None, budget)

    # ---- Step 2: recommendation (Rule R) ------------------------------------
    shown: list[dict] = []
    if p["styles"]:
        shown = recommend(p["styles"], budget)
        tool_calls += 1
        log("Action", f"search_destinations({p['styles']}, max_fee={budget}) -> {len(shown)} shown")
        listing = "; ".join(f"{i}. {d['name']} {d['styles']} Rp{d['entry_fee']:,}"
                            for i, d in enumerate(shown, 1))
        log("Decision", f"Rule R: top {len(shown)} for {p['styles']}: {listing}")
        result.recommended_destinations = [d["name"] for d in shown]

    chosen = p["destinations"]
    route = None
    for round_no in range(1, MAX_ROUNDS + 1):
        # ---- Step 3: user chooses (Rule P) ------------------------------------
        if shown and (round_no > 1 or not chosen):
            question = "Pick destinations by number or name (max 4):" + "".join(
                f"\n  {i}. {d['name']} ({', '.join(d['styles'])}) Rp{d['entry_fee']:,}"
                for i, d in enumerate(shown, 1))
            answer = user.answer(question, 3)
            log("User", f"step 3: pick by number or name -> {answer!r}")
            chosen = parse_choice(answer, shown)
        elif round_no > 1:  # places came from the text, so ask for names again
            question = "Which destinations do you want instead? (names, max 4)"
            answer = user.answer(question, 3)
            log("User", f"step 3: {question} -> {answer!r}")
            chosen = parse_choice(answer, [])
        elif len(chosen) > MAX_STOPS:
            chosen = chosen[:MAX_STOPS]
        if not chosen:  # Rule 0
            return finish("Rule 0: no known destination was chosen. Agent stops.", None, budget)
        log("Decision", f"Rule P: chosen {chosen}")
        result.chosen_destinations = chosen

        # ---- Step 4: route (Rule 1) -----------------------------------------
        start = p["departure_time"]   # any time in the text; a classical agent does not know a "deadline"
        routes = env.get_routes(chosen, start)
        tool_calls += 1
        log("Action", f"get_routes({chosen}, {start}) -> {[(r['id'], r['distance_km']) for r in routes]}")
        if not routes:  # Rule 0
            return finish(f"Rule 0: no route covers {chosen}. Agent stops.", None, budget)
        route = min(routes, key=lambda r: r["distance_km"])
        log("Decision", f"Rule 1: shortest route {route['id']} ({route['distance_km']} km), "
                        f"finish {route['finish']}, local transport Rp{route['transport_cost']:,}")

        # ---- Step 5: user approves the route --------------------------------
        question = f"Route {route['id']} {' -> '.join(route['stops'])}, finish {route['finish']}. OK?"
        answer = user.answer(question, 5)
        log("User", f"step 5: {question} -> {answer!r}")
        if is_affirmative(answer):
            break
        if round_no == MAX_ROUNDS:  # Rule 6
            return finish(f"Rule 6: route rejected {MAX_ROUNDS} times. Agent stops.", route["id"], budget)
        log("Decision", "Rule 6: route rejected -> back to step 3")

    # ---- Step 6: final plan (Rules 7, 8, 2 and 3) ---------------------------
    ticket, local, ticket_cost = None, None, 0
    if p["origin"]:
        ticket = pick_ticket(p["origin"], start, budget, route["id"])
        tool_calls += 1
        log("Action", f"search_transport(intercity, {p['origin']}) -> arrive by {start}: "
                      f"{ticket['id'] if ticket else 'none'}")
        if ticket is None:  # Rule 7
            return finish(f"Rule 7: no ticket from {p['origin']} arrives by {start} within budget. "
                          "Agent stops.", route["id"], budget)
        # The tour starts when the ticket arrives, so the finish time (and hotel check-in) move with it.
        route = next(r for r in env.get_routes(chosen, ticket["arrive"]) if r["id"] == route["id"])
        local = env.search_transport("local", route_id=route["id"])[0]
        ticket_cost = ticket["price"]
        log("Decision", f"Rule 7: ticket {ticket['id']} {ticket['mode']} arrives {ticket['arrive']}, "
                        f"Rp{ticket_cost:,}; tour finishes {route['finish']}. Rule 8: local {local['id']} "
                        f"Rp{local['price']:,}")
    remaining = budget - committed_cost(route["id"]) - ticket_cost
    hotels = env.search_accommodations(max_price=remaining)
    tool_calls += 1
    log("Action", f"search_accommodations(max_price={remaining}) -> {[(h['id'], h['price']) for h in hotels]}")
    hotel = hotels[0] if hotels else None
    if hotel is None:  # Rule 3
        return finish(f"Rule 3: no accommodation within budget (Rp{remaining:,} left). Agent stops.",
                      route["id"], budget)
    planned = committed_cost(route["id"]) + ticket_cost + hotel["price"]
    log("Decision", f"Rule 2: cheapest hotel within budget {hotel['id']} {hotel['name']} "
                    f"Rp{hotel['price']:,}; planned total Rp{planned:,} of Rp{budget:,}")

    # ---- Step 7: user approves the final plan -------------------------------
    parts = ([f"ticket {ticket['id']}"] if ticket else []) + [route["id"], hotel["name"]]
    question = f"Final plan: {' + '.join(parts)}, total Rp{planned:,}. Book it?"
    answer = user.answer(question, 7)
    log("User", f"step 7: {question} -> {answer!r}")
    if not is_affirmative(answer):  # Rule 4
        return finish("Rule 4: user did not approve the final plan. Plan shown only, nothing booked.",
                      route["id"], budget)

    # ---- Step 8: booking, fixed order (Rules 4 and 5) -----------------------
    order = ([("intercity", ticket["id"])] if ticket else []) + ([("local", local["id"])] if local else []) \
        + [("hotel", hotel["id"])]
    for kind, item_id in order:
        if not budget_check(kind, item_id, route["id"], budget)["ok"]:   # the guard, before every booking
            return finish(f"Budget guard: {item_id} would exceed Rp{budget:,}. Agent stops.", route["id"], budget)
        if kind == "hotel":
            booking = env.book_accommodation(item_id, route["id"])
        else:
            booking = env.book_transport(item_id, route["id"])
        tool_calls += 1
        log("Action", f"book {kind} {item_id} -> {booking}")
        result.bookings.append({"type": kind, "id": item_id, "status": booking["status"],
                                "booking_id": booking.get("booking_id")})
        if booking["status"] != "confirmed":  # Rule 5
            return finish(f"Rule 5: booking failed ({booking['reason']}). Agent stops without retrying.",
                          route["id"], budget)

    # ---- Step 9: final report -----------------------------------------------
    return finish(f"Plan complete: {route['id']} finish {route['finish']}, {len(order)} bookings, "
                  f"total Rp{trip_total(route['id']):,} of Rp{budget:,}.", route["id"], budget)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1", help="world state: S1 H1 full, S5 all rooms free, ...")
    ap.add_argument("--interactive", action="store_true",
                    help="type the request and answer steps 3, 5 and 7 on the keyboard")
    ap.add_argument("--text", help='own request, e.g. "dari Jakarta, suka alam, 08:00, Rp500.000"')
    args = ap.parse_args()
    request = args.text
    if args.interactive and not request:
        request = input("Your request (Enter = the scenario's example sentence):\n> ").strip() or None
    run(args.scenario, args.interactive, text=request)
