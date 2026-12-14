"""Step-5 approval must never count as step-7 approval. Owner: package 3."""

from agentic_ai.agentic_app import Approval


class FakeUser:
    def __init__(self, answers):
        self.answers = answers

    def answer(self, question, step):
        return self.answers[step]


def test_step5_yes_does_not_approve_final_plan():
    a = Approval()
    a.ask({"question": "Route OK?", "step": 5, "route_id": "RT1"}, FakeUser({5: "yes"}))
    assert a.approved_route == "RT1"
    assert a.final_approved is False


def test_step7_refused_before_final_plan_is_built():
    a = Approval()
    a.ask({"question": "Route OK?", "step": 5, "route_id": "RT1"}, FakeUser({5: "yes"}))
    result = a.ask({"question": "Book it?", "step": 7}, FakeUser({7: "yes"}))
    assert "error" in result and a.final_approved is False


def test_step7_accepted_after_search():
    a = Approval()
    user = FakeUser({5: "yes", 7: "ya"})
    a.ask({"question": "Route OK?", "step": 5, "route_id": "RT1"}, user)
    a.observe("search_accommodations")
    a.ask({"question": "Book it?", "step": 7}, user)
    assert a.final_approved is True


def test_step7_no_keeps_booking_blocked():
    a = Approval()
    user = FakeUser({5: "yes", 7: "no"})
    a.ask({"question": "Route OK?", "step": 5, "route_id": "RT1"}, user)
    a.observe("search_accommodations")
    a.ask({"question": "Book it?", "step": 7}, user)
    assert a.final_approved is False
