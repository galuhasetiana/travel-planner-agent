"""Version C LLM layer: a broken reply becomes an error message, never a crash. Owner: package 3."""

import json
from types import SimpleNamespace

import pytest

from agentic_ai import llm
from agentic_ai.prompts import EXAMPLE_REPLY, NOT_YET_AVAILABLE, PROMPT_ACTIONS, SYSTEM_PROMPT
from agentic_ai.schema import AgentStep

VALID = json.dumps({"thought": "look up routes", "action": "get_routes",
                    "args": {"destinations": ["Braga"], "departure_time": "08:00"}})


class FakeClient:
    """Stand-in for ollama.Client: returns one canned reply and records the call."""

    def __init__(self, content, prompt_tokens=1000):
        self.reply = SimpleNamespace(message=SimpleNamespace(content=content),
                                     prompt_eval_count=prompt_tokens)
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return self.reply


def step_with(monkeypatch, content, **kw):
    """Run next_step against a fake client and return (result, client)."""
    fake = FakeClient(content, **kw)
    monkeypatch.setattr(llm, "client", fake)
    return llm.next_step([{"role": "user", "content": "hi"}]), fake


def test_valid_reply_gives_a_step_and_usage(monkeypatch):
    (step, error, usage), fake = step_with(monkeypatch, VALID)
    assert error is None and step.action == "get_routes"
    assert usage["prompt_tokens"] == 1000 and usage["near_limit"] is False
    assert fake.calls[0]["format"] == AgentStep.model_json_schema()   # JSON is forced by schema
    assert "num_ctx" in fake.calls[0]["options"]


@pytest.mark.parametrize("content", [
    "this is not json",
    "",
    '{"thought": "x", "action": "get_routes", "args": ',                 # cut off
    '{"thought": "x", "action": "fly_to_moon", "args": {}}',             # unknown action
    '{"thought": "x", "action": "get_routes"}',                          # args missing
    '{"thought": "x", "action": "get_routes", "args": "Braga"}',         # args not an object
    '["get_routes"]',                                                     # wrong top-level type
])
def test_broken_reply_gives_error_text_not_a_crash(monkeypatch, content):
    (step, error, usage), _ = step_with(monkeypatch, content)
    assert step is None and error.startswith("invalid step")
    assert usage["prompt_tokens"] == 1000                              # usage still reported
    assert "get_routes" in error                                       # error lists the valid actions


def test_near_limit_is_reported_even_for_a_broken_reply(monkeypatch):
    (_, _, usage), _ = step_with(monkeypatch, "oops", prompt_tokens=15000)
    assert usage["near_limit"] is True


def test_messages_for_history():
    step = AgentStep.model_validate_json(VALID)
    assert json.loads(llm.assistant_msg(step)["content"])["action"] == "get_routes"
    assert llm.tool_msg("invalid step: x") == {"role": "tool", "content": "invalid step: x"}
    assert llm.tool_msg({"note": "Rp60.000"})["content"] == '{"note": "Rp60.000"}'   # no \u escapes


def test_prompt_has_the_six_required_parts():
    p = SYSTEM_PROMPT
    assert "GOAL" in p and "budget" in p                                  # 1 goal
    assert all(f"\n{n}. " in p for n in range(1, 10))                     # 2 nine steps
    assert all(a in p for a in PROMPT_ACTIONS)                            # 3 every offered action listed
    assert not any(f"- {a}(" in p for a in NOT_YET_AVAILABLE)             #   unimplemented ones are not offered
    assert "Never invent data" in p                                       # 4 no invented data
    assert "ask_user with step=5" in p and "route_id" in p and "step=7" in p   # 5 approvals
    assert json.dumps(EXAMPLE_REPLY) in p                                 # 6 one JSON example


def test_prompt_example_is_a_valid_step():
    assert AgentStep.model_validate(EXAMPLE_REPLY).action == "get_routes"


def test_think_is_turned_off_only_for_qwen3(monkeypatch):
    monkeypatch.setattr(llm, "MODEL", "qwen3:8b")
    assert llm.extra_args() == {"think": False}
    monkeypatch.setattr(llm, "MODEL", "qwen2.5:7b")
    assert llm.extra_args() == {}
