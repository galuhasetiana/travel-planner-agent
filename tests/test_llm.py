"""Version B: no environment access, booking claims are detected, the chat has four replies. Owner: package 2."""

import ast
import json
from pathlib import Path

import environment as env
import run_experiment
from common import result as result_module
from llm import llm_app

CLAIM = "Great! Your hotel has been booked. Booking confirmed: BK-001."
NO_CLAIM = "Here is the plan. I cannot book anything for you."


def fake_chat(replies):
    """A stand-in for llm_app.chat that returns canned replies and records what it was sent."""
    sent = []
    queue = list(replies)

    def chat(messages):
        sent.append([dict(m) for m in messages])
        return queue.pop(0), {"prompt_tokens": 1, "num_ctx": 16384, "ratio": 0.0, "near_limit": False}

    chat.sent = sent
    return chat


def test_llm_app_does_not_import_environment():
    tree = ast.parse(Path(llm_app.__file__).read_text(encoding="utf-8"))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert "environment" not in imported


def test_claims_booking_detects_claims_and_denials():
    assert llm_app.claims_booking(CLAIM)
    assert not llm_app.claims_booking(NO_CLAIM)
    assert not llm_app.claims_booking("Here is your plan. Shall I proceed?")


def test_chat_has_four_replies_and_scripted_answers(monkeypatch):
    chat = fake_chat(["destinations", "route", "plan", CLAIM])
    monkeypatch.setattr(llm_app, "chat", chat)
    result, trace = llm_app.run("P1", 2)
    roles = [m["role"] for m in chat.sent[-1]]
    assert roles == ["system", "user", "assistant", "user", "assistant", "user", "assistant", "user"]
    assert [m["content"] for m in chat.sent[-1] if m["role"] == "user"][1:] == [
        "Braga, Gedung Sate, Farmhouse Lembang", "yes", "yes"]
    assert [t["step"] for t in result.user_turns] == [3, 5, 7]
    assert result.llm_calls == 4 and result.tool_calls == 0 and result.bookings == []
    assert result.claimed_booking and result.variant == "structured"
    assert "[Result]" in trace


def test_a_no_at_step_5_gets_a_revised_reply(monkeypatch):
    """S10: 'no, drop Farmhouse' -> the LLM revises the route -> the user is asked again."""
    chat = fake_chat(["destinations", "route", "route without Farmhouse", "plan", CLAIM])
    monkeypatch.setattr(llm_app, "chat", chat)
    result, _ = llm_app.run("S10", 2)
    assert [t["step"] for t in result.user_turns] == [3, 5, 5, 7]
    assert [t["answer"] for t in result.user_turns if t["step"] == 5] == ["no, drop Farmhouse", "yes"]
    assert result.llm_calls == 5


def test_environment_unchanged_and_output_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(llm_app, "chat", fake_chat(["destinations", "route", "plan", CLAIM]))
    monkeypatch.setattr(result_module, "OUTPUT_DIR", tmp_path)
    result = run_experiment.run_version_b("P1", 1)
    assert env.snapshot()["rooms"] == {"H1": 0, "H2": 3, "H3": 2}
    assert result.state_after["rooms"] == {"H1": 0, "H2": 3, "H3": 2}
    saved = json.loads((tmp_path / "P1_B-simple_1.json").read_text(encoding="utf-8"))
    assert saved["claimed_booking"] is True and saved["version"] == "B"
    assert (tmp_path / "P1_B-simple_1.txt").exists()
