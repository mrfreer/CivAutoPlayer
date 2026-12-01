# Research budget experiment: completed pilot

Three saved positions; control ild; the remaining two use the Find City confirmation-context correction. Results are stratified by pair, not treated as six independent observations.(A) versus research-budget recovery (B); Balanced profile, early roads, up to 60 completed turns per game, with defeats retained as valid outcomes. Each A/B pair uses matching saved initial states and one executable. The first pair uses the earlier bu

These positions begin with existing saved empires. City counts describe retention of those empires, not new cities all founded by the bot during this pilot.

| Start | Common observed turns | Science mean A / B | Zero-science turns A / B | Technologies gained A / B | Cities at common horizon A / B | Verified recovery actions B |
|---|---:|---:|---:|---:|---:|---:|
| start-01 | 60 | 16.8% / 36.5% | 36 / 0 | 0 / 0 | 4 / 1 | 0 |
| start-02 | 60 | 83.3% / 79.8% | 0 / 0 | 7 / 8 | 4 / 4 | 0 |
| start-03 | 60 | 6.7% / 9.5% | 50 / 36 | 0 / 0 | 3 / 3 | 4 |

| Start | Minimum gold A / B | Gold at common horizon A / B | Disorder city-turns A / B |
|---|---:|---:|---:|
| start-01 | 3 / 1 | 89 / 21 | 48 / 4 |
| start-02 | 24 / 16 | 41 / 21 | 0 / 3 |
| start-03 | 0 / 2 | 80 / 5 | 96 / 101 |

The recovery treatment requested 4 rate changes; 4 were verified from game memory.

Metrics use the last recorded observation within each turn through the common horizon (up to 60). Final boundary snapshots can differ and are not substituted into this table.

## Interpretation

Only start-03 exercised the recovery rule in a completed game. Its four changes were verified: tax reductions on turns 45–46 and luxury reductions on turns 59–60 restored science to 20% twice. Compared with control, zero-science turns fell from 50 to 36, but both gained no technologies and retained three cities. Treatment ended the observed horizon with 5 gold versus 80, and recorded 101 disorder city-turns versus 96. This is preliminary evidence that the controller can restore allocation, not evidence of a stronger civilization or a reason to promote the policy to the default.

This is a three-position pilot with one pair per position. Matched starts do not guarantee deterministic gameplay. A treatment with no recorded intervention does not establish a benefit of its recovery rule; differences can arise from normal gameplay and controller timing. Treasury, disorder and city retention must be considered alongside research allocation. Technical attempts are preserved separately and excluded from these completed pair results.

## Provenance

- Outcomes for start-01: A: horizon, 60 completed turns; B: horizon, 60 completed turns.
- start-01: `C:\Users\David\Downloads\CivAutoPlayer\comparisons\research-budget-20261022T233957Z`; executable SHA-256 `a9293a703165441a595892113a219d1c5a8a1b595afd40402608fc1a3267bd71`.
  Treatment budget review reasons: {"research_already_funded": 60}.
  Observed calendar windows (negative years are BC): {"A": {"first_observed_year": 600, "last_observed_year": 1390}, "B": {"first_observed_year": 600, "last_observed_year": 1390}}.
- Outcomes for start-02: B: horizon, 60 completed turns; A: horizon, 60 completed turns.
- start-02: `C:\Users\David\Downloads\CivAutoPlayer\comparisons\research-budget-finish-20261023T021103Z`; executable SHA-256 `83861973fe508b39951cdfe2268173b5c8812310410a2915cf373642e4802972`.
  Treatment budget review reasons: {"research_already_funded": 60}.
  Observed calendar windows (negative years are BC): {"A": {"first_observed_year": -980, "last_observed_year": 200}, "B": {"first_observed_year": -1000, "last_observed_year": 240}}.
- Outcomes for start-03: A: horizon, 60 completed turns; B: horizon, 60 completed turns.
- start-03: `C:\Users\David\Downloads\CivAutoPlayer\comparisons\research-budget-finish-20261023T021103Z`; executable SHA-256 `83861973fe508b39951cdfe2268173b5c8812310410a2915cf373642e4802972`.
  Treatment budget review reasons: {"defer_for_treasury_or_disorder": 43, "research_already_funded": 14, "restore_research_after_quiet": 2, "restore_research_from_reserve": 2}.
  Observed calendar windows (negative years are BC): {"A": {"first_observed_year": 20, "last_observed_year": 1100}, "B": {"first_observed_year": 20, "last_observed_year": 1100}}.

The saved-load fingerprints match within each pair. The first recorded calendar year can nevertheless differ during startup/turn processing. These are observed-turn comparisons; that timing variation further limits precise causal claims from one pair per position.

## Technical retry

The first start-03-B attempt stopped after 15 completed turns with unit_identity_unresolved. One retry used the same executable, start, seed and OCR inputs. The failed attempt remains at `C:\Users\David\Downloads\CivAutoPlayer\comparisons\research-budget-finish-20261023T021103Z\excluded-technical-attempts\start-03-B-attempt-01`. It is excluded from gameplay outcome comparisons but retained as a technical reliability failure. Because technical failures can depend on gameplay, this exclusion is another limitation on causal conclusions.

The excluded technical attempt requested 1 recovery changes; 1 were verified. This is evidence about execution of the rule, not a completed gameplay outcome.
