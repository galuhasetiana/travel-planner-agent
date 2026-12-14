"""
run_experiment.py — run versions on scenarios and record the results.
Owner: package 2.

Progress phase: Version B on S1 with both prompt variations.
Final phase (see blueprint, "Format output dan eksperimen"):
- main runs: each scenario × A, B, C once, temperature 0
- variability: S1, S10, S11 × B, C, temperature 0.7, seed 1–3
- write outputs/summary.csv, one row per run
"""

import argparse

import environment as env
from common.result import RunResult, save
from llm import llm_app
from llm.prompts import PROMPT_NAMES


def run_version_b(scenario: str, prompt_id: int, run_no: int = 1) -> RunResult:
    """Run Version B once and prove from the environment that nothing changed.

    Version B never imports environment.py, so the reset and the before/after
    snapshots are taken here, around the run.
    """
    env.reset(scenario)
    before = env.snapshot()
    result, trace = llm_app.run(scenario, prompt_id, run_no)
    after = env.snapshot()

    result.state_after = {"rooms": after["rooms"], "seats": after["seats"]}
    unchanged = before == after
    trace += f"\n[State] environment unchanged after Version B: {unchanged}"
    print(f"[State] rooms={after['rooms']} bookings={after['bookings']} unchanged={unchanged}")
    save(result, trace)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1")
    ap.add_argument("--prompt", choices=["1", "2", "both"], default="both")
    args = ap.parse_args()
    ids = list(PROMPT_NAMES) if args.prompt == "both" else [int(args.prompt)]
    for pid in ids:
        run_version_b(args.scenario, pid)
