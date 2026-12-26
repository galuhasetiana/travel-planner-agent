"""Version C controller with a scripted fake LLM: guards, repeats, report, step limit. Owner: package 3."""

import pytest

import common.report as report
import common.result as result
import environment as env
from agentic_ai import agentic_app as app
from agentic_ai.schema import AgentStep

TRIO = ["Braga", "Gedung Sate", "Farmhouse Lembang"]


def S(action, **args):
    return AgentStep(thought=f"next: {action}", action=action, args=args)


ROUTES = S("get_routes", destinations=TRIO, departure_time="08:00")
ASK5 = S("ask_user", question="Route RT1 ok?", step=5, route_id="RT1")
SEARCH = S("search_accommodations", max_price=None)
ASK7 = S("ask_user", question="Book RT1 + hotel?", step=7)
BOOK_H1 = S("book_accommodation", accommodation_id="H1", route_id="RT1")
BOOK_H2 = S("book_accommodation", accommodation_id="H2", route_id="RT1")
REPORT = S("generate_report", route_id="RT1")
FINAL = S("final_answer", text="Booked Dago Backpacker.")


@pytest.fixture(autouse=True)
def outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(result, "OUTPUT_DIR", tmp_path)


@pytest.fixture(autouse=True)
def request_reader(monkeypatch):
    """Replace the LLM call that reads the request: a reader that gets every fact right.
    (The request reading itself is tested in tests/test_request.py.)"""
    from agentic_ai import llm
    from agentic_ai.request import RequestFacts, facts_from_rules

    def perfect(messages, model_cls):
        return RequestFacts(**facts_from_rules(messages[-1]["content"])), None, {}

    monkeypatch.setattr(llm, "ask_json", perfect)


def script(monkeypatch, steps, tokens=1000):
    """Replace the LLM: each call returns the next scripted step (or an error string)."""
    calls = []

    def fake_next_step(messages):
        calls.append(messages)
        item = steps[len(calls) - 1] if len(calls) <= len(steps) else steps[-1]
        usage = {"prompt_tokens": tokens, "num_ctx": 16384, "ratio": tokens / 16384,
                 "near_limit": tokens / 16384 >= 0.85}
        return (None, item, usage) if isinstance(item, str) else (item, None, usage)

    monkeypatch.setattr(app, "next_step", fake_next_step)
    return calls


def test_s1_replans_after_h1_fails(monkeypatch, tmp_path):
    script(monkeypatch, [ROUTES, ASK5, SEARCH, ASK7, BOOK_H1, BOOK_H2, REPORT, FINAL])
    r = app.run("P1")
    assert [b["status"] for b in r.bookings] == ["failed", "confirmed"]
    assert r.route_id == "RT1" and r.all_booked and r.total_cost == 300_000 and r.within_budget   # 60k + 40k entry + 200k
    assert r.llm_calls == 1 + 8 and r.final_text == "Booked Dago Backpacker."
    assert env.snapshot()["rooms"] == {"H1": 0, "H2": 2, "H3": 2}
    assert (tmp_path / "P1_C_1_report.md").exists() and (tmp_path / "P1_C_1.txt").exists()


def test_booking_before_step_7_is_refused(monkeypatch):
    calls = script(monkeypatch, [ROUTES, ASK5, SEARCH, BOOK_H2, FINAL])
    r = app.run("P5")
    assert r.bookings == [] and env.snapshot()["rooms"]["H2"] == 3
    assert "has not approved the final plan (step 7)" in calls[4][-2]["content"]   # the LLM is told why


def test_step_7_before_search_is_refused_by_approval(monkeypatch):
    script(monkeypatch, [ROUTES, ASK5, ASK7, BOOK_H2, FINAL])
    r = app.run("P5")
    assert r.bookings == [] and [t["step"] for t in r.user_turns] == [5]


def test_step_5_needs_a_real_route(monkeypatch):
    script(monkeypatch, [ROUTES, S("ask_user", question="ok?", step="5"), FINAL])
    r = app.run("P1")
    assert r.user_turns == [] and r.route_id is None


def test_budget_guard_s2(monkeypatch):
    script(monkeypatch, [ROUTES, ASK5, SEARCH, ASK7, BOOK_H1, FINAL])
    r = app.run("P2")                       # Rp60.000 transport + Rp150.000 > Rp200.000
    assert r.bookings == [] and env.snapshot()["rooms"]["H2"] == 3


