# Campaign march diagnosis and status repair

## Result

The incomplete wait-reason probe is now correctly marked needs_attention. The army was not permanently stuck by formation spacing: it advanced, then stopped under the missing-member identity guard near an enemy Catapult. The recorded evidence does not justify relaxing spacing or asserting a confirmed combat cause.

## Status repair

tools/run_attack_operation_probe.py now derives completion from every planned job's supervised result and comparison-report.json. A diagnostic finishes only when the supervisor exits cleanly, all planned games reach the exact requested horizon, and the comparison verifies matching starts. Early defeat is reported as needing attention for this fixed-horizon diagnostic; it is not relabeled a technical failure. The general paired-comparison runner's semantics are unchanged.

Receipts now include games_recorded, games_at_horizon, job_results and completion_issues. A successful child-process exit cannot mask an unstarted second game, timeout, missing report, unverified starts or overshot horizon.

Corrected session.json in comparisons/campaign-wait-reasons-probe-20261102T022311Z and build/campaign-wait-reasons-probe-latest.json. Both originals are preserved beside them with the suffix .before-status-fix-20261102.json. Raw events, job results, frozen controllers and original protocols remain unchanged.

Actual result: two games planned, one recorded, zero at the 20-turn horizon. A stopped at 15 turns with technical_failure/wall_limit; B remains pending. The wrapper's zero exit code is retained as process evidence.

Validation: 59 focused tests passed, including six new completion tests and existing paired-comparison, campaign and campaign-reason regressions. Read-only evaluation of the two prior completed probes still classified both as finished (two exact 20-turn games each); the incomplete wait-reason probe classified as needs_attention.

## Evidence timeline

Source: jobs/start-01-A/attempt/episodes/20261102T022316_75f6f280/events.jsonl within the diagnostic directory. Event turns start at one; the saved position begins at native turn 230. The extracted evidence, source path and SHA-256 are in build/campaign-march-trace-20261102.json.

| Event turn | Evidence | Interpretation |
|---|---|---|
| 2 | Campaign launched, sequence 185. Catapult 24 moved from (48,31) to (49,31). Sequence 194 rejected its next step to (50,31): escort 20 was at (48,31) with zero movement. | The first spacing wait prevented the attacker from outrunning an exhausted escort. |
| 3 | Catapult 12 reached (49,31), then waited at sequence 233 with 2/3 movement left; escort 20 still had a full point at (48,31). | A potentially avoidable scheduling delay: the attacker skipped its remaining movement before its escort's activation. |
| 3 | Escort 20 subsequently reached (50,31), then waited at sequence 260 because its proposed step to (51,32) would put it two tiles from the attackers. Catapult 24 was later identified at (49,31). | The formation was advancing, not locked in a static deadlock. |
| 4 boundary | Observation 273 placed Catapult 12 at (49,31), and escort 20 plus Catapult 24 at (50,31). An Egyptian Catapult was observed at (51,32), the selected approach square. | The party reached enemy contact. This periodic observation is not a final post-combat snapshot. |
| 4 | Catapult 24 was unconfirmed at sequence 282. Catapult 12 and escort 20 received unit_identity_unconfirmed waits at sequences 285 and 297; both had a full movement point when considered. | The missing-member guard, rather than formation spacing, prevented further orders for these members during this interval. |
| Late 4 / 5 | Escort 20 became unconfirmed at sequence 314. Observation 316 retained only Catapult 12 from the original party. Sequences 320–322 removed both missing members and withdrew with escort_lost_or_force_outmatched. | The loss of the escort is sufficient to trigger the withdrawal branch. The label combines conditions and does not separately prove that the surviving attacker was outmatched. |

The bot log also reports both units lost from (50,31), with an Egyptian Catapult adjacent. Those chronicle entries derive from the same decoded state and are not independent combat confirmation. The next observation adds an Egyptian Cavalry at (51,32).

There is a southeast key input at sequence 271 after Catapult 24 was identified and an east key was sent. It must not be called a verified attack: generic input events contain no unit ID, and no corresponding campaign interception or city-attack event establishes a battle. The periodic observation still places Catapult 24 at (50,31). No rejected-route event in this interval identifies a campaign member.

## Code interpretation and next experiment

campaign.order returns wait for spacing violations; civbot converts wait to Space, while defer maps to W. Thus a spacing wait can consume the unit's remaining turn even when a companion could move later that turn. This is a specific scheduling hypothesis, not proof that changing it would prevent these losses. The first recorded wait had an exhausted escort; a blind conversion of every wait to defer could repeatedly revisit an impossible move.

Campaign.update marks the entire party uncertain when a reserved member is first absent, and Campaign.order waits before considering interception or routing. This explains the full-point pauses beside the enemy. Simply removing the guard would discard the existing protection against transient decoding errors.

The next targeted test should separately examine:

1. A bounded defer when a formation companion can still move this turn, with loop prevention and unchanged spacing constraints.
2. The missing-member case beside a field enemy: distinguish a transient identity failure from a lost member, and record any defensive action under the existing verified-unit controls.

Before a live tactical comparison, capture per-order unit identity, origin, proposed destination, observed result, nearby field enemies and identity transitions. Current records cannot reconstruct every successful step or adjudicate combat. A future replay needs a predeclared time budget above the previous 15-minute cap; the completed historical pair took up to 880 seconds, leaving little margin. Preserve the old timeout as a failed attempt rather than silently extending or replacing it.

No tactical rule, game binary or deployment was changed, and no new game was launched in this task.
