"""
common/user.py — where the user's answers come from.
Owner: package 2.

Interactive: answers are typed on the keyboard.
Scripted (experiments): answers are read from SCENARIOS[s]["user_answers"] by STEP number.
A step that can be asked more than once (back to step 3 after a rejected route) may hold a
list: the 1st question gets the 1st answer, the 2nd the 2nd, and the last one repeats.
The caller logs the question and answer in its own trace (tag [User]).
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
            script = SCENARIOS[self.scenario]["user_answers"].get(step, "")
            if isinstance(script, list):
                asked = sum(1 for turn in self.log if turn["step"] == step)
                reply = script[min(asked, len(script) - 1)] if script else ""
            else:
                reply = script
        self.log.append({"step": step, "question": question, "answer": reply})
        return reply
