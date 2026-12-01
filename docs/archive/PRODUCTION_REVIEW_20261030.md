# How the bots choose builds

Review of current local source and the four recorded games in `comparisons/gameplay-scorecard-20261030T195500Z`. No production policy changed during this review. The website's running version was not inspected; these findings describe the local code and recordings.

## Decision path

1. Read the production menu and resolve its city against known memory records. The menu restricts what can be chosen. A verified open city refreshes its unit identities.
2. Preserve an invested project unless the existing project-safety rules identify an emergency or completion.
3. Apply pending forced choices: Temple for riot relief or the best listed defender for a defense request. These happen before the main rule selector.
4. Read fresh game memory: city size, defenders and their currency, nearby enemies, supported units/cap, available settlement sites, existing/queued Settlers, scout needs, strategic role and campaign demand.
5. Pass that context through the personality adjustments, then `production.choose_by_rules`.
6. Take the first candidate in the constructed priority list that is available. Optionally consult an explicitly enabled external brain. A separate history-based fallback planner is used if the city cannot be matched to current memory.
7. Select the menu item and verify the result. A recorded choice is not proof of completing the unit/building.

## Main selector's order

This is an approximate readable grouping; the exact selector contains several conditional branches rather than a single flat ranking.

| Priority area | Current behavior |
|---|---|
| Eligibility filters | Defer new wonders below four cities when ordinary alternatives exist. Filter units when support is full; generally remove Settlers at size one. |
| Immediate defense/happiness | Missing guard, disorder/Temple, threatened-city defenses and walls, obsolete garrison replacement. |
| Early expansion | With founding priority enabled, an eligible founder for the first four cities comes before optional scouts and armies. Existing founders and other cities' queued Settlers count as commitments. |
| Early scouts and aggression | Eligible first scout; aggressive campaign demand; opening mobile attacker when a guard and enough support room exist. The control variant puts its early-founder check after these. |
| Extra garrisons/exploration | Capital/large-city modern defenders, recurring land/sea exploration needs, fortress-role defense. |
| Personality and campaigns | Established economic profiles fulfill eligible campaigns. Science emphasizes spaceship/science builds; Builder and economic Balanced emphasize expansion and infrastructure. |
| Reserves and development | Mobile reserve, further settlers/scouts, happiness, role-based wonders, growth/research/economic buildings and fallbacks. |

Aggressive and Surprise Attack request armies earlier. Builder, Science and Balanced suppress campaign production requests until at least three cities, total city size nine, thirty gold and no disorder. Personalities share immediate safety and early expansion checks, so early choices often resemble one another. A personality name does not override the shared constraints.

## Recorded choices

The four-game pilot logged **74 menu selections**, including six confirmations of existing production. There were 66 selections with a matched logged rule context; eight followed other paths or lacked a paired context in this log audit. These are decisions, not completed builds, shield spending, or all production over the games' lifetimes.

| Selected item | Count |
|---|---:|
| Phalanx | 29 |
| Catapult | 12 |
| Settlers | 7 |
| Temple | 5 |
| Granary | 4 |
| Pyramids | 3 |
| Courthouse | 3 |
| Other choices | 11 |

**18 of the 66 context-backed selections had support at or above the recorded cap.** One repeated opening state was Rome at size two, one modern defender, three supported units out of a cap of three, an existing founder and legal settlement sites. It chose Granary. Raising Settler priority alone cannot bypass this selector's support filter, and an existing committed founder can also satisfy the early-expansion commitment test.

The available matched result does not show that stronger founding priority improved overall play: map 2 produced 634 city-turns under the founding policy against 650 under control. Map 1's candidate had a technical ending, so its pair is excluded. Two familiar maps are a pilot, not a reliable policy effect estimate.

## Weaknesses worth testing

1. **Little economic payoff comparison.** The normal rule context has no shield-per-turn or food-surplus inputs. Menu completion times are detected for parsing but discarded from the selection data. A long project and a short one are not explicitly compared by time-to-benefit.
2. **Rules can hide the actual bottleneck.** A founder request can be blocked by size, support, a committed founder/queue, legal sites, danger or an earlier guard rule. Full contexts are logged, but the normal choice trace does not explicitly name the winning rule and rejected alternatives.
3. **Later expansion counts workers as Settlers.** Early founding uses a more specific founder count, but later `want_settlers` uses all living Settlers plus queued ones. Roads/improvement workers can therefore reduce perceived demand for further settlement.
4. **Order can overwhelm personality.** Defense, expansion, campaign, scout and reserve rules all compete for the first eligible slot. Repeated defender selections alone do not prove overdefense; the 29 selections include upgrades, distinct cities, losses and repeat confirmations.
5. **Fallbacks and permanent exclusions are coarse.** Several items, including Barracks, are globally discouraged; infrastructure fallback order is largely static. Neither is selected using a measured marginal-value comparison.

## Recommended next change

Add explicit decision reasons and blockers before altering several priorities: for example, `Settlers blocked: support 3/3; founder already committed; selected Granary by fallback`. Record the winning rule, production role, guard/support requirement and relevant alternatives. This makes a failed expansion or attack explainable at the decision that caused it.

Then run one focused gameplay experiment: after the four-city milestone, count actual founders rather than road/improvement workers toward settlement commitments. Compare on matched maps using city-turns, survival, population and technology safeguards. This remains a hypothesis, not an implemented or proven improvement.

## Sources

- `production.py`: menu parsing, priority selector and fallback planner.
- `civbot.py`: production handler, state context, emergency overrides and verification.
- `bot_profiles.py`: personality adjustments and campaign economic gate.
- `expansion_policy.py`: founder eligibility and first-four-city commitment rules.
- `build/production-choice-audit-20261030.json`: extracted per-job choices, options and contexts.
- `comparisons/gameplay-scorecard-20261030T195500Z/REPORT.md`: completed gameplay pilot and technical exclusions.
