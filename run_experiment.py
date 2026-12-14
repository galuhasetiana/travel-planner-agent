"""
run_experiment.py — run every version on every scenario and build outputs/summary.csv.
Owner: package 2.

Plan (see blueprint, "Format output dan eksperimen"):
- main runs: each scenario × A, B, C once, temperature 0
- variability: S1, S10, S11 × B, C, temperature 0.7, seed 1–3
- before 26 Dec: time one Version C run on S1 first
Every run: env.reset(scenario) → time.perf_counter() → run → save (common.result.save)
"""

if __name__ == "__main__":
    raise NotImplementedError("package 2")
