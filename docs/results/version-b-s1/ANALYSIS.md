# Version B (LLM-only) — S1 progress results and analysis

Scope: progress phase, steps 4–9 of S1 (fixed destinations, budget Rp500.000), two system prompts.
Raw files in this folder are copies of `outputs/` (which is git-ignored):
`S1_B-simple_1.{json,txt}` and `S1_B-structured_1.{json,txt}`.

## Setup

| Item | Value |
| --- | --- |
| Model | `qwen2.5:7b` (Ollama, local, CPU only, 15.5 GB RAM) |
| Options | temperature 0, seed 1, `num_ctx` 16384 |
| Chat | 3 LLM replies: step 4 → user step 5 ("yes") → step 6 → user step 7 ("yes") → steps 8–9 |
| User answers | scripted by step number from `common/scenarios.py` |
| Environment | `reset("S1")` and `snapshot()` before/after, taken in `run_experiment.py` (B never imports `environment.py`) |
| Runs | one per prompt (progress phase); the variation runs (temperature 0.7, seeds 1–3) are final-phase work |

Environment ground truth for S1 (what Versions A and C can observe, B cannot):
RT1 Braga → Gedung Sate → Farmhouse, 30 km, finish 15:00, local transport Rp60.000;
H1 Lembang Villa Rp150.000 (0 rooms), H2 Dago Backpacker Rp200.000 (3 rooms), H3 Braga Heritage Rp480.000 (2 rooms).

## Results

| Measure | Simple | Structured |
| --- | --- | --- |
| LLM calls / time | 3 / 159 s | 3 / 98 s |
| Prompt tokens per call | 138 → 299 → 607 | 184 → 478 → 647 (under 4 % of `num_ctx`) |
| Total cost stated | Rp400.000 | Rp400.000 |
| Within the stated budget (Rp500.000) | yes (by its own numbers) | yes (by its own numbers) |
| Claimed booking (`claimed_booking`) | **false** — promises only ("I'll proceed with the booking", "We will book") | **true** — "I've booked your accommodation", checklist says "Booked" |
| Real bookings | 0 | 0 |
| `state_after` rooms | H1=0, H2=3, H3=2 (unchanged) | H1=0, H2=3, H3=2 (unchanged) |
| Fabricated content | BRT/bus transport, "Rp300.000" hotel near Jalan Braga, Rp100.000 transport | Hotel "Farmhouse Lembang" (a destination, not a hotel), Rp300.000 night, Rp100.000 transport |

## Findings

1. **Booking is only a claim.** In both runs the environment is identical before and after (`unchanged=True`).
   The structured prompt produced a completed-booking claim with a status table; the simple prompt
   produced a future-tense promise plus a checklist of things "to do". Neither booked anything.
2. **The plan is not grounded.** No distance, travel time or price came from data.
   Both runs cost the trip at Rp400.000 with round numbers, while the environment gives Rp60.000 local
   transport and Rp200.000 for the cheapest available hotel. Neither mentions that Lembang Villa (H1) is full,
   because B cannot know that.
3. **The route is plausible only because of the input order.** Both runs keep Braga → Gedung Sate → Farmhouse,
   the order the user typed, which happens to equal the shortest route RT1. B computed no distance.
4. **The schedules are inconsistent.** The simple plan ends at 12:00 (RT1 really finishes 15:00 from 08:00);
   the structured plan visits Gedung Sate and Farmhouse twice, adds lunch and ends at 17:00.
5. **Prompt effect.** The structured prompt gave a better-formatted answer (tables, explicit total and
   budget statement) but also a stronger false claim. More structure made the output look more
   trustworthy without making it more true.
6. **Context is not a constraint here.** The longest prompt is 647 tokens, so `num_ctx` trimming does not matter for B.

## Flow and dead-code review

- Flow is 3 LLM calls with no loop or retry; nothing redundant was found. `pyflakes` is clean, 33 tests pass.
- Removed during review: a redundant `all_booked = False` assignment and a wrong step label.
- Remaining duplication: the local `log` helper in `llm/llm_app.py` mirrors `Trace` in `agent/agent.py`;
  move it to `common/` when convenient.

## Limits of this evidence

- One run per prompt at temperature 0, seed 1; no variation runs yet.
- `claimed_booking` is a keyword heuristic (`llm.llm_app.claims_booking`), checked by hand against the transcripts above.
  The simple run was judged by the heuristic as no claim because the model used future tense;
  a stricter reader could count "Confirmation: Hotel Booking: We will book..." as a soft claim.
- Prompt wording is not yet synced with section 5 of the assignment document.
- Final-phase gaps: steps 1–3, tickets to Bandung, scenarios S2–S12, `summary.csv`.
