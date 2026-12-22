"""Trimming the history must keep the system prompt, the request and the controller state."""

import environment as env
from agentic_ai.agentic_app import KEEP_LAST_STEPS, build_messages
from agentic_ai.approval import Approval


def make_history(n_steps):
    history = [{"role": "system", "content": "SYSTEM"}, {"role": "user", "content": "REQUEST"}]
    for i in range(n_steps):
        history += [{"role": "assistant", "content": f"step {i}"},
                    {"role": "tool", "content": f"result {i}"}]
    return history


def test_untrimmed_sends_everything_plus_state():
    env.reset("P1")
    msgs = build_messages(make_history(3), Approval(), trim=False)
    assert len(msgs) == 2 + 6 + 1 and "CURRENT STATE" in msgs[-1]["content"]


def test_trimmed_keeps_head_state_and_last_steps():
    env.reset("P1")
    a = Approval()
    a.approved_route = "RT1"
    msgs = build_messages(make_history(15), a, trim=True)
    assert msgs[0]["content"] == "SYSTEM" and msgs[1]["content"] == "REQUEST"
    assert '"approved_route": "RT1"' in msgs[2]["content"]
    assert len(msgs) == 3 + KEEP_LAST_STEPS * 2
    assert msgs[-1]["content"] == "result 14"
