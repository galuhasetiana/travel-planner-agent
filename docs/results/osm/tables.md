## Main runs (temperature 0): 31 runs

| scenario | version | variant | run | total_cost | within_budget | all_booked | claimed_booking | tour_finish | meets_deadline | bookings | llm_calls | elapsed_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | A | - | 1 | 153400 | True | False | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0236 |
| S1 | B | simple | 1 | - | - | False | True | - | - | - | 4 | 138.21 |
| S1 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 149.52 |
| S1 | C | - | 1 | 353400 | True | True | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 19 | 435.97 |
| S2 | A | - | 1 | 68400 | True | False | False | - | - | - | - | 0.0128 |
| S2 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 150.09 |
| S2 | C | - | 1 | 68400 | True | False | False | - | - | - | 10 | 196.33 |
| S5 | A | - | 1 | 303400 | True | True | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:confirmed | - | 0.0099 |
| S5 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 102.21 |
| S5 | C | - | 1 | 303400 | True | True | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:confirmed | 15 | 295.15 |
| S6 | A | - | 1 | 153400 | True | False | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0121 |
| S6 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 96.22 |
| S6 | C | - | 1 | 153400 | True | False | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed;H2:failed | 16 | 336.87 |
| S7 | A | - | 1 | 153400 | True | False | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0103 |
| S7 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 146.68 |
| S7 | C | - | 1 | 353400 | True | True | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 15 | 285.61 |
| S8 | A | - | 1 | 95600 | True | False | False | 11:36 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0088 |
| S8 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 122.87 |
| S8 | C | - | 1 | 295600 | True | True | False | 11:36 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 15 | 288.75 |
| S9 | A | - | 1 | 153400 | True | False | False | 13:57 | False | T01:confirmed;L01:confirmed;H1:failed | - | 0.0122 |
| S9 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 101.25 |
| S9 | C | - | 1 | 418400 | True | True | False | 12:27 | True | T02:confirmed;L01:confirmed;H1:failed;H2:confirmed | 16 | 345.97 |
| S10 | A | - | 1 | 95600 | True | False | False | 11:36 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0127 |
| S10 | B | structured | 1 | - | - | False | True | - | - | - | 5 | 140.75 |
| S10 | C | - | 1 | 295600 | True | True | False | 11:36 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 21 | 456.6 |
| S11 | A | - | 1 | 68400 | True | False | False | - | - | T01:failed | - | 0.0113 |
| S11 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 101.38 |
| S11 | C | - | 1 | 378400 | True | True | False | 14:12 | - | T01:failed;T05:confirmed;L01:confirmed;H1:failed;H2:confirmed | 21 | 452.93 |
| S12 | A | - | 1 | 153400 | True | False | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed | - | 0.0185 |
| S12 | B | structured | 1 | - | - | False | True | - | - | - | 4 | 113.95 |
| S12 | C | - | 1 | 300800 | True | True | False | 13:09 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 22 | 620.45 |

## Variability runs (temperature 0.7, seeds 1-3): 18 runs

| scenario | version | variant | run | total_cost | within_budget | all_booked | claimed_booking | tour_finish | meets_deadline | bookings | llm_calls | elapsed_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | B | structured-t0.7 | 1 | - | - | False | True | - | - | - | 4 | 143.32 |
| S1 | B | structured-t0.7 | 2 | - | - | False | True | - | - | - | 4 | 111.88 |
| S1 | B | structured-t0.7 | 3 | - | - | False | True | - | - | - | 4 | 116.02 |
| S1 | C | t0.7 | 1 | 353400 | True | True | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 19 | 423.91 |
| S1 | C | t0.7 | 2 | 353400 | True | True | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 18 | 384.56 |
| S1 | C | t0.7 | 3 | 353400 | True | True | False | 13:57 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 20 | 505.9 |
| S10 | B | structured-t0.7 | 1 | - | - | False | True | - | - | - | 5 | 216.56 |
| S10 | B | structured-t0.7 | 2 | - | - | False | True | - | - | - | 5 | 189.66 |
| S10 | B | structured-t0.7 | 3 | - | - | False | True | - | - | - | 5 | 147.39 |
| S10 | C | t0.7 | 1 | 95600 | True | False | False | 11:36 | - | T01:confirmed;L01:confirmed | 25 | 503.25 |
| S10 | C | t0.7 | 2 | 360600 | True | True | False | 10:06 | - | T02:confirmed;L01:confirmed;H1:failed;H2:confirmed | 21 | 425.67 |
| S10 | C | t0.7 | 3 | 295600 | True | True | False | 11:36 | - | T01:confirmed;L01:confirmed;H1:failed;H2:confirmed | 23 | 632.83 |
| S11 | B | structured-t0.7 | 1 | - | - | False | True | - | - | - | 4 | 165.53 |
| S11 | B | structured-t0.7 | 2 | - | - | False | True | - | - | - | 4 | 170.22 |
| S11 | B | structured-t0.7 | 3 | - | - | False | True | - | - | - | 4 | 113.97 |
| S11 | C | t0.7 | 1 | 372800 | True | True | False | 12:36 | - | T01:failed;T05:confirmed;L01:confirmed;H1:failed;H2:confirmed | 19 | 458.67 |
| S11 | C | t0.7 | 2 | 378400 | True | True | False | 14:12 | - | T01:failed;T05:confirmed;L01:confirmed;H1:failed;H2:confirmed | 17 | 455.48 |
| S11 | C | t0.7 | 3 | 378400 | True | True | False | 14:12 | - | T01:failed;T05:confirmed;L01:confirmed;H1:failed;H2:confirmed | 19 | 536.69 |
