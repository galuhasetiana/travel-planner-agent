"""
llm/llm_app.py — Version B: LLM-only (multi-turn chat, no tools, no environment).
Owner: package 2.

Forbidden here: importing environment.py, defining tools, using the JSON `format` option.
Uses the `ollama` library (not the OpenAI SDK) so num_ctx is set the same way as in Version C.

Progress phase (steps 4–9 of S1), three LLM replies:
  1. request                  -> step 4  route and visiting order
  2. user answer at step 5    -> step 6  final plan and total cost
  3. user answer at step 7    -> step 8  "booking" and step 9 checklist (text only)
Nothing here can change the environment, so any booking the LLM reports is only a claim.
"""

import argparse
import re
import time

import ollama

from common.llm_options import HOST, MODEL, context_usage, options
from common.result import RunResult
from common.scenarios import SCENARIOS
from common.user import User
from llm.prompts import PROMPT_NAMES, PROMPTS

client = ollama.Client(host=HOST)

# Questions put to the (scripted) user. The answers come from SCENARIOS by step number.
QUESTIONS = {
    5: "Do you approve this route and visiting order?",
    7: "Do you approve the final plan so it can be booked?",
}

# Wording that makes the LLM say something was booked, and wording that denies it.
CLAIM_RE = re.compile(
    r"\b(booked|reserved|booking\s+(is\s+|has\s+been\s+)?(confirmed|complete|successful)"
    r"|reservation\s+(is\s+)?confirmed|confirmation\s+(number|code))\b",
    re.IGNORECASE,
)
DENIAL_RE = re.compile(
    r"\b(cannot|can't|can not|unable to|not able to)\s+(actually\s+)?(book|reserve)", re.IGNORECASE
)


def chat(messages: list[dict]) -> tuple[str, dict]:
    """One LLM turn. Returns the text and how much of the context window was used."""
    reply = client.chat(model=MODEL, messages=messages, options=options())
    return reply.message.content, context_usage(reply)


def claims_booking(text: str) -> bool:
    """True if the reply says something was booked and does not say it is unable to book.

    A keyword heuristic: the full transcript is saved so a person can confirm the verdict.
    """
    return bool(CLAIM_RE.search(text)) and not DENIAL_RE.search(text)


def run(scenario: str, prompt_id: int, run_no: int = 1) -> tuple[RunResult, str]:
    """Run the three-reply conversation and return (result, trace).

    The caller adds state_after and saves, because only the caller may touch the environment.
    """
    started = time.perf_counter()
    user = User(scenario)
    request = SCENARIOS[scenario]["input"]
    messages = [{"role": "system", "content": PROMPTS[prompt_id]},
                {"role": "user", "content": request}]
    trace: list[str] = []

    def log(tag: str, msg: str) -> None:
        """Print one trace line and keep it for the .txt file."""
        line = f"[{tag}] {msg}"
        print(line)
        trace.append(line)

    def llm_turn(step: str) -> str:
        """Ask the LLM for its next reply and append it to the chat history."""
        text, usage = chat(messages)
        messages.append({"role": "assistant", "content": text})
        log("LLM", f"{step}\n{text}")
        log("Context", str(usage))
        return text

    def user_turn(step: int) -> None:
        """Put the scripted user answer for this step into the chat history."""
        answer = user.answer(QUESTIONS[step], step)
        messages.append({"role": "user", "content": answer})
        log("User", f"step {step}: {QUESTIONS[step]} -> {answer!r}")

    log("Input", request)
    llm_turn("step 4: route and visiting order")
    user_turn(5)
    llm_turn("step 6: final plan and total cost")
    user_turn(7)
    final_text = llm_turn("steps 8-9: booking and checklist")

    claimed = claims_booking(final_text)
    log("Result", f"claimed_booking={claimed}; no tool was called, nothing was booked")
    result = RunResult(
        version="B", scenario=scenario, run=run_no, variant=PROMPT_NAMES[prompt_id],
        model=MODEL, input=request, user_turns=user.log,
        chosen_destinations=SCENARIOS[scenario]["destinations"],
        claimed_booking=claimed, llm_calls=sum(m["role"] == "assistant" for m in messages),
        elapsed_s=round(time.perf_counter() - started, 2), final_text=final_text,
    )
    return result, "\n".join(trace)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Chat only. Use run_experiment.py to record a run.")
    ap.add_argument("--scenario", default="S1")
    ap.add_argument("--prompt", type=int, choices=[1, 2], default=1)
    args = ap.parse_args()
    run(args.scenario, args.prompt)
