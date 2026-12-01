# Monarchy timing experiment — October 26, 2026

## Question and fixed protocol

Compare the existing immediate switch with an explicit 15-turn wait from the first observed revolution opportunity. Two ordinary Prince saves, each after two opening turns, are copied unchanged to both arms. Both use the Science profile, identical research priorities, the early-scout rule, roads, executable, initial OCR dictionary, and bot seed. Run order is AB on one map and BA on the other. Each game has a budget of 100 bot-observed turns from load; actual calendar time is also aligned below. Live initial-state fingerprints match within both pairs. Records stay local and are evaluation data, excluded from training.

The trial does not change ordinary-game Monarchy behavior. Its delayed rule is selected only by `monarchy_delay_15` comparison contexts.

## Trial rule and limits

The delayed arm waits 15 turns after its first recorded Monarchy revolution opportunity before allowing the usual revolution menus. The immediate arm follows its existing rule. Food/shield affordability estimates are recorded as shadow diagnostics but do not gate this contrast. There is no change to research priority, city production, scouting, government selection or ordinary-game behavior. Fifteen turns is an experimental interval, not a claimed optimum.

## Results

All turn numbers below are since the common loaded save, not the original beginning of the game.

| Map | Policy | Monarchy known | Monarchy observed | Observed Anarchy turns | Cities | Population | Technologies gained | Newly observed Settlers | Suspected upkeep losses | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| map-01 | Immediate | 56 | 58 | 1 | 3 | 11 | 10 | 2 | 0 | horizon |
| map-01 | 15-turn wait | 54 | 70 | 0 | 3 | 12 | 10 | 2 | 0 | horizon |
| map-02 | 15-turn wait | 52 | 67 | 0 | 2 | 10 | 12 | 1 | 0 | horizon |
| map-02 | Immediate | 51 | 55 | 3 | 3 | 12 | 12 | 3 | 0 | horizon |

## Observed timing and deliberate waiting

- map-01: knowledge turns {'A': 56, 'B': 54}; adoption turns {'A': 58, 'B': 70}; turns deliberately deferred by policy {'A': 0, 'B': 15}. Different adoption turns alone do not prove policy-driven delay.
- map-02: knowledge turns {'A': 51, 'B': 52}; adoption turns {'A': 55, 'B': 67}; turns deliberately deferred by policy {'A': 0, 'B': 15}. Different adoption turns alone do not prove policy-driven delay.

## Same native calendar year

| Map | Shared year | Policy | Bot counter | Cities | Population | Technologies | Gold |
|---|---:|---|---:|---:|---:|---:|---:|
| map-01 | 1960 BC | A | 100 | 3 | 11 | 10 | 87 |
| map-01 | 1960 BC | B | 100 | 3 | 12 | 10 | 137 |
| map-02 | 1980 BC | A | 97 | 3 | 12 | 13 | 53 |
| map-02 | 1980 BC | B | 100 | 2 | 10 | 13 | 2 |

## Interpretation limits

The bot counter can skip or repeat native calendar years. The same-calendar table compares the latest exact year observed in both arms within their budgets; the unaligned end totals above are secondary. Anarchy counts are observed states, not a guarantee that every transition turn was captured.

Final results at unequal survival horizons must not be treated as equal-duration comparisons; common-horizon summaries are included in the JSON. An absence of Monarchy means no adoption was observed during the window. Technology gains include discoveries from huts and other sources, not only research. Newly observed Settlers are an appearance-based proxy, and suspected upkeep losses are explicitly unconfirmed. Food-stock declines at stable population are not proof of starvation; population decreases can also be caused by producing Settlers. Summed shield increments omit completion resets and are not total industrial production.

The JSON includes the economy when Monarchy became available and the turn-50 checkpoint. Differences already present before either government intervention cannot be attributed to revolution timing. Game randomness and UI timing can produce different trajectories even with matching initial state fingerprints and bot seeds.

The original government rules are documented in the [Civilization manual](https://www.civfanatics.com/content/civ1/manual/civ1_man.htm). These pilot results do not establish a general best turn for revolution or a victory-rate improvement.

Detailed decisions, per-city readiness reasons, matched-start evidence, source/asset/executable hashes, and raw events remain in the comparison folder. The protocol was saved before the runs. No remote deployment or upload was performed.
