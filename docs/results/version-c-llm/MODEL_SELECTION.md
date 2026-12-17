# Model selection for Version C (issue #5): `qwen2.5:7b` vs `qwen3:8b`

Same prompt, same `next_step`, same stand-in loop (see `ANALYSIS.md`), one run per cell. `qwen3:8b` runs with `think=False`.
Traces: `<scenario>_<model>_t<temperature>[_seed<n>].txt` in this folder.
Both models run on the same laptop (below), so the timings are comparable but not final: run them again with the real loop.

## Laptop used

Intel Core Ultra 5 125H (14 cores), 15.5 GB RAM, integrated Intel Arc graphics (no dedicated GPU), so Ollama runs on the CPU.

## Results

| Run | `qwen2.5:7b` | `qwen3:8b` |
| --- | --- | --- |
| S1, t0 | pass, 9 steps | pass, 8 steps |
| S1, t0.7, seed 1 | pass, 10 steps | pass, 9 steps |
| S1, t0.7, seed 2 | pass, 10 steps | pass, 9 steps |
| S1, t0.7, seed 3 | **fail** (no booking; search filtered too tightly) | pass (H2 confirmed, report written) ¹ |
| S2, t0 | **fail** (20-step cap, looped on `generate_report`) | pass, 8 steps (guard refused H1 and H2, run ended with a clear answer) |
| S5, t0 | pass, 8 steps | pass, 7 steps |
| S6, t0 | pass, 9 steps (H3 not forced) | pass, 9 steps (H3 not forced) |
| S10, t0 | pass, 12 steps | pass, 10 steps |
| S10, t0.7, seed 1 | pass, 11 steps | pass, 14 steps |
| **Total** | **7 of 9** | **9 of 9** |

"Pass" means: no invalid JSON, no booking before step 7, the outcome the blueprint expects for that scenario, and the run ended with `final_answer` inside 20 steps.
Invalid JSON: 0 in every run of both models.

¹ The trace stops with a `UnicodeEncodeError` at the very end: the stand-in loop printed a `→` that the Windows console (cp1252) cannot show. The booking and the report were already done at step 8. The real loop must not crash on this either (see below).

## Speed

| | `qwen2.5:7b` | `qwen3:8b` |
| --- | --- | --- |
| Median time per LLM call (first call of a run excluded) | 16 s | 20 s |
| Mean time per LLM call | 18 s | 29 s |
| First call of a run (model loading) | 60–80 s | about 80 s |
| One S1 run | about 3.5–4 min | about 4–5.5 min |

`qwen3:8b` makes slightly fewer steps per run but each call is slower, so a run takes about the same or somewhat longer.
The mean is pulled up by slow calls (the `qwen3:8b` S10 run at t0.7 took 835 s for 14 steps), so use the median.

## Reading

- On this set, `qwen3:8b` was more reliable (9/9 against 7/9). It was the only one that finished S2 cleanly and recovered in S1 seed 3.
- It is not better at checking the budget itself: in S2 it tried to book H1 and H2 and the budget guard refused both. The guard, not the model, is what keeps the plan within budget.
- With one run per cell and a different failure each time, 7/9 against 9/9 is a hint, not a proof. The blueprint asks for a final choice after testing both on S1 with the real loop.
- Recommendation for now: use `qwen3:8b` for the demo runs if about 25% more time per call (median) is acceptable, and keep `qwen2.5:7b` as the faster fallback. Both are already supported by `llm.py`.

## For the real loop (`agentic_app.py`)

- Print and save traces as UTF-8 (for example `sys.stdout.reconfigure(encoding="utf-8")`, and `encoding="utf-8"` when writing files), because `final_answer` text can contain characters such as `→`.
- Stop the run after a successful `generate_report`, or answer a repeated identical action with a hint (the `qwen2.5:7b` S2 loop).

## Still open for issue #5

- Decide which laptop is used for the demo; the table above is from the machine described at the top.
- Re-run S1 on both models with the real loop and record the time (issue #4).
