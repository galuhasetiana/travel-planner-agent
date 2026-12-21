"""
agentic_ai/approval.py — the user's decisions at steps 3, 5 and 7 (Version C).
Owner: package 3.

This is a guard kept in code, not in the LLM's memory:
  - step 5 "yes" records approved_route, it never counts as step 7
  - step 7 is refused until a route is approved and the final plan has been searched
  - the loop refuses every book_* until final_approved is True
Rules: see "Kontrak antar-modul" in the blueprint. Tested in tests/test_approval.py.
"""

import environment as env
from common.scenarios import is_affirmative


class Approval:
    """Records the user's decisions. Rules: see 'Kontrak antar-modul' in the blueprint."""

    def __init__(self):
        self.chosen_destinations: list[str] = []
        self.approved_route: str | None = None
        self.final_plan_ready = False   # search_* called after step 5 approval
        self.final_approved = False

    def ask(self, args: dict, user) -> dict:
        """Handle ask_user(question, step, route_id). Refuses step 7 if the final plan is not ready."""
        step = args.get("step")
        if step == 7 and not self.approved_route:
            return {"error": "step 7 is refused: the user has not approved a route yet. Call ask_user "
                             "with step=5 and the route_id of your recommended route first"}
        if step == 7 and not self.final_plan_ready:
            return {"error": "step 7 is refused: there is no final plan yet. Call search_transport "
                             "(kind local, with the route_id) and search_accommodations first"}
        answer = user.answer(args.get("question", ""), step)
        if step == 5 and is_affirmative(answer):
            self.approved_route = args.get("route_id")
            self.final_plan_ready = False
        if step == 7 and is_affirmative(answer):
            self.final_approved = True
        return {"answer": answer}

    def observe(self, action: str) -> None:
        """Note that a search for the final plan happened after the route was approved."""
        if self.approved_route and action in ("search_accommodations", "search_transport"):
            self.final_plan_ready = True

    def summary(self) -> dict:
        """The facts the agent must never forget. Kept in code, re-sent to the LLM every call."""
        return {
            "chosen_destinations": self.chosen_destinations,
            "approved_route": self.approved_route,
            "final_plan_ready": self.final_plan_ready,
            "final_approved": self.final_approved,
            "bookings": [
                {k: b[k] for k in ("type", "item_id", "price", "status")}
                for b in env.snapshot()["bookings"]
            ],
        }
