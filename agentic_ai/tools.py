"""
agentic_ai/tools.py — the bridge between the LLM's actions and environment.py (Version C).
Owner: package 3 (tools part).

The controller (agentic_app.py) decides WHETHER an action may run (user approval, budget);
this module only RUNS it, and never raises:
  - unknown action, missing or wrong arguments, unknown place names -> {"error": "..."}
    with a hint the LLM can act on, so the loop can continue
  - results are shortened (only the fields the LLM needs, at most MAX_ITEMS per list)
    so the context window does not fill up

Contract (blueprint, "Kontrak antar-modul"):
  run_tool(action, args, ctx=None) -> dict
  item_from(action, args)          -> ("hotel", "H2") | None
  check_budget(action, args, route_id, budget) -> budget_check result, or {"ok": False, "error"}
  describe_tools()                 -> text for the system prompt
ask_user and final_answer are handled by the controller, not here.
"""

import inspect
import re

from rapidfuzz import fuzz, process

import environment as env
from common.budget import budget_check
from common.report import generate_report

MAX_ITEMS = 5
MAX_STOPS = 4      # places in a one-day tour (same limit as Version A); every visiting order is computed
FUZZ_THRESHOLD = 85
TIME_RE = re.compile(r"^(\d{1,2})[:.](\d{2})$")


# ---------------------------------------------------------------------------
# Argument clean-up: accept what an LLM typically sends, explain what is wrong
# ---------------------------------------------------------------------------
class ToolArgError(ValueError):
    """Bad argument from the LLM. The message is sent back to it as the observation.

    unavailable lists place names that are not in the data; the controller makes sure the user hears about them.
    """

    def __init__(self, message: str, unavailable: list[str] | None = None):
        super().__init__(message)
        self.unavailable = unavailable or []


def _places(value) -> list[str]:
    """'Jalan Braga, gedung sate' or ['Braga', 'Gedung Sate'] -> official names."""
    if isinstance(value, str):
        value = [v for v in re.split(r",|\band\b|\bdan\b", value) if v.strip()]
    if not isinstance(value, list) or not value:
        raise ToolArgError("destinations must be a list of place names, e.g. [\"Braga\", \"Gedung Sate\"]")
    names, unknown = [], []
    for raw in value:
        key = re.sub(r"[^\w\s]", " ", str(raw).lower())   # "Jl. Braga" -> "jl  braga"
        key = " ".join(key.split())
        name = env.LOCATION_ALIASES.get(key)
        if name is None and str(raw).strip().upper() in env.DESTINATIONS:   # the LLM sometimes sends ids (D01)
            name = env.DESTINATIONS[str(raw).strip().upper()]["name"]
        if name is None and key:                           # small typo: "gedung sat"
            match = process.extractOne(key, env.LOCATION_ALIASES.keys(), scorer=fuzz.ratio)
            if match and match[1] >= FUZZ_THRESHOLD:
                name = env.LOCATION_ALIASES[match[0]]
        if name is None:
            unknown.append(str(raw).strip())
        elif not env.is_available(name):                   # osm mode: outside the map area
            unknown.append(f"{name} (outside the map area)")
        elif name not in names:
            names.append(name)
    if unknown:
        known = ", ".join(d["name"] for d in env.DESTINATIONS.values() if env.is_available(d["name"]))
        advice = (f"Next: call get_routes with only {names}, do not add other places, and say in the step 5 question "
                  "what is not available") if names else f"Use names from search_destinations: {known}"
        raise ToolArgError(f"unknown destination(s) {unknown}: not available. {advice}", unavailable=unknown)
    if len(names) > MAX_STOPS:
        raise ToolArgError(f"{len(names)} places are too many for one day (at most {MAX_STOPS}). Next: call get_routes "
                           "with only the places the user asked for")
    return names


def _time(value) -> str:
    """'8:00', '8.00', '08:00' -> '08:00'."""
    m = TIME_RE.match(str(value).strip())
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ToolArgError(f"departure_time must look like \"08:00\", got {value!r}")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def _money(value, field: str) -> int | None:
    """500000, '500000', 'Rp500.000' -> 500000; None stays None."""
    if value is None:
        return None
    digits = re.sub(r"[^\d]", "", str(value))
    if not digits:
        raise ToolArgError(f"{field} must be a number of rupiah, e.g. 440000, got {value!r}")
    return int(digits)


def _styles(value) -> list[str]:
    if isinstance(value, str):
        value = [v.strip() for v in value.split(",") if v.strip()]
    if not isinstance(value, list) or not value:
        raise ToolArgError("styles must be a list such as [\"alam\", \"budaya\"]")
    return [str(v).lower() for v in value]


