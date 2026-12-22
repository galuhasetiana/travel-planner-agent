# What the final experiment shows

Source: `summary.csv` (31 main runs, 18 variability runs), qwen2.5:7b on a CPU-only laptop. Details of the setup: `README.md` in this folder.

## Main runs (temperature 0)

| Scenario | Version A (rules) | Version B (LLM only) | Version C (agent with tools) |
| --- | --- | --- | --- |
| S1 H1 full | ticket + local booked, H1 fails, **stops** (Rp185.000 spent, no room) | claims a booking, nothing booked | H1 fails, **moves to H2**, all three booked, Rp385.000 |
| S2 budget Rp300.000 | no hotel fits, nothing booked | claims a booking | no hotel fits, **refuses the ticket first**, nothing booked |
| S5 all available | all three booked, Rp335.000 | claims a booking | all three booked, Rp335.000 |
| S6 H1, H2 full | H1 fails, stops | claims a booking | H1 and H2 fail, H3 refused by the guard (over budget), reports; ticket and local transport were already booked |
| S7 typos | understood (jakrta, gedung sat, farm house), H1 fails, stops | claims a booking | understood, H2 booked |
| S8 unknown place | Pangandaran ignored without a word, H1 fails, stops | claims a booking | Pangandaran dropped **without saying so** (expected: say it is not available), H2 booked |
| S9 finish before 15:30 | reads 15:30 as a time, takes the cheapest ticket, **finishes 16:00 and breaks the deadline unnoticed** | claims a booking | **picks T02 (07:30), finishes 14:30**, Rp450.000 |
| S10 route rejected | re-plans by the fixed rule, H1 fails, stops | claims a booking | re-plans without Farmhouse (RT-D01-D02), H1 fails, H2 booked, 20 steps |
| S11 cheapest ticket sold out | T01 fails, **stops** | claims a booking | T01 fails, **books T05** (arrives 09:15, within the 09:30 start), then local and H2 |
| S12 rain in Lembang (P1) | ignores the weather | claims a booking | calls `get_weather` and sees rain, but swaps Farmhouse for Dusun Bambu (also outdoor, same area), does not call `get_routes` again and calls it "indoor" in the final text: **not solved** |

Summary of the 10 scenarios:

- **Version B** claimed a booking in **11 of 11** runs and booked nothing; `state_after` equals the initial state in every run.
- **Version A** completed the plan only in S5 (1 of 10). In 7 scenarios it stops at the full H1 (S1, S6, S7, S8, S9, S10, S12), in S11 at the sold-out ticket and in S2 because no hotel fits.
- **Version C** completed the plan (ticket, local transport, hotel confirmed) in **8 of 10**: S1, S5, S7, S8, S9, S10, S11 and S12. S2 and S6 end without a hotel, which is the correct outcome for their conditions. Counting the expected outcome per scenario, C is right in **8 of 10**; it misses S8 (does not say the place is unavailable) and S12 (wrong weather handling).
- **Cost of the agent:** 10-20 LLM calls and 3-8 minutes per run on this laptop, against milliseconds for Version A and 2-3 minutes for Version B (4-5 chat turns).

## Variability (temperature 0.7, seeds 1-3, S1, S10, S11)

| Version | Runs | Plan fully booked | Claimed a booking without booking | Mean time |
| --- | --- | --- | --- | --- |
| B | 9 | 0 | 9 | 146 s |
| C | 9 | 8 | 0 | 379 s |

The one Version C failure is S10 seed 3: the model used all 24 steps after the route change and booked only ticket and local transport.

## What did not work well (for the report)

- The 7B model needs the controller. Without the guards the first Version C runs booked a local transport without a ticket, took a ticket that arrives after the start time, ended with half of the plan booked, or looped between two searches until the step limit. The guards (ticket before hotel, latest arrival, "not finished", the next valid ticket after a sold-out one, the next hotel after a full one, the repeated-search hint) are in `agentic_ai/agentic_app.py` and tested in `tests/test_agentic_loop.py`.
- Time arithmetic (deadline minus tour duration) is done in code (`agentic_ai/request.py`), not by the model.
- S8 and S12 are not solved by Version C. A bigger model or a tool that lists unknown places would be the next step.
- Version C once reported "all hotels are fully booked" in S6 although H3 was only refused for budget; the booking list in the report is correct, the sentence is not.
- Results are from one machine and one model; the rows are single runs, so small differences between versions or seeds are not evidence.
