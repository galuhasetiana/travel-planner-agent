# Final results (S1-S12, versions A, B and C)

How these results were produced, so the report can cite them.

| Item | Value |
| --- | --- |
| Laptop | Intel Core Ultra 5 125H, 15.5 GB RAM, Intel Arc iGPU. Ollama ran on the **CPU only** (`ollama ps`: 100% CPU) |
| Model | `qwen2.5:7b` through Ollama (`num_ctx` 16384) |
| Main runs | every scenario once per version, temperature 0, seed 1. S3 is a unit test (`tests/test_guard.py`), S4 is optional and not run. Version B uses the structured prompt (the simple prompt only on S1) |
| Variability | S1, S10, S11 x B, C, temperature 0.7, seeds 1-3 |
| S12 | `--p1`: Version C gets the `get_weather` action |
| Commands | `python run_experiment.py --main --versions A,B,C`, `... --main --scenarios S12 --versions A,B,C --p1`, `... --variability` |
| Files | `summary.csv` (one row per run), `tables.md` (the same as markdown), `<scenario>_<version>_<run>.json/.txt/_report.md` per run, one sample `.ics` and email file |

Notes on the data

- Prices, rooms, seats, times and weather are simulated (`data/*.json`, `common/scenarios.py`).
- `elapsed_s` is wall time on a CPU-only laptop. One S12 call in Version C took 963 s because the laptop stalled, so `S12 C` (507 s after the re-run) and any very slow row say more about the machine than about the version.
- Version C rows S7, S9, S10 and S11 were re-run after the controller got three guards (ticket before hotel, ticket must arrive in time, an unfinished plan is sent back at most 3 times) and S11 and S12 once more after later guard and prompt changes. The other main runs (S1, S2, S5, S6, S8) were not re-run because none of those guards changes their path; the code of the final commit still reproduces them (temperature 0).
- `tour_finish` is ticket arrival plus the route duration, and only filled when a ticket was booked.
- `claimed_booking` is a keyword check on Version B's last reply (the full transcript is in the `.txt` file).
