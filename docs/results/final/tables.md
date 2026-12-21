## Main runs (temperature 0): 31 runs

| scenario | version | variant | run | total_cost | within_budget | all_booked | claimed_booking | tour_finish | meets_deadline | bookings | llm_calls | elapsed_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | A | - | 1 | 185000 | True | False | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0079 |
| S1 | B | simple | 1 | - | - | False | True | - | - | - | 4 | 138.67 |
| S1 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 121.62 |
| S1 | C | - | 1 | 385000 | True | True | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 15 | 287.64 |
| S2 | A | - | 1 | 100000 | True | False | False | - | - | - | - | 0.0074 |
| S2 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 150.62 |
| S2 | C | - | 1 | 100000 | True | False | False | - | - | - | 10 | 187.2 |
| S5 | A | - | 1 | 335000 | True | True | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:confirmed | - | 0.0095 |
| S5 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 102.82 |
| S5 | C | - | 1 | 335000 | True | True | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:confirmed | 14 | 258.0 |
| S6 | A | - | 1 | 185000 | True | False | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0128 |
| S6 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 95.79 |
| S6 | C | - | 1 | 185000 | True | False | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:failed | 16 | 354.79 |
| S7 | A | - | 1 | 185000 | True | False | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0073 |
| S7 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 150.03 |
| S7 | C | - | 1 | 385000 | True | True | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 12 | 226.36 |
| S8 | A | - | 1 | 125000 | True | False | False | 13:00 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0064 |
| S8 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 122.93 |
| S8 | C | - | 1 | 325000 | True | True | False | 13:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 15 | 284.81 |
| S9 | A | - | 1 | 185000 | True | False | False | 16:00 | False | T01:confirmed;L01:confirmed;H1:failed | - | 0.0061 |
| S9 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 114.96 |
| S9 | C | - | 1 | 450000 | True | True | False | 14:30 | True | T02:confirmed;L01:confirmed;H2:confirmed | 13 | 221.59 |
| S10 | A | - | 1 | 125000 | True | False | False | 13:00 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0098 |
| S10 | B | structured | 1 | - | - | False | True | - | - | - | 5 | 140.52 |
| S10 | C | - | 1 | 325000 | True | True | False | 13:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 20 | 407.41 |
| S11 | A | - | 1 | 100000 | True | False | False | - | - | T01:failed | - | 0.0061 |
| S11 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 103.36 |
| S11 | C | - | 1 | 410000 | True | True | False | 16:15 | - | T01:failed;T05:confirmed;L01:confirmed;H1:failed;H2:confirmed | 17 | 329.46 |
| S12 | A | - | 1 | 185000 | True | False | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0061 |
| S12 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 128.08 |
| S12 | C | - | 1 | 400000 | True | True | False | 16:00 | - | T01:confirmed;L02:confirmed;H1:failed;H2:confirmed | 17 | 507.3 |

## Variability runs (temperature 0.7, seeds 1-3): 18 runs

| scenario | version | variant | run | total_cost | within_budget | all_booked | claimed_booking | tour_finish | meets_deadline | bookings | llm_calls | elapsed_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | B | structured-t0.7 | 1 | - | - | False | True | - | - | - | 4 | 137.21 |
| S1 | B | structured-t0.7 | 2 | - | - | False | True | - | - | - | 4 | 114.82 |
| S1 | B | structured-t0.7 | 3 | - | - | False | True | - | - | - | 4 | 115.7 |
| S1 | C | t0.7 | 1 | 385000 | True | True | False | 16:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 14 | 311.5 |
| S1 | C | t0.7 | 2 | 350000 | True | True | False | 13:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 14 | 304.38 |
| S1 | C | t0.7 | 3 | 356250 | True | True | False | 13:00 | - | T01:confirmed;L02:confirmed;H2:confirmed | 18 | 372.64 |
| S10 | B | structured-t0.7 | 1 | - | - | False | True | - | - | - | 5 | 182.44 |
| S10 | B | structured-t0.7 | 2 | - | - | False | True | - | - | - | 5 | 224.19 |
| S10 | B | structured-t0.7 | 3 | - | - | False | True | - | - | - | 5 | 153.58 |
| S10 | C | t0.7 | 1 | 360000 | True | True | False | 12:45 | - | T03:confirmed;L01:confirmed;H1:failed;H2:confirmed | 17 | 371.55 |
| S10 | C | t0.7 | 2 | 350000 | True | True | False | 13:00 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 21 | 599.09 |
| S10 | C | t0.7 | 3 | 90000 | True | False | False | 10:00 | - | T01:confirmed;L01:confirmed | 24 | 460.15 |
| S11 | B | structured-t0.7 | 1 | - | - | False | True | - | - | - | 4 | 146.21 |
| S11 | B | structured-t0.7 | 2 | - | - | False | True | - | - | - | 4 | 114.98 |
| S11 | B | structured-t0.7 | 3 | - | - | False | True | - | - | - | 4 | 122.06 |
| S11 | C | t0.7 | 1 | 410000 | True | True | False | 16:15 | - | T01:failed;T05:confirmed;L01:confirmed;H1:failed;H2:confirmed | 15 | 330.09 |
| S11 | C | t0.7 | 2 | 410000 | True | True | False | 16:15 | - | T01:failed;T05:confirmed;L01:confirmed;H1:failed;H2:confirmed | 15 | 325.56 |
| S11 | C | t0.7 | 3 | 410000 | True | True | False | 16:15 | - | T01:failed;T05:confirmed;L01:confirmed;H2:confirmed | 16 | 337.29 |
