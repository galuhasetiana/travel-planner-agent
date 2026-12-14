"""
llm/llm_app.py — Version B: LLM-only (multi-turn chat, no tools, no environment).
Owner: package 2.

Forbidden here: importing environment.py, defining tools, using the JSON `format` option.
"""

import argparse
import os

import ollama
from dotenv import load_dotenv

from common.scenarios import SCENARIOS
from llm.prompts import PROMPTS

load_dotenv()
MODEL = os.getenv("MODEL_NAME", "qwen2.5:7b")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0"))
SEED = int(os.getenv("SEED", "1"))
client = ollama.Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))


def chat(messages: list[dict]) -> str:
    reply = client.chat(model=MODEL, messages=messages,
                        options={"temperature": TEMPERATURE, "seed": SEED})
    return reply.message.content


def run(scenario: str, prompt_id: int) -> None:
    request = SCENARIOS[scenario]["input"]
    messages = [{"role": "user", "content": PROMPTS[prompt_id].format(request=request)}]
    print(chat(messages))
    # TODO final phase: continue the chat for steps 3, 5, 7 with scripted user turns
    #      (common.user.User), record claimed_booking, save with common.result.save(...)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1")
    ap.add_argument("--prompt", type=int, choices=[1, 2], default=1)
    args = ap.parse_args()
    run(args.scenario, args.prompt)
