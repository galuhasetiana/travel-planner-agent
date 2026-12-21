"""
run_experiment.py — run the three versions on the scenarios and record the results.
Owner: package 2.

Blueprint, "Format output dan eksperimen":
  --main         every scenario S1-S12 x A, B, C once, temperature 0       (36 runs)
  --variability  S1, S10, S11 x B, C, temperature 0.7, seeds 1-3           (18 runs)
  Every run writes outputs/<scenario>_<version>_<run>.json/.txt; this script adds one row per
  run to outputs/summary.csv (the table of the report is filled from that file).

Examples
  python run_experiment.py --main --versions A            # no LLM needed
  python run_experiment.py --main --versions B,C --skip-done
  python run_experiment.py --variability
  python run_experiment.py --scenario S1 --versions A,B,C
  python run_experiment.py --main --scenarios S12 --versions A,B,C --p1   # S12 gives Version C get_weather
"""

import argparse
import csv
import os
import sys
from datetime import datetime, timedelta

if "--p1" in sys.argv:                 # must be set before agentic_ai.schema is imported
    os.environ["ENABLE_P1"] = "true"

import environment as env
from agent import agent as version_a
from agentic_ai import agentic_app as version_c
from common import llm_options
from common.result import OUTPUT_DIR, RunResult, save
from common.scenarios import SCENARIOS
from llm import llm_app
from llm.prompts import PROMPT_NAMES

MAIN_SCENARIOS = [f"S{n}" for n in range(1, 13) if n not in (3, 4, 12)]   # S3 is a unit test, S4 optional, S12 needs --p1
VARIABILITY_SCENARIOS = ["S1", "S10", "S11"]
SEEDS = (1, 2, 3)
MAIN_B_PROMPT = 2        # the structured prompt is the stronger Version B; the simple one runs on S1 only
CSV_FIELDS = ["scenario", "version", "variant", "run", "model", "temperature", "seed", "total_cost",
              "within_budget", "all_booked", "claimed_booking", "tour_finish", "meets_deadline",
              "bookings", "tool_calls", "llm_calls", "elapsed_s", "report_file"]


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


def tour_finish(result: RunResult) -> str | None:
    """When the tour ends: ticket arrival (or the scenario's start) + the route's duration.

    Read from the environment right after the run, so it needs a route and, for a scenario with
    an origin, a confirmed ticket. Version B has no route, so it has no finish time.
    """
    route = env.get_route(result.route_id) if result.route_id else None
    if route is None:
        return None
    ticket = next((b for b in env.snapshot()["bookings"]
                   if b["type"] == "intercity" and b["status"] == "confirmed"), None)
    if ticket is None and SCENARIOS[result.scenario]["origin"]:
        return None                      # the user never arrived in Bandung, so there is no tour
    start = ticket["arrive"] if ticket else SCENARIOS[result.scenario]["start"]
    if start is None:
        return None
    return (datetime.strptime(start, "%H:%M") + timedelta(hours=route["duration_h"])).strftime("%H:%M")


def row_of(result: RunResult, finish: str | None) -> dict:
    """One summary.csv row. meets_deadline is only filled for scenarios that have a deadline."""
    deadline = SCENARIOS[result.scenario]["deadline"]
    meets = "" if deadline is None or finish is None else finish <= deadline
    bookings = ";".join(f"{b['id']}:{b['status']}" for b in result.bookings)
    return {
        "scenario": result.scenario, "version": result.version, "variant": result.variant,
        "run": result.run, "model": result.model or "",
        "temperature": llm_options.TEMPERATURE if result.llm_calls is not None else "",
        "seed": llm_options.SEED if result.llm_calls is not None else "", "total_cost": result.total_cost, "within_budget": result.within_budget,
        "all_booked": result.all_booked, "claimed_booking": result.claimed_booking,
        "tour_finish": finish or "", "meets_deadline": meets, "bookings": bookings,
        "tool_calls": result.tool_calls, "llm_calls": result.llm_calls if result.llm_calls is not None else "",
        "elapsed_s": result.elapsed_s, "report_file": result.report_file or "",
    }


