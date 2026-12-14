"""
agentic_ai/agentic_app.py — Version C: LLM agent in an observe → decide → act loop.
Owner: package 3.

The LLM chooses the next action; this controller runs it and enforces:
  - user approval per step (3, 5, 7) — recorded by Approval, never by the LLM
  - no book_* before step 7 is approved
  - budget_check before every book_*
  - at most MAX_STEPS steps
"""

import argparse
import os

import ollama
from dotenv import load_dotenv

import environment as env
from common.budget import budget_check
from common.scenarios import is_affirmative
from agentic_ai.schema import AgentStep

load_dotenv()
MODEL = os.getenv("MODEL_NAME", "qwen2.5:7b")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0"))
SEED = int(os.getenv("SEED", "1"))
MAX_STEPS = 20
client = ollama.Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))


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
        if step == 7 and not (self.approved_route and self.final_plan_ready):
            return {"error": "step 7 needs an approved route (step 5) and a final plan "
                             "(call search_accommodations / search_transport first)"}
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


def run(scenario: str) -> None:
    # TODO: system prompt (goal, 9 steps, actions + args, "never invent data",
    #       ask_user with step 3/5/7 and route_id at step 5, one JSON example)
    # TODO: loop as in the blueprint: ollama chat with format=AgentStep.model_json_schema(),
    #       validate, Approval.ask / refuse book_* / budget_check / TOOLS[...]
    # TODO: trace [Observe] [Decide] [Act] [User] [Result]; save with common.result.save(...)
    raise NotImplementedError("package 3")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1")
    args = ap.parse_args()
    run(args.scenario)