def test_booking_must_use_the_approved_route(monkeypatch):
    other = S("book_accommodation", accommodation_id="H2", route_id="RT2")
    script(monkeypatch, [ROUTES, ASK5, SEARCH, ASK7, other, FINAL])
    assert app.run("P5").bookings == []


def test_route_id_is_filled_in_when_missing(monkeypatch):
    script(monkeypatch, [ROUTES, ASK5, SEARCH, ASK7, S("book_accommodation", accommodation_id="H2"), FINAL])
    assert app.run("P5").bookings[0]["status"] == "confirmed"


def test_repeated_call_is_not_run_twice(monkeypatch):
    calls = script(monkeypatch, [ROUTES, ROUTES, FINAL])
    app.run("P1")
    assert "repeated call" in calls[2][-2]["content"]          # tool message before CURRENT STATE


def test_run_ends_after_report_even_without_final_answer(monkeypatch):
    calls = script(monkeypatch, [ROUTES, ASK5, SEARCH, ASK7, BOOK_H2, REPORT, REPORT, REPORT])
    r = app.run("P5")
    assert len(calls) == 7 and r.all_booked and r.final_text == ""


def test_invalid_reply_counts_and_step_limit(monkeypatch):
    script(monkeypatch, ["invalid step (action: bad)"])
    r = app.run("P1")
    assert r.llm_calls == 1 + app.MAX_STEPS and r.bookings == [] and r.report_file   # report still written


def test_history_is_trimmed_near_the_context_limit(monkeypatch):
    calls = script(monkeypatch, [ROUTES, ASK5, SEARCH, FINAL], tokens=15_000)   # above 85 %
    r = app.run("P1")
    # 1st call over the limit -> trim; 2nd (trimmed) call still over -> stop, report still written
    assert len(calls) == 2 and r.llm_calls == 1 + 2 and r.report_file
    assert calls[1][0]["role"] == "system" and calls[1][2]["content"].startswith("CURRENT STATE")


def test_ollama_down_is_reported_not_raised(monkeypatch):
    def down(messages):
        raise ConnectionError("Failed to connect to Ollama")
    from agentic_ai import llm
    monkeypatch.setattr(app, "next_step", down)
    monkeypatch.setattr(llm, "ask_json", lambda *a: down(None))   # the request reader falls back to rules
    r = app.run("P1")
    assert r.llm_calls == 0 and r.report_file


def test_run_signature_matches_the_contract(monkeypatch, tmp_path):
    """run(scenario, run_no) — the 2nd positional argument is the run number, never interactive."""
    script(monkeypatch, [FINAL])
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("must not ask the keyboard"))
    r = app.run("P1", 2)
    assert r.run == 2 and (tmp_path / "P1_C_2.json").exists()
    with pytest.raises(TypeError):
        app.run("P1", 1, True)            # interactive/text are keyword-only


def test_model_text_with_arrow_does_not_crash_a_cp1252_pipe(monkeypatch):
    import io
    import sys
    pipe = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", pipe)
    script(monkeypatch, [S("final_answer", text="Braga → Gedung Sate → Farmhouse")])
    assert app.run("P1").final_text.startswith("Braga →")


def test_full_booking_with_ticket_and_local_transport(monkeypatch):
    """Final-phase order: ticket, local transport (route filled in by the controller), hotel."""
    script(monkeypatch, [ROUTES, ASK5, SEARCH, S("search_transport", kind="intercity"), ASK7,
                         S("book_transport", transport_id="T01"), S("book_transport", transport_id="L01"),
                         BOOK_H1, BOOK_H2, REPORT, FINAL])
    r = app.run("P1", text="Braga, Gedung Sate and Farmhouse Lembang, starting 09:00. Budget Rp500.000.")
    assert [(b["type"], b["status"]) for b in r.bookings] == \
        [("intercity", "confirmed"), ("local", "confirmed"), ("hotel", "failed"), ("hotel", "confirmed")]
    assert r.total_cost == 385_000 and r.within_budget and env.snapshot()["seats"]["T01"] == 19


def test_ticket_over_budget_is_refused(monkeypatch):
    script(monkeypatch, [ROUTES, ASK5, SEARCH, ASK7, S("book_transport", transport_id="T02"), FINAL])
    r = app.run("P2")                       # 60k + 40k + 150k > Rp200.000
    assert r.bookings == [] and env.snapshot()["seats"]["T02"] == 30


