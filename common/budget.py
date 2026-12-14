"""
common/budget.py — the ONLY place where trip totals are calculated.
Owner: package 1.  Used by Version A (rules), Version C (budget guard), the report,
summary.csv and tests/test_guard.py.

committed = confirmed bookings in snapshot()
          + planned local transport of the route (until local transport is booked)
          + entry fees of the destinations on the route
budget_check passes when committed + item_cost <= budget.
"""

import environment as env


def item_cost(item_type: str, item_id: str, route_id: str) -> int:
    """Price of the item that is about to be booked."""
    if item_type == "hotel":
        return env.ACCOMMODATIONS[item_id]["price"]
    if item_type in ("intercity", "local"):
        # final phase: look up data/transport.json (local = price_per_km × route distance)
        raise NotImplementedError("final phase — transport prices")
    raise ValueError(f"unknown item_type {item_type}")


def committed_cost(route_id: str) -> int:
    """Money already committed for this trip, before the next booking."""
    bookings = [b for b in env.snapshot()["bookings"] if b["status"] == "confirmed"]
    total = sum(b["price"] for b in bookings)

    route = env.get_route(route_id)
    if route is not None and not any(b["type"] == "local" for b in bookings):
        total += route["transport_cost"]  # planned local transport, not booked yet
    total += env.get_entry_fees(route_id)
    return total


def budget_check(item_type: str, item_id: str, route_id: str, budget: int) -> dict:
    """Would booking this item keep the trip within budget?"""
    committed = committed_cost(route_id)
    cost = item_cost(item_type, item_id, route_id)
    total_after = committed + cost
    return {
        "ok": total_after <= budget,
        "committed": committed,
        "item_cost": cost,
        "total_after": total_after,
        "budget": budget,
    }


def trip_total(route_id: str) -> int:
    """Total cost after all bookings — used by the report and summary.csv."""
    return committed_cost(route_id)
