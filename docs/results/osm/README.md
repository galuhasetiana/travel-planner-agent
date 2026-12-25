# Results with real road distances (`DATA_SOURCE=osm`)

The same experiment as `docs/results/final/` (S1-S12, versions A, B and C), but routes use OpenStreetMap distances. The results are discussed in `ANALYSIS.md`.

| Item | Value |
| --- | --- |
| Date | 24-25 December 2026 |
| Laptop | Intel Core Ultra 5 125H, 15.5 GB RAM; Ollama on the **CPU only** |
| Model | `qwen2.5:7b` (`num_ctx` 16384) |
| Code, versions A and B | `main` at `18bb9ad` (after PR #39) |
| Code, version C | `572b44b` (branch `fix/agentic-osm-hints`, PR #40). It only changes Version C, so A and B were not repeated |
| Main runs (31) | temperature 0, seed 1; S3 is a unit test, S4 is optional and not run; Version B uses the structured prompt, plus the simple prompt on S1 |
| Variability (18) | S1, S10, S11 x B, C, temperature 0.7, seeds 1-3 |
| Commands (with `DATA_SOURCE=osm`) | `python run_experiment.py --main`, `... --main --scenarios S12 --p1`, `... --variability` |

Files

- `summary.csv`: one row per run; `tables.md`: the same as markdown.
- `<scenario>_<version>_<run>.json/.txt/_report.md`: result, trace and checklist per run; `S5_C_1.ics` and `S5_C_1_email.txt` are samples.
- `before-fix/`: the 10 main Version C runs with the code of `18bb9ad`, before PR #40.

Notes on the data

- Only places and distances are real. Prices, rooms, seats and weather are simulated.
- The OSM tour is shorter than the `sim` tour, so S9 has the deadline 13:15 here instead of 15:30. Do not compare costs or times with `docs/results/final/` directly.
- The main runs of Version C for S1, S10 and S11 have no `_report.md`: `run_experiment.py` gives the report of a variability run the same name, so it was overwritten. The reports that remain are named here after the run that wrote them (`_C-t0.7_<seed>_report.md`). The `.json` and `.txt` files of all runs are complete.
- `all_booked` only says that ticket, local transport and hotel are confirmed. It does not check that the plan is what the user asked for (see S8, S12 and S11 seed 1 in `ANALYSIS.md`).
- `claimed_booking` is a keyword check on Version B's last reply.