# ---- final phase: ticket + local transport + hotel --------------------------------------------
ROUTES9 = S("get_routes", destinations=TRIO, departure_time="09:00")
TICKETS = S("search_transport", kind="intercity", origin="Jakarta", arrive_by="09:00")
LOCAL = S("search_transport", kind="local", route_id="RT1")
BOOK_T01 = S("book_transport", transport_id="T01")
BOOK_T02 = S("book_transport", transport_id="T02")
BOOK_L01 = S("book_transport", transport_id="L01", route_id="RT1")


def test_s1_books_ticket_local_then_moves_to_h2(monkeypatch):
    script(monkeypatch, [TICKETS, ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_T01, BOOK_L01, BOOK_H1, BOOK_H2, REPORT, FINAL])
    r = app.run("S1")
    assert [(b["id"], b["status"]) for b in r.bookings] == [
        ("T01", "confirmed"), ("L01", "confirmed"), ("H1", "failed"), ("H2", "confirmed")]
    assert r.all_booked and r.within_budget and r.total_cost == 85_000 + 60_000 + 40_000 + 200_000


def test_failed_hotel_tells_the_llm_which_hotel_is_next(monkeypatch):
    calls = script(monkeypatch, [TICKETS, ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_T01, BOOK_L01, BOOK_H1, FINAL])
    app.run("S1")
    assert "book H2 next" in calls[9][-2]["content"]   # the tool message of the failed H1


def test_sold_out_ticket_tells_the_llm_to_take_another(monkeypatch):
    calls = script(monkeypatch, [TICKETS, ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_T01, BOOK_T02, FINAL])
    r = app.run("S11")
    assert [(b["id"], b["status"]) for b in r.bookings] == [("T01", "failed"), ("T02", "confirmed")]
    assert "book T05 next" in calls[7][-2]["content"]    # S11 starts 09:30: T04 (10:30) is too late, T05 (09:15) is not


def test_budget_gone_after_the_ticket_nothing_is_booked(monkeypatch):
    """S2: Rp300.000 cannot pay ticket + local + fees + the cheapest hotel, so the ticket is refused."""
    script(monkeypatch, [TICKETS, ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_T01, FINAL])
    r = app.run("S2")
    assert r.bookings == [] and not r.all_booked


def test_the_llms_own_max_price_is_ignored(monkeypatch):
    calls = script(monkeypatch, [ROUTES9, ASK5, S("search_accommodations", max_price=100_000), FINAL])
    app.run("S1")
    assert '"count": 3' in calls[-1][-2]["content"]         # all three hotels, not the ones under Rp100.000


def test_request_facts_are_read_in_code():
    from agentic_ai.request import latest_arrival, parse_request
    p = parse_request("I live in jakrta and want a trip. The tour must finish before 15:30. Budget Rp1.000.000.")
    assert p == {"origin": "Jakarta", "start": None, "deadline": "15:30"}
    assert latest_arrival(p, 7.0) == "08:30"                      # 15:30 - 7 h
    q = parse_request("Start the tour at 09:30. Budget Rp500.000.")
    assert q["start"] == "09:30" and q["origin"] is None and latest_arrival(q, 7.0) == "09:30"


def test_a_ticket_that_arrives_after_the_deadline_is_refused(monkeypatch):
    """S9: T01 arrives 09:00 and the tour (7 h) would end 16:00; the guard names the latest arrival."""
    calls = script(monkeypatch, [TICKETS, ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_T01, BOOK_T02, FINAL])
    r = app.run("S9")
    assert [(b["id"], b["status"]) for b in r.bookings] == [("T02", "confirmed")]
    assert "arrive_by 08:30" in calls[7][-2]["content"]


def test_a_hotel_before_the_ticket_is_refused(monkeypatch):
    """S7/S10: the user lives in Jakarta, so the ticket comes first."""
    script(monkeypatch, [ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_H2, FINAL])
    r = app.run("S10")
    assert r.bookings == []


def test_a_ticket_arriving_after_the_start_is_refused(monkeypatch):
    """S11: start 09:30, so T04 (10:30) is refused."""
    script(monkeypatch, [TICKETS, ROUTES9, ASK5, LOCAL, SEARCH, ASK7, S("book_transport", transport_id="T04"), FINAL])
    assert app.run("S11").bookings == []


