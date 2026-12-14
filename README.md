# Travel Planning Assistant — Agent vs LLM-only vs Agentic AI

Group assignment for **Multiagent Systems & Agentic AI**.

The same travel-planning problem is solved three ways so the differences can be compared:

| Version | Folder | How it decides | Touches the environment? |
| --- | --- | --- | --- |
| A — Classical agent | `agent/` | Fixed rules + Dijkstra (NetworkX), regex + RapidFuzz for input | Yes, in a fixed order |
| B — LLM-only | `llm/` | Qwen via Ollama (`ollama` library), multi-turn chat, no tools | No |
| C — Agentic AI | `agentic_ai/` | Qwen chooses the next tool in an observe → decide → act loop | Yes, order chosen by the LLM |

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

```bash
python -m agent.agent --scenario S1
python -m llm.llm_app --scenario S1 --prompt 1   # chat only (1 = simple, 2 = structured)
python run_experiment.py --scenario S1 --prompt both   # Version B, saved to outputs/ with state_after
python -m agentic_ai.agentic_app --scenario S1
python run_experiment.py          # all versions × all scenarios → outputs/summary.csv
pytest                            # unit tests (budget guard, approval)
```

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
- Final phase: map data and place names come from OpenStreetMap — © OpenStreetMap contributors, ODbL.
- Optional weather data: Open-Meteo (CC-BY 4.0).

## AI assistance

Parts of this project were drafted with AI assistance (Claude). Every member must be able to explain all of the code (assignment Rule 5).