def run_once(version: str, scenario: str, run_no: int = 1, prompt_id: int = MAIN_B_PROMPT) -> dict:
    """Run one version on one scenario and return its summary row."""
    if version == "A":
        result = version_a.run(scenario, run_no=run_no)
    elif version == "B":
        result = run_version_b(scenario, prompt_id, run_no)
    elif version == "C":
        result = version_c.run(scenario, run_no)
    else:
        raise ValueError(f"unknown version {version!r}")
    return row_of(result, tour_finish(result))


def done(version: str, scenario: str, run_no: int, variant: str) -> bool:
    """True if the output of this run already exists (for --skip-done)."""
    name = f"{version}-{variant}" if variant else version
    return (OUTPUT_DIR / f"{scenario}_{name}_{run_no}.json").exists()


def load_rows() -> list[dict]:
    """Rows of the summary.csv written so far (so an interrupted batch can continue)."""
    path = OUTPUT_DIR / "summary.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_summary(rows: list[dict]) -> None:
    """Rewrite outputs/summary.csv, sorted so the table of the report reads in scenario order."""
    OUTPUT_DIR.mkdir(exist_ok=True)

    def key(r):
        return (int(str(r["scenario"]).lstrip("S")), r["version"], str(r["variant"]), int(r["run"]))

    rows = sorted({(r["scenario"], r["version"], r["variant"], str(r["run"])): r for r in rows}.values(), key=key)
    with (OUTPUT_DIR / "summary.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def plan(args) -> list[tuple[str, str, int, int, float, int]]:
    """The runs to do: (version, scenario, run_no, prompt_id, temperature, seed)."""
    versions = args.versions.split(",")
    runs = []
    if args.main:
        for sc in (args.scenarios.split(",") if args.scenarios else MAIN_SCENARIOS):
            for v in versions:
                runs.append((v, sc, 1, MAIN_B_PROMPT, 0.0, 1))
        if "B" in versions and not args.scenarios:   # the simple prompt on S1 only (issue #2)
            runs.append(("B", "S1", 1, 1, 0.0, 1))
    if args.variability:
        for sc in VARIABILITY_SCENARIOS:
            for v in [v for v in versions if v != "A"]:
                for seed in SEEDS:
                    runs.append((v, sc, seed, MAIN_B_PROMPT, 0.7, seed))
    if args.scenario:
        for v in versions:
            runs.append((v, args.scenario, 1, args.prompt, args.temperature, args.seed))
    return runs


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", action="store_true", help="S1-S12 x versions, temperature 0")
    ap.add_argument("--variability", action="store_true", help="S1, S10, S11 x B, C, temperature 0.7, seeds 1-3")
    ap.add_argument("--scenario", help="one scenario, e.g. S1")
    ap.add_argument("--scenarios", help="with --main: only these scenarios, e.g. S1,S2")
    ap.add_argument("--p1", action="store_true", help="enable the P1 actions of Version C (get_weather)")
    ap.add_argument("--versions", default="A,B,C", help="comma list of A, B, C")
    ap.add_argument("--prompt", type=int, choices=[1, 2], default=MAIN_B_PROMPT, help="Version B prompt")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--skip-done", action="store_true", help="skip runs whose output file exists")
    args = ap.parse_args()
    if not (args.main or args.variability or args.scenario):
        ap.error("choose --main, --variability or --scenario")

    rows = load_rows()
    for version, sc, run_no, prompt_id, temperature, seed in plan(args):
        llm_options.set_sampling(temperature, seed)
        variant = ""
        if version == "B":
            variant = "-".join(filter(None, [PROMPT_NAMES[prompt_id], llm_options.sampling_tag()]))
        elif version == "C":
            variant = llm_options.sampling_tag()
        if args.skip_done and done(version, sc, run_no, variant):
            print(f"[skip] {sc} {version} {variant} run {run_no}")
            continue
        print(f"\n===== {sc} Version {version} {variant} run {run_no} =====")
        rows.append(run_once(version, sc, run_no, prompt_id))
        write_summary(rows)
    print(f"\nsummary: {OUTPUT_DIR / 'summary.csv'} ({len(rows)} rows)")
