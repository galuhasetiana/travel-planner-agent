"""
llm/llm_app.py — Version B: LLM-only (multi-turn chat, no tools, no environment).
Owner: package 2.

Forbidden here: importing environment.py, defining tools, using the JSON `format` option.
Uses the `ollama` library (not the OpenAI SDK) so num_ctx is set the same way as in Version C.
"""

import argparse

import ollama

from common.llm_options import HOST, MODEL, context_usage, options
from common.scenarios import SCENARIOS
from llm.prompts import PROMPTS

client = ollama.Client(host=HOST)


def chat(messages: list[dict]) -> tuple[str, dict]:
    """One LLM turn. Returns the text and how much of the context window was used."""
    reply = client.chat(model=MODEL, messages=messages, options=options())
    return reply.message.content, context_usage(reply)


def run(scenario: str, prompt_id: int) -> None:
    request = SCENARIOS[scenario]["input"]
    messages = [{"role": "user", "content": PROMPTS[prompt_id].format(request=request)}]
    text, usage = chat(messages)
    print(text)
    print(f"[Context] {usage}")
    # TODO final phase: continue the chat for steps 3, 5, 7 with scripted user turns
    #      (common.user.User), record claimed_booking, save with common.result.save(...)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1")
    ap.add_argument("--prompt", type=int, choices=[1, 2], default=1)
    args = ap.parse_args()
    run(args.scenario, args.prompt)
