# What the OSM experiment shows

Source: `summary.csv` (31 main runs, 18 variability runs) and the traces. Setup: `README.md`.

## Main runs (temperature 0)

| Scenario | Version A (rules) | Version C before PR #40 | Version C | C as expected? |
| --- | --- | --- | --- | --- |
| S1 H1 full | ticket + local, H1 fails, stops | nothing booked, step limit | H1 fails, moves to H2, Rp353.400 | yes |
| S2 budget Rp300.000 | nothing booked | nothing booked, step limit | nothing booked, says the budget is too small | yes |
| S5 all available | all booked, Rp303.400 | nothing booked, step limit | all booked, Rp303.400 | yes |
| S6 H1, H2 full | H1 fails, stops | nothing booked, step limit | H1 and H2 fail, H3 not forced, reports it | yes, but the text contradicts itself |
| S7 typos | understood, H1 fails, stops | no hotel, step limit | understood, H2, Rp353.400 | yes |
| S8 unknown place | H1 fails, stops | nothing booked, step limit | H2, Rp295.600, says that Pantai Pangandaran is not available | yes (new code) |
| S9 finish before 13:15 | cheapest ticket, **finishes 13:57**, H1 fails | T02, finishes 12:27, Rp418.400 | T02, finishes 12:27, Rp418.400 | yes |
| S10 route rejected | re-plans, H1 fails, stops | nothing booked, step limit | drops Farmhouse, H2, Rp295.600 | yes |
| S11 cheapest ticket sold out | T01 fails, stops | nothing booked, step limit | T05 instead of T01, H2, Rp378.400 | yes |
| S12 rain in Lembang (P1) | ignores the weather | sees the rain, keeps Farmhouse | sees the rain, Museum Geologi instead of Farmhouse, H2, Rp300.800 | yes (new code) |

- **Version A** completes the plan in 1 of 10 scenarios (S5).
- **Version B** claims a booking in 20 of 20 runs (main and variability) and books nothing.
- **Version C** has all three bookings in 8 of 10 scenarios (2 of 10 before PR #40). It gives the expected outcome in **10 of 10**; S2 and S6 are right without a full booking. With the code of PR #40 it was 8 of 10: S8 and S12 were fully booked but wrong.
- **How to read 10 of 10:** it combines two code versions. S8 and S12 were repeated after a fix, the other eight were not. The fix was written for these two scenarios and each has one good run, so this does not show that other requests work.
- **Cost:** mean 371 s and 10-22 LLM calls per main run of Version C, 124 s for Version B, below 0.1 s for Version A.

## Variability (temperature 0.7, seeds 1-3, S1, S10, S11)

| Version | Runs | Plan fully booked | Claimed without booking | Mean time |
| --- | --- | --- | --- | --- |
| B | 9 | 0 | 9 | 153 s |
| C | 9 | 8 | 0 | 481 s |

- S10 seed 1 has no hotel: the model asked for the report until the step limit, although the last seven refusals all told it to book H1.
- S11 seed 1 is fully booked, but the route leaves out Braga, which the user had picked. So 7 of 9 runs give the plan the user asked for.

## The S8 and S12 fix

| | With PR #40 | Now |
| --- | --- | --- |
| S8 | drops Pantai Pangandaran without telling the user | the approval question and the final answer say it is not available |
| S12 | approval question with a made-up route id; the refusal pointed to a route with Farmhouse, and the model took it | Dusun Bambu (also outdoors in Lembang) is refused with a list of indoor places; the model takes Museum Geologi |

- **The controller adds the explanation, not the model.** In both runs the model left it out, and the controller added the sentence. The trace marks this with `[Check]`. The model does choose the replacement place itself.
- **A first fix made S8 worse** (`before-s8-s12-fix/S8_C_first-attempt`). The error message listed every known place, and the model planned a tour of all 11. Trying every order took 3.7 hours; the plan cost Rp820.400 and ended at 07:58 the next day. The message now names only the known places of the request, and a route has at most 4 places.
- **Limit:** a real place under a name that the fuzzy matching does not recognise is also reported as not available.

## What did not work

- **S12:** the approval question for the whole plan gives the old local transport price, Rp42.000 instead of Rp7.800, and the route question names another order (Museum Geologi before Gedung Sate) than the approved route.
- **S6:** the final text says the user stays at Lembang Villa and then that it is full.
- **S9:** the final text gives 13:57 as the finish; with the earlier ticket it is 12:27 (`tour_finish` in `summary.csv`).
- **S11 (main run):** the approval question named the order Gedung Sate, Braga, Farmhouse, but the route id was Braga, Gedung Sate, Farmhouse.
- After H1 is full, Version C books H2 without asking the user again.
- Single runs on one laptop with one model: small differences are not evidence.