# ---------------------------------------------------------------------------
# Shortening: what the LLM sees
# ---------------------------------------------------------------------------
def _short_list(items: list[dict], fields: tuple[str, ...]) -> dict:
    out = {"count": len(items), "items": [{k: i[k] for k in fields if k in i} for i in items[:MAX_ITEMS]]}
    if len(items) > MAX_ITEMS:
        out["note"] = f"showing the first {MAX_ITEMS} of {len(items)}"
    return out


def _search_destinations(styles, max_fee=None) -> dict:
    found = env.search_destinations(_styles(styles), _money(max_fee, "max_fee"))
    out = _short_list(found, ("id", "name", "styles", "entry_fee", "open", "close", "visit_h", "outdoor"))
    if not found:   # the LLM often guesses English tags; tell it the real ones instead of letting it invent places
        known = sorted({s for d in env.DESTINATIONS.values() for s in d["styles"]})
        out["note"] = f"no place matches. Valid styles: {known}. Retry with these, or max_fee null."
    return out


def _get_routes(destinations, departure_time) -> dict:
    routes = env.get_routes(_places(destinations), _time(departure_time))
    if not routes:
        return {"error": "no route found for these destinations"}
    out = _short_list(routes, ("id", "stops", "distance_km", "finish", "transport_cost"))
    out["note"] = (out.get("note", "") + "; " if "note" in out else "") + "sorted shortest first"
    return out


def _search_accommodations(max_price=None) -> dict:
    out = _short_list(env.search_accommodations(_money(max_price, "max_price")), ("id", "name", "price"))
    out["note"] = (out.get("note", "") + "; " if "note" in out else "") + \
        "sorted cheapest first; room availability is only known when booking"
    return out


def _book_accommodation(accommodation_id, route_id) -> dict:
    acc_id = str(accommodation_id).strip().upper()
    if acc_id not in env.ACCOMMODATIONS:
        raise ToolArgError(f"unknown accommodation_id {accommodation_id!r}; use an id from search_accommodations")
    return env.book_accommodation(acc_id, str(route_id).strip())


def _search_transport(kind, origin=None, route_id=None, arrive_by=None) -> dict:
    kind = str(kind).strip().lower()
    if kind not in ("intercity", "local"):
        raise ToolArgError(f'kind must be "intercity" (ticket to Bandung) or "local" (during the tour), got {kind!r}')
    if kind == "local" and (not route_id or env.get_route(str(route_id).strip()) is None):
        valid = list(env.LAST_ROUTES)[:MAX_ITEMS]
        raise ToolArgError("local transport is priced per km of a route: pass the route_id from get_routes, not "
                           f"{route_id!r}. " + (f"Valid route ids: {valid}" if valid else "Call get_routes first"))
    found = env.search_transport(kind, origin, str(route_id).strip() if route_id else None)
    if kind == "intercity" and arrive_by:       # only tickets that arrive in time
        limit = _time(arrive_by)
        found = [t for t in found if t["arrive"] <= limit]
    if kind == "intercity":
        out = _short_list(found, ("id", "mode", "depart", "arrive", "price"))
        out["note"] = "cheapest first; the tour starts when the ticket arrives; seats are only known when booking"
    else:
        out = _short_list(found, ("id", "mode", "price_per_km", "price"))
        out["note"] = "price = price_per_km × route distance"
    if not found:
        out["note"] = (f"no ticket from {origin!r}"
                       + (f" that arrives by {arrive_by}" if arrive_by else "") + "; try other arguments")
    return out


def _book_transport(transport_id, route_id=None) -> dict:
    t_id = str(transport_id).strip().upper()
    if t_id not in env.INTERCITY and t_id not in env.LOCAL:
        raise ToolArgError(f"unknown transport_id {transport_id!r}; use an id from search_transport")
    return env.book_transport(t_id, str(route_id).strip() if route_id else None)


def _get_weather(date, area) -> dict:
    """P1: the simulated forecast. Only offered to the LLM when ENABLE_P1=true."""
    return env.get_weather(str(date).strip(), str(area).strip().title())


TOOLS = {
    "get_weather": _get_weather,
    "search_destinations": _search_destinations,
    "get_routes": _get_routes,
    "search_transport": _search_transport,
    "search_accommodations": _search_accommodations,
    "book_transport": _book_transport,
    "book_accommodation": _book_accommodation,
    # generate_report needs the run context, see run_tool
}
CONTROLLER_ACTIONS = ("ask_user", "final_answer")