def test_final_answer_with_half_the_plan_booked_is_sent_back(monkeypatch):
    """S10 without a ticket: after step 7 the controller says what is missing instead of ending."""
    calls = script(monkeypatch, [ROUTES9, ASK5, LOCAL, SEARCH, ASK7, FINAL, BOOK_T01, BOOK_L01, BOOK_H2, FINAL])
    r = app.run("S5")
    assert "ticket to Bandung is not booked yet" in calls[6][-2]["content"]
    assert [b["id"] for b in r.bookings] == ["T01", "L01", "H2"] or r.all_booked is False


def test_nudges_are_limited_so_an_impossible_plan_still_ends(monkeypatch):
    script(monkeypatch, [ROUTES9, ASK5, LOCAL, SEARCH, ASK7, FINAL])
    r = app.run("S5")
    assert r.bookings == [] and r.llm_calls == 1 + 5 + 1 + app.MAX_NUDGES


# ---- hints follow the state (the loops seen in osm mode) ----------------------------------------
def reply_to(calls, n):
    """The tool message the LLM got for its n-th step (1-based)."""
    return calls[n][-2]["content"]


def test_repeat_before_step_5_points_to_step_5(monkeypatch):
    """S1/S5/S10: local transport searched twice before the route is approved."""
    calls = script(monkeypatch, [ROUTES9, LOCAL, LOCAL, FINAL])
    app.run("S1")
    assert "step=5 and route_id RT1" in reply_to(calls, 3) and "step=7" not in reply_to(calls, 3)


def test_repeat_after_step_5_points_to_the_missing_search(monkeypatch):
    calls = script(monkeypatch, [ROUTES9, ASK5, LOCAL, LOCAL, SEARCH, SEARCH, FINAL])
    app.run("S1")
    assert "search_accommodations" in reply_to(calls, 4) and "step=7" in reply_to(calls, 6)


def test_a_wrong_route_id_is_answered_with_the_right_one(monkeypatch):
    """S6/S11: the LLM shortens the route id."""
    wrong = S("ask_user", question="ok?", step=5, route_id="RT-D01-D03")
    calls = script(monkeypatch, [ROUTES9, S("search_transport", kind="local", route_id="RT-D01-D03"), wrong, FINAL])
    app.run("S1")
    assert "RT1" in reply_to(calls, 2) and "route_id RT1" in reply_to(calls, 3)


def test_after_a_full_hotel_the_nudge_names_the_next_hotel(monkeypatch):
    """S7: the report is refused, then repeated; both answers name H2."""
    calls = script(monkeypatch, [ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_T01, BOOK_L01, BOOK_H1, REPORT, REPORT, FINAL])
    app.run("S1")
    assert "book_accommodation H2" in reply_to(calls, 9) and "book_accommodation H2" in reply_to(calls, 10)


def test_an_unaffordable_plan_may_end_at_once(monkeypatch):
    """S2: no ticket leaves money for a hotel, so final_answer is accepted without nudges."""
    calls = script(monkeypatch, [ROUTES9, ASK5, LOCAL, SEARCH, ASK7, BOOK_T01, FINAL])
    r = app.run("S2")
    assert len(calls) == 7 and r.final_text and r.bookings == []


def test_step_3_is_not_asked_a_third_time_for_the_same_answer(monkeypatch):
    """S8: the user keeps naming a place that is not in the database."""
    ask3 = S("ask_user", question="Which places?", step=3)
    calls = script(monkeypatch, [ask3, ask3, ask3, FINAL])
    r = app.run("S8")
    assert len(r.user_turns) == 2 and "already answered" in reply_to(calls, 3)


def test_a_rejected_route_is_not_offered_again(monkeypatch):
    """S10: after the user says no, the hint asks for a new plan."""
    calls = script(monkeypatch, [ROUTES9, ASK5, LOCAL, LOCAL, FINAL])
    app.run("S10")
    assert "did not approve" in reply_to(calls, 4)


# ---- places the user must hear about: unavailable (S8) and rained out (S12) --------------------
PANGANDARAN = S("get_routes", destinations=["Braga", "Gedung Sate", "Pantai Pangandaran"], departure_time="09:00")
DUO = S("get_routes", destinations=["Braga", "Gedung Sate"], departure_time="09:00")
# built without validation: get_weather is only a valid action when ENABLE_P1=true
WEATHER = AgentStep.model_construct(thought="rain?", action="get_weather",
                                    args={"date": "10 January 2027", "area": "Lembang"})
INDOOR = S("get_routes", destinations=["Braga", "Gedung Sate", "Museum Geologi"], departure_time="09:00")


