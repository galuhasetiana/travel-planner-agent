"""
common/llm_options.py — one place for Ollama settings, so Version B and C are configured the same.
Owner: package 2.

Context window: Ollama's default is small, and an over-long history may be cut without an
error in the API response. We therefore (1) set num_ctx explicitly, (2) record
prompt_eval_count on every call, and (3) let Version C trim its history (see agentic_app.py).
"""

import os

from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("MODEL_NAME", "qwen2.5:7b")
HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0"))
SEED = int(os.getenv("SEED", "1"))
NUM_CTX = int(os.getenv("NUM_CTX", "16384"))
TRIM_AT = 0.85  # start trimming history when the prompt uses more than 85% of num_ctx


def options() -> dict:
    """Options passed to every ollama.chat call in Version B and C."""
    return {"temperature": TEMPERATURE, "seed": SEED, "num_ctx": NUM_CTX}


def context_usage(reply) -> dict:
    """How much of the context window the last call used (log this in the trace)."""
    used = getattr(reply, "prompt_eval_count", None) or 0
    ratio = used / NUM_CTX
    return {"prompt_tokens": used, "num_ctx": NUM_CTX, "ratio": round(ratio, 3),
            "near_limit": ratio >= TRIM_AT}
