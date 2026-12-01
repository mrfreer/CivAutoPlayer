# Cross-unit viewport reuse results

All four games completed their exact native-turn limits, and both paired starts matched. The candidate remains experimental.

| Position | Turns | Normal | Reuse | Quick reads | Across units | Full bursts: normal / reuse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| position-01 | 30 | 80.7s | 80.7s | 0 | 0 | 24 / 26 |
| position-02 | 10 | 390.6s | 419.2s | 20 | 17 | 82 / 79 |

Cross-unit reuse exercised successfully, but no end-to-end speed benefit demonstrated. Later timing is confounded by differing workload including three emissary interactions in B versus zero in A. No recorded control errors, Enter-loop stops, unverified actions or immediate quick-input rejections; this is not independent proof of zero wrong-unit orders.

The later candidate had 16 selection retries versus 11 normally. Its 31 fallbacks were 17 unreadable selected-unit IDs, seven roster conflicts, six viewport mismatches and one expiry. The early candidate had zero quick hits. Do not weaken selector checks to improve hit counts.

The next useful investigation is a timed trace of unreadable-selector and roster-conflict cases, including capture, memory, alignment verification, full identification, planning and waiting. This would distinguish readiness transitions from decoder failures and identify actual wall-time costs. Further speed claims require repeated matched workloads; this run does not justify promoting the candidate.

Raw session: C:\Users\David\Downloads\CivAutoPlayer\comparisons\viewport-selection-20261028T021348Z
