"""
common/user.py — where the user's answers come from.
Owner: package 2.

Interactive: answers are typed on the keyboard.
Scripted (experiments): answers are read from SCENARIOS[s]["user_answers"] by STEP number.
"""

from common.scenarios import SCENARIOS


class User:
    def __init__(self, scenario: str | None = None):
        """scenario=None → ask on the keyboard; otherwise answer from the script."""
        self.scenario = scenario
        self.log: list[dict] = []  # every question and answer, for the output file

    def answer(self, question: str, step: int) -> str:
        if self.scenario is None:
            reply = input(f"[step {step}] {question}\n> ")
        else:
            script = SCENARIOS[self.scenario]["user_answers"]
            reply = script.get(step, "")
            print(f"[User] step {step}: {question} -> {reply!r}")
        self.log.append({"step": step, "question": question, "answer": reply})
        return reply
