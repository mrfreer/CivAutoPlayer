# Identity-reuse comparison results

All four games finished at exact turn limits; matching starts verified. The candidate remains experimental.

| Position | Normal time | Reuse time | Quick reads | Full bursts: normal / reuse |
| --- | ---: | ---: | ---: | ---: |
| position-01 | 104.1s | 103.1s | 0 | 25 / 24 |
| position-02 | 515.7s | 578.9s | 9 | 95 / 96 |

No demonstrated speed benefit. Early B had zero quick hits; later B used nine quick checks but took longer and recorded more full bursts/retries. Single-pair timing is confounded by differing workload and concurrency. All four games reached exact horizons with no recorded control errors, Enter guard stops or unverified actions; this is not independent proof of zero wrong-unit orders.

The later candidate recorded 44 failed quick checks, including 36 selected-unit changes. The exact-unit lease often becomes invalid as the game advances to another unit. This identifies a coverage limitation, not permission to trust stale unit IDs. A next hypothesis is reusing verified viewport alignment across unit changes while freshly resolving each selected ID, panel and position. Keep the full fallback and immediate input guard. Profile the full selection path before claiming that this will deliver a speed gain.

Raw session: C:\Users\David\Downloads\CivAutoPlayer\comparisons\quick-selection-20261028T014104Z
