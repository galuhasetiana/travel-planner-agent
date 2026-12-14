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
import json

import ollama

import environment as env
from common.budget import budget_check
from common.llm_options import HOST, MODEL, context_usage, options
from agentic_ai.approval import Approval
from agentic_ai.schema import AgentStep

MAX_STEPS = 20
KEEP_LAST_STEPS = 6   # steps kept in full when the history is trimmed
client = ollama.Client(host=HOST)


def build_messages(history: list[dict], approval: Approval, trim: bool) -> list[dict]:
    """Messages sent to the LLM.

    history = [system prompt, first user request, step messages...]. The full history is
    always saved to the output file; only what is SENT is trimmed. When trimming, the LLM
    gets the system prompt, the original request, a controller-written state summary, and
    the last KEEP_LAST_STEPS steps (assistant + tool message per step).
    """
    state = {"role": "user",
             "content": "CURRENT STATE (from the controller, always correct): "
                        + json.dumps(approval.summary(), ensure_ascii=False)}
    if not trim:
        return history + [state]
    head, steps = history[:2], history[2:]
    return head + [state] + steps[-KEEP_LAST_STEPS * 2:]


def run(scenario: str) -> None:
    # TODO: system prompt (goal, 9 steps, actions + args, "never invent data",
    #       ask_user with step 3/5/7 and route_id at step 5, one JSON example)
    # TODO: loop as in the blueprint: client.chat(model=MODEL, messages=build_messages(...),
    #       format=AgentStep.model_json_schema(), options=options()),
    #       validate, Approval.ask / refuse book_* / budget_check / TOOLS[...]
    # TODO: after each call, usage = context_usage(reply); log it as [Context];
    #       if usage["near_limit"]: trim = True for the following calls;
    #       if still near the limit after trimming: stop with a clear [Result] message
    # TODO: keep tool results short (only the fields the LLM needs, at most 5 items per list)
    # TODO: trace [Observe] [Decide] [Act] [User] [Result]; save with common.result.save(...)
    raise NotImplementedError("package 3")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1")
    args = ap.parse_args()
    run(args.scenario)
