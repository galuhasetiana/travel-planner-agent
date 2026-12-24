"""Version C reads the request with the LLM and validates it in code (agentic_ai/request.py)."""

import pytest

import agentic_ai.agentic_app as app
from agentic_ai import llm
from agentic_ai.request import RequestFacts, facts_from_rules, read_request
from agentic_ai.schema import AgentStep
from common import report, result
from common.scenarios import SCENARIOS


@pytest.fixture(autouse=True)
def outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(result, "OUTPUT_DIR", tmp_path)


def llm_says(monkeypatch, *replies):
    """Each LLM call returns the next reply: a dict (valid facts), a str (invalid reply) or an exception."""
    calls = []

    def fake(messages, model_cls):
        calls.append(messages)
        r = replies[min(len(calls), len(replies)) - 1]
        if isinstance(r, Exception):
            raise r
        return (None, r, {}) if isinstance(r, str) else (RequestFacts(**r), None, {})

    monkeypatch.setattr(llm, "ask_json", fake)
    return calls


def test_the_llm_reads_everyday_wording(monkeypatch):
    calls = llm_says(monkeypatch, {"origin": "Jakarta", "start": "08:30", "deadline": None, "budget": 700_000})
    facts, info = read_request("dari jakarta, jam setengah 9, dana 700rb, pengen yang adem-adem")
    assert facts == {"origin": "Jakarta", "start": "08:30", "deadline": None, "budget": 700_000}
    assert info["source"] == "llm" and info["llm_calls"] == 1
    assert calls[0][-1]["content"].startswith("dari jakarta")       # the request is the last message


def test_invalid_values_are_dropped_and_gaps_filled_from_the_patterns(monkeypatch):
    llm_says(monkeypatch, {"origin": "Surabaya", "start": "25:00", "deadline": None, "budget": 700})
    facts, info = read_request("dari jakarta, mulai 09:00, dana 700rb")
    assert facts == {"origin": "Jakarta", "start": "09:00", "deadline": None, "budget": 700_000}
    notes = " ".join(info["notes"])
    assert "not a city" in notes and "not a clock time" in notes and "not a plausible amount" in notes


def test_a_disagreement_keeps_the_llm_value_and_is_noted(monkeypatch):
    llm_says(monkeypatch, {"origin": "Jakarta", "start": "08:30", "deadline": None, "budget": 2_500_000})
    facts, info = read_request("dari Jakarta, setengah 9, dana 2 juta 500 ribu")
    assert facts["budget"] == 2_500_000                               # the patterns only see "2 juta"
    assert any("budget: LLM 2500000, patterns 2000000" in n for n in info["notes"])


def test_invalid_json_is_retried_then_the_patterns_are_used(monkeypatch):
    calls = llm_says(monkeypatch, "invalid reply (budget: not an int)")
    facts, info = read_request("Start the tour at 09:00. Budget Rp500.000.")
    assert len(calls) == 2 and info["source"] == "rules" and info["llm_calls"] == 2
    assert facts == {"origin": None, "start": "09:00", "deadline": None, "budget": 500_000}


def test_ollama_down_falls_back_to_the_patterns(monkeypatch):
    llm_says(monkeypatch, ConnectionError("Failed to connect to Ollama"))
    facts, info = read_request("dari Jakarta, jam 9, 1 juta")
    assert info == {"source": "rules", "llm_calls": 0, "notes": [info["notes"][0]]}
    assert facts == {"origin": "Jakarta", "start": "09:00", "deadline": None, "budget": 1_000_000}


def test_short_city_names():
    from agentic_ai.request import known_city
    assert known_city("dari jkt, mau wisata alam") == "Jakarta" and known_city("JKT") == "Jakarta"
    assert known_city("I like art") is None                       # no city hidden inside words


def test_the_patterns_give_the_old_facts_for_every_scenario():
    """Fallback check: the scenario sentences give the scenario's own start, deadline and budget."""
    for name, s in SCENARIOS.items():
        f = facts_from_rules(s["input"])
        assert (f["start"], f["deadline"], f["budget"]) == (s["start"], s["deadline"], s["budget"]), name


def final_only(monkeypatch):
    def fake_next_step(messages):
        usage = {"prompt_tokens": 100, "num_ctx": 16384, "ratio": 0.01, "near_limit": False}
        return AgentStep(thought="t", action="final_answer", args={"text": "done"}), None, usage
    monkeypatch.setattr(app, "next_step", fake_next_step)


def test_own_text_budget_is_never_replaced_by_the_scenarios(monkeypatch, capsys):
    """The old bug: "dana 700rb" was not found and the guard silently used S5's Rp1.000.000."""
    final_only(monkeypatch)
    llm_says(monkeypatch, {"origin": "Jakarta", "start": "09:00", "deadline": None, "budget": 700_000})
    r = app.run("S5", text="dari Jakarta, suka alam, jam 9, dana 700rb")
    assert "budget for the guard: Rp700,000" in capsys.readouterr().out
    assert r.llm_calls == 2                                          # 1 request reading + 1 step


def test_a_missing_budget_is_asked_not_guessed(monkeypatch, capsys):
    final_only(monkeypatch)
    llm_says(monkeypatch, {"origin": "Jakarta", "start": "09:00", "deadline": None, "budget": None},
             {"origin": None, "start": None, "deadline": None, "budget": 800_000})
    monkeypatch.setattr("builtins.input", lambda *a: "800 ribu aja")
    app.run("S5", interactive=True, text="dari Jakarta, suka alam, jam 9")
    out = capsys.readouterr().out
    assert "budget answer: '800 ribu aja' -> 800000" in out and "budget for the guard: Rp800,000" in out


def test_scripted_run_without_a_budget_books_nothing(monkeypatch, capsys):
    final_only(monkeypatch)
    llm_says(monkeypatch, {"origin": "Jakarta", "start": "09:00", "deadline": None, "budget": None})
    app.run("S5", text="dari Jakarta, suka alam, jam 9")
    assert "budget for the guard: unknown" in capsys.readouterr().out