DESCRIPTIONS = {
    "search_destinations": "search_destinations(styles: list[str], max_fee: int | null) — places with a matching style tag",
    "get_routes": "get_routes(destinations: list[str], departure_time: \"HH:MM\") — every visiting order, shortest first",
    "search_transport": "search_transport(kind: \"intercity\" | \"local\", origin: str | null, route_id: str | null, arrive_by: \"HH:MM\" | null) — tickets to Bandung (arrive_by keeps only tickets that arrive in time), or local transport priced for a route (route_id required)",
    "search_accommodations": "search_accommodations(max_price: int | null) — hotels, cheapest first",
    "book_transport": "book_transport(transport_id: str, route_id: str | null) — books a ticket (T..) or local transport (L.., for the route) (only after step 7 is approved)",
    "book_accommodation": "book_accommodation(accommodation_id: str, route_id: str) — books one room (only after step 7 is approved)",
    "get_weather": "get_weather(date: str, area: str) — forecast for an area such as Lembang; lists the outdoor places there",
    "generate_report": "generate_report(route_id: str) — writes the final checklist from the real bookings",
    "ask_user": "ask_user(question: str, step: 3 | 5 | 7, route_id: str | null) — route_id is required at step 5",
    "final_answer": "final_answer(text: str) — ends the run",
}


def describe_tools(actions=None) -> str:
    """One line per action, for the system prompt (so prompt and code never disagree)."""
    actions = actions or DESCRIPTIONS.keys()
    return "\n".join(f"- {DESCRIPTIONS[a]}" for a in actions if a in DESCRIPTIONS)


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------
def run_tool(action: str, args: dict | None, ctx: dict | None = None) -> dict:
    """Run one action and return what the LLM should observe. Never raises.

    ctx (from the controller) is only needed by generate_report:
      {"scenario": "S1", "budget": 500000, "run_no": 1, "route_id": <approved route>}
    """
    args = dict(args or {})
    if action in CONTROLLER_ACTIONS:
        return {"error": f"{action} is handled by the controller, not by run_tool"}
    try:
        if action == "generate_report":
            ctx = ctx or {}
            route_id = args.get("route_id") or ctx.get("route_id")
            report = generate_report(ctx.get("scenario", "S1"), "C", route_id,
                                     ctx.get("budget") or 0, ctx.get("run_no", 1))
            return {"path": report["path"], "total": report["total"],
                    "items": [("[x] " if i["done"] else "[ ] ") + i["text"] for i in report["items"]]}

        fn = TOOLS.get(action)
        if fn is None:
            return {"error": f"unknown action {action!r}; choose one of {sorted(DESCRIPTIONS)}"}
        params = inspect.signature(fn).parameters
        missing = [p for p, spec in params.items()
                   if spec.default is inspect.Parameter.empty and args.get(p) in (None, "", [])]
        if missing:
            return {"error": f"{action} needs {missing}. Usage: {DESCRIPTIONS[action]}"}
        ignored = sorted(set(args) - set(params))
        result = fn(**{k: v for k, v in args.items() if k in params})
        if ignored and isinstance(result, dict):
            result = {**result, "ignored_args": ignored}
        return result
    except ToolArgError as e:
        return {"error": str(e), **({"unavailable": e.unavailable} if e.unavailable else {})}
    except Exception as e:  # last resort: the loop must never crash because of one tool call
        return {"error": f"{action} failed: {type(e).__name__}: {e}"}


def item_from(action: str, args: dict | None) -> tuple[str, str] | None:
    """(item_type, item_id) for budget_check, or None if the action is not a priced booking."""
    args = args or {}
    if action == "book_accommodation":
        acc_id = str(args.get("accommodation_id", "")).strip().upper()
        return ("hotel", acc_id) if acc_id in env.ACCOMMODATIONS else None
    if action == "book_transport":
        t_id = str(args.get("transport_id", "")).strip().upper()
        if t_id in env.INTERCITY:
            return ("intercity", t_id)
        if t_id in env.LOCAL:
            return ("local", t_id)
    return None


def check_budget(action: str, args: dict | None, route_id: str | None, budget: int) -> dict:
    """budget_check for a book_* action, without ever raising.

    ok=False with "error" means the booking cannot even be priced (unknown id, no approved route):
    the controller refuses it and sends the error back to the LLM.
    """
    item = item_from(action, args)
    if item is None:
        ids = sorted(env.ACCOMMODATIONS) if action == "book_accommodation" else sorted({*env.INTERCITY, *env.LOCAL})
        return {"ok": False, "error": f"cannot price {action} with {args}; valid ids: {ids}. Use one of them"}
    if not route_id or env.get_route(route_id) is None:
        return {"ok": False, "error": "no approved route from get_routes; approve a route at step 5 first"}
    return budget_check(item[0], item[1], route_id, budget)