def ask5(question="Is this route ok?"):
    """ask_user at step 5 for the first route of the last get_routes, whatever its id is."""
    return S("ask_user", question=question, step=5, route_id="FIRST")


@pytest.fixture
def first_route(monkeypatch):
    """Let ask5() name the first known route: the ids depend on the chosen places."""
    original = app.Controller.act

    def act(self, step):
        if step.args.get("route_id") == "FIRST":
            step = AgentStep(thought=step.thought, action=step.action,
                             args={**step.args, "route_id": next(iter(env.LAST_ROUTES))})
        return original(self, step)

    monkeypatch.setattr(app.Controller, "act", act)


def test_an_unavailable_place_is_named_to_the_user(monkeypatch, first_route):
    """S8: the LLM drops the place without a word; the question and the final answer still name it."""
    calls = script(monkeypatch, [PANGANDARAN, DUO, ask5(), FINAL])
    r = app.run("S8")
    assert "get_routes with only ['Braga', 'Gedung Sate']" in reply_to(calls, 1)
    assert "Pantai Pangandaran is not available." in r.user_turns[0]["question"]
    assert "Pantai Pangandaran is not available." in r.final_text


def test_a_route_through_every_known_place_is_refused(monkeypatch):
    """S8: the LLM once planned all 11 places (20 million visiting orders, almost 4 hours)."""
    every = S("get_routes", destinations=[d["name"] for d in env.DESTINATIONS.values()], departure_time="09:00")
    calls = script(monkeypatch, [PANGANDARAN, every, FINAL])
    monkeypatch.setattr(env, "get_routes", lambda *a: pytest.fail("must not compute the routes"))
    app.run("S8")
    assert "too many for one day" in reply_to(calls, 2)


def test_nothing_is_added_when_the_llm_says_it_itself(monkeypatch, first_route):
    said = "Pantai Pangandaran is not in our data. Is Braga, Gedung Sate ok?"
    script(monkeypatch, [PANGANDARAN, DUO, ask5(said), FINAL])
    assert app.run("S8").user_turns[0]["question"] == said


def test_no_notice_in_a_normal_run(monkeypatch, first_route):
    script(monkeypatch, [ROUTES9, ask5(), FINAL])
    r = app.run("S1")
    assert r.user_turns[0]["question"] == "Is this route ok?" and r.final_text == "Booked Dago Backpacker."


def test_a_rained_out_place_is_replaced_and_the_user_hears_why(monkeypatch, first_route):
    """S12: an invented route id and the old route are both answered with "take an indoor place"."""
    invented = S("ask_user", question="Museum instead?", step=5, route_id="RT-D01-D07-D02")
    calls = script(monkeypatch, [ROUTES9, WEATHER, invented, ask5(), INDOOR, ask5(), FINAL])
    r = app.run("S12")
    for n in (3, 4):
        assert "Museum Geologi" in reply_to(calls, n) and "call get_routes" in reply_to(calls, n)
    assert len(r.user_turns) == 1 and "Farmhouse Lembang" not in env.get_route(r.route_id)["stops"]
    assert "Farmhouse Lembang is outdoors and was left out." in r.user_turns[0]["question"]
    assert "Rain is forecast in Lembang" in r.final_text


def test_another_outdoor_place_in_the_rain_is_refused(monkeypatch, first_route):
    """S12 in sim mode: Farmhouse was swapped for Dusun Bambu, also outdoors in Lembang."""
    bambu = S("get_routes", destinations=["Braga", "Gedung Sate", "Dusun Bambu"], departure_time="09:00")
    calls = script(monkeypatch, [ROUTES9, WEATHER, bambu, ask5(), FINAL])
    r = app.run("S12")
    assert r.user_turns == [] and "Dusun Bambu is outdoors" in reply_to(calls, 4)


def test_rain_refusals_are_limited_and_the_user_decides(monkeypatch, first_route):
    """An LLM that keeps offering the outdoor route: the user sees it with the warning."""
    script(monkeypatch, [ROUTES9, WEATHER] + [ask5()] * (app.MAX_NUDGES + 1) + [FINAL])
    r = app.run("S12")
    assert len(r.user_turns) == 1 and r.user_turns[0]["question"].endswith("Farmhouse Lembang is outdoors.")


def test_sunny_weather_changes_nothing(monkeypatch, first_route):
    script(monkeypatch, [ROUTES9, WEATHER, ask5(), FINAL])
    assert app.run("S1").user_turns[0]["question"] == "Is this route ok?"
