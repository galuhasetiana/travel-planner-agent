"""
agentic_ai/llm.py — the LLM call of Version C: ask for the next step and validate it.
Owner: package 3.

Contract used by agentic_app.py:
  next_step(messages) -> (AgentStep | None, error | None, usage)
  ask_json(messages, model_cls) -> (model | None, error | None, usage)   (request facts, request.py)
  assistant_msg(step) -> message dict for the history
  tool_msg(result)    -> message dict for the history

next_step never raises on a bad reply: broken JSON, an unknown action or a wrong field
type come back as an error text, which the loop sends to the LLM as an observation
(FR-C8). A failure of Ollama itself (not running, model missing) is NOT hidden.
"""

import json

import ollama
from pydantic import BaseModel, ValidationError

from agentic_ai.schema import ACTIONS, AgentStep
from common.llm_options import HOST, MODEL, context_usage, options

client = ollama.Client(host=HOST)
STEP_SCHEMA = AgentStep.model_json_schema()  # computed once, sent as `format` on every call


def extra_args() -> dict:
    """Extra chat() arguments: qwen3 has a thinking mode that must be off (blueprint: think=False)."""
    return {"think": False} if MODEL.startswith("qwen3") else {}


def describe_error(error: ValidationError) -> str:
    """Short, actionable text for the LLM: which field is wrong and why (not the full pydantic dump)."""
    problems = []
    for e in error.errors():
        field = ".".join(str(p) for p in e["loc"]) or "reply"
        problems.append(f"{field}: {e['msg']}")
    return ("invalid step (" + "; ".join(problems) + "). "
            f"Reply with one JSON object with keys thought, action, args. action is one of {list(ACTIONS)}.")


def next_step(messages: list[dict]) -> tuple[AgentStep | None, str | None, dict]:
    """Ask the LLM for its next step.

    Returns (step, None, usage) when the reply is valid, or (None, error_text, usage) when it is
    not. `usage` is the context-window use of this call (see common.llm_options.context_usage).
    """
    reply = client.chat(model=MODEL, messages=messages, format=STEP_SCHEMA, options=options(),
                        **extra_args())
    usage = context_usage(reply)
    try:
        return AgentStep.model_validate_json(reply.message.content), None, usage
    except ValidationError as e:
        return None, describe_error(e), usage


def ask_json(messages: list[dict], model_cls: type[BaseModel]) -> tuple[BaseModel | None, str | None, dict]:
    """One LLM call whose reply must follow model_cls (used to read the request's facts)."""
    reply = client.chat(model=MODEL, messages=messages, format=model_cls.model_json_schema(), options=options(),
                        **extra_args())
    usage = context_usage(reply)
    try:
        return model_cls.model_validate_json(reply.message.content), None, usage
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(str(p) for p in x['loc']) or 'reply'}: {x['msg']}" for x in e.errors())
        return None, f"invalid reply ({problems})", usage


def assistant_msg(step: AgentStep) -> dict:
    """History message for a step the LLM took (stored as the JSON it would have sent)."""
    return {"role": "assistant", "content": step.model_dump_json()}


def tool_msg(result: dict | str) -> dict:
    """History message for what the controller observed: a tool result (dict) or an error text (str)."""
    content = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)
    return {"role": "tool", "content": content}
