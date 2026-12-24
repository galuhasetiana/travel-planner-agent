# Travel Planning Assistant — Agent vs LLM-only vs Agentic AI

Group assignment for **Multiagent Systems & Agentic AI**.

The same travel-planning problem is solved three ways so the differences can be compared:

| Version | Folder | How it decides | Touches the environment? |
| --- | --- | --- | --- |
| A — Classical agent | `agent/` | Fixed rules + Dijkstra (NetworkX), regex + RapidFuzz for input (`common/text_rules.py`) | Yes, in a fixed order |
| B — LLM-only | `llm/` | Qwen via Ollama (`ollama` library), multi-turn chat, no tools | No |
| C — Agentic AI | `agentic_ai/` | Qwen reads the request (validated in code) and chooses the next tool in an observe → decide → act loop | Yes, order chosen by the LLM |

All three run the same 9-step flow:

1. User gives preferences (origin city, date, budget, travel style)
2. Agent recommends destinations
3. User picks destinations
4. Agent recommends the optimal route and visiting order
5. User approves or rejects (rejected → re-plan)
6. Agent gives the final plan (ticket, local transport, hotel, total cost)
7. User approves
8. Agent books with the user's permission
9. Agent gives a final checklist report

Team documents: [`docs/blueprint.md`](docs/blueprint.md) (decisions, contracts, data, tasks) and [`docs/prd.md`](docs/prd.md) (requirements). If they differ, the blueprint wins.

## Setup

Requirements: Python 3.11+, [Ollama](https://ollama.com) running on `localhost:11434`.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env

ollama pull qwen2.5:7b
```

No API key is needed. The LLM runs locally.

Context window: `NUM_CTX` in `.env` (default 16384) is used by Version B and C. Every call logs `prompt_eval_count`; Version C trims its history above 85% of the window and keeps the important state (approvals, bookings) in code. Raise to 32768 only if `ollama ps` still shows 100% GPU.

## Run

Scenarios live in `common/scenarios.py`: `S1`-`S12` are the final scenarios (the user lives in Jakarta, so every plan has an intercity ticket, local transport and a hotel); `P1`, `P2`, `P5`, `P6` are the progress-phase ones (named places, no ticket).

```bash
python -m agent.agent --scenario S1                    # Version A (no Ollama needed)
python -m llm.llm_app --scenario S1 --prompt 2         # Version B chat only (1 = simple, 2 = structured)
python -m agentic_ai.agentic_app --scenario S1         # Version C
python -m agentic_ai.agentic_app --scenario S1 --interactive   # answer steps 3, 5 and 7 yourself

python run_experiment.py --main --versions A           # S1-S12 x version, temperature 0 (A needs no LLM)
python run_experiment.py --main --versions B,C --skip-done
python run_experiment.py --main --scenarios S12 --versions A,B,C --p1   # S12: Version C gets get_weather
python run_experiment.py --variability                 # S1, S10, S11 x B, C, temperature 0.7, seeds 1-3
pytest                                                 # unit tests
```

**Your own request** (`--text "..."`, or type it with `--interactive`): the scenario then only sets the world (which rooms and seats are free). Version C lets the LLM read origin, start time, finish deadline and budget, so everyday wording works ("dari Jakarta, jam setengah 9, dana 700rb"); code validates the values, fills a gap from the fixed patterns in `common/text_rules.py`, notes any disagreement as `[Check]` in the trace, and asks for the budget if there is none (it never takes the scenario's). Version A only has those fixed patterns: `Rp800.000`, `1 juta`, `700rb`, `750k`, `09:00`, `jam 9`, `setengah 9`, `jam 2 siang`, `9am`; anything else (e.g. "habis subuh") is not understood and Rule 0 stops.

```bash
python -m agent.agent --scenario S5 --text "dari Jakarta, suka alam, jam setengah 9, dana 700rb"
python -m agentic_ai.agentic_app --scenario S1 --interactive --text "dari jkt, mau wisata alam, mulai jam 9 pagi, budget 1 juta"
```

Every run writes `outputs/<scenario>_<version>_<run>.json` (result), `.txt` (trace), `_report.md` (checklist), `.ics` (calendar) and `_email.txt` (email, never sent). `run_experiment.py` adds one row per run to `outputs/summary.csv`. One Version C run takes about 4-8 minutes on a CPU-only laptop, so the full matrix needs a few hours; `--skip-done` resumes an interrupted batch. Laptop, model, temperature and seed of the reported results are listed in `docs/results/final/README.md`.

## Project structure

```
docs/                   blueprint.md (how we work) and prd.md (requirements)
environment.py          shared data + tools (used by A and C, never by B)
data/                   hotels, destinations, transport, OSM graph (final phase)
scripts/                one-off script to build data from OpenStreetMap
agent/                  Version A
llm/                    Version B
agentic_ai/             Version C
common/                 scenarios, user answers, budget check, report, output format
tests/                  unit tests
outputs/                run results (not committed except for the report)
run_experiment.py       runs every version on every scenario
```

## Team and work packages

| Package | Scope | Branch |
| --- | --- | --- |
| 1 | `environment.py`, `common/budget.py`, data, Version A | `feat/env-agent` |
| 2 | Version B, `common/` (scenarios, user, report, result), `run_experiment.py` | `feat/llm` |
| 3 | Version C, approval, tests | `feat/agentic` |

Git rules: `main` must always run. Work on your package branch and merge through a pull request reviewed by another member. Never commit `.env`.

## Data notes

- All prices, room and seat availability, opening hours, and style tags are **simulated**.
- Road distances come from one of two sources, chosen with `DATA_SOURCE`:
  - `sim` (default): the hand-made graph in `environment.py`, with the route numbers of the assignment document (RT1 30 km).
  - `osm`: road distances and travel times from OpenStreetMap, read from `data/osm/matrix.json`.
    Travel times are free-flow OSM speeds × 1.5 for city traffic (an assumption). Places outside the
    downloaded area (Kawah Putih) are not available in this mode. Map data © OpenStreetMap contributors, ODbL.
- Optional weather data: Open-Meteo (CC-BY 4.0).

### Using the OpenStreetMap distances

```
pip install osmnx
python scripts/build_osm_data.py         # once, needs internet: writes data/osm/places.json and matrix.json
set DATA_SOURCE=osm                      # Windows cmd; export DATA_SOURCE=osm on Linux/macOS
python scripts/check_scenarios.py        # do the scenarios still test what they should?
python -m pytest -q                      # in osm mode only the tests marked osm run
```

Only `build_osm_data.py` needs osmnx; the environment reads the JSON file.


