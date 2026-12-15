# Version C — LLM layer results (prompt + `next_step`)

Scope: `agentic_ai/prompts.py` and `agentic_ai/llm.py` (PR #32). The real loop (`agentic_app.py`) did not exist yet,
so every run below used a **stand-in loop kept outside the repo**. It calls `llm.next_step`, `tools.run_tool`,
`tools.check_budget`, `Approval`, `build_messages` and the scripted `User`, with at most 20 steps.
The `.txt` files in this folder are its traces (one line per step, `SUMMARY` line at the end).
Timings are rough: other jobs sometimes ran on the same machine.

## Setup

| Item | Value |
| --- | --- |
| Models | `qwen2.5:7b` (main), `qwen3:8b` with `think=False` |
| Options | temperature 0 (seed 1) unless stated; `num_ctx` 16384; `format=AgentStep.model_json_schema()` |
| Prompt | about 900 tokens; actions come from `tools.describe_tools`; `search_transport` and `book_transport` are left out until implemented |
| Scenarios | S1, S2, S5, S6 from `common/scenarios.py`; S10 is a temporary scenario (step 5 answers "no, drop Farmhouse", then "yes") |

## Results

| Run | Steps | Invalid JSON | Outcome |
| --- | --- | --- | --- |
| S1, qwen2.5, t0 | 9 | 0 | H1 failed, H2 confirmed (rooms H2 3→2), report written |
| S1, qwen2.5, t0.7, seeds 1–3 | 10, 10, 10 | 0 | seeds 1 and 2: H2 confirmed. **Seed 3: no booking** (see below) |
| S1, qwen3, t0 | 8 | 0 | H1 failed, H2 confirmed |
| S2, qwen2.5, t0 | 20 (cap) | 0 | guard refused H1 (Rp60.000 + Rp150.000 > Rp200.000), nothing booked, **never reached `final_answer`** |
| S5, qwen2.5, t0 | 8 | 0 | H1 confirmed (rooms H1 2→1) |
| S6, qwen2.5, t0 | 9 | 0 | H1 and H2 failed, H3 not forced (over budget), `final_answer` reports no room |
| S10, qwen2.5, t0 | 12 | 0 | route rejected, re-planned without Farmhouse (`RT-D01-D02`), H1 failed, H2 confirmed |
| S10, qwen2.5, t0.7 seed 1 | 11 | 0 | same as above |
| S10, qwen3, t0 | 10 | 0 | same as above |

First-step check on S1 (10 runs: t0 and t0.7 with seeds 1–9): the first action was `get_routes` every time and all 10 replies were valid JSON.
Time per LLM call is about 10–20 s for `qwen2.5:7b` and 16–35 s for `qwen3:8b`; the first call of a run adds 60–80 s of model loading.
One S1 run takes about 3.5–4 minutes.

For comparison, Version B (two prompts, `run_experiment.py`) on the same scenarios claimed a booking in 5 of 8 runs
(`structured` in all four scenarios, `simple` only in S2) and never changed the environment.

## What the guards did

- No `book_*` call was accepted before step 7 was approved, in any run. One early `book_accommodation` attempt (during prompt tuning) was refused by the controller.
- The budget guard refused the only over-budget booking (S2).
- The 20-step cap ended the two runs that looped.

## Known problems (not fixed by the prompt)

1. **Repeated identical calls.** After `generate_report` succeeded, the model sometimes called it again until the step cap (S2). In other prompt wordings it repeated `search_accommodations` instead. Each prompt change only moved the loop somewhere else, so the fix belongs in the controller: stop the run after a successful `generate_report`, or answer a repeated identical action with a hint.
2. **Over-tight search (S1, t0.7, seed 3).** The model passed `max_price=150000`, so only the full hotel came back, and it reported failure honestly instead of trying H2. No false claim and no guard violation, but no booking either.
3. **Prompt sensitivity.** Small wording changes changed the behaviour of a 7B model. The current wording was chosen because it passed S1 and S10 at t0 and t0.7 together; re-run these runs after any prompt change.

## Not tested yet

`qwen3:8b` at temperature 0.7 and on S2, S5, S6; S4 and S7–S12 (not in `scenarios.py`); transport tools (final phase);
the real `agentic_app.py` loop.
