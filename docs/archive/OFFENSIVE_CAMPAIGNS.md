# Active siege campaign policy (October 20, 2026)

Published policy: `coordinated_siege_v3`. Local candidate: `capture_priority_v13`.

## Unit-control fixes

The staged native trial exposed an identification fallthrough: an unidentified
unit could reach military planning and receive Fortify despite the handler's
stated no-orders fallback. It now returns before planning, retries identification
within a bound, permits one verified no-orders input, and stops if unresolved.
Every action, including the first key, rechecks the current panel and popup.

A single memory candidate must agree with visible city anchors when available.
Equivalent co-located campaign attackers can share a movement command; the
specific unit is resolved by observing which candidate actually moved. Different
strengths, roles, and movement points remain ambiguous. Shared candidates are
not treated as one repeatedly stuck unit. Already-rallied attackers can join up
to the existing four-unit limit, avoiding an unassigned identical stack member.
Ambiguous attack inputs record candidate IDs instead of inventing a precise ID.

All 343 tests pass. The frozen executable passed seven screen cases; the local
Windows package passed its native manifest check and ZIP integrity check.
The native prepared-position trial moved the formation and sent three Catapult
city-attack orders at turn four. It did not establish a city capture.

The artificial basic smoke test is `comparisons/staged-siege-basic-20261020`.
It additionally replaces the starting Phalanx with an unfortified Militia and
removes target improvements; its scenario note lists these changes explicitly.
Staged results cannot satisfy the ordinary-run acceptance test below and must
never be uploaded, trained on, or represented as improved strategy performance.
It verified a Catapult capture of Gaza at 80 AD, turn four, after two attack
orders. The ownership watcher and in-game newspaper agree. The normal-game
acceptance test remains unmet; an unmodified trial with this candidate is under
`comparisons/capture-priority-normal-20261020`. See `CAPTURE_PROGRESS_20261020.md`.

## Capture-first acceptance test

The next offensive milestone requires an actual Catapult city-attack input and
the target city's subsequent ownership change in a native Civ game. Planning,
activation, launch, simulated combat, city founding, and surviving a turn horizon
do not satisfy it. Capturing and then holding the city are separate milestones.

The local candidate favors a staging city with recruitable troops over the
closest exposed city. Committed aggressive campaigns build missing attackers
after immediate defense and happiness, ahead of optional expansion and extra
garrisons. An aggressive campaign with at least three reserved units rejects the
exact peace-treaty menu captured in the failed 1 AD run. Other treaty wording and
fonts retain the previous handling; the speaker is not identified by this rule.
Other profiles and retreating/incomplete forces keep the peaceful policy.

Assembly diagnostics report actual unit positions, parked status, attack power,
required power, and the home guard. This makes a failure to launch diagnosable.
Staging cities must already have their required guard. A weak final attacker
cannot fill the last slot and immediately cancel a force that needs another
siege unit; it leaves that slot open, or is replaced when a stronger unit can
meet the launch requirement. The four-attacker limit and bounded assembly time
remain in force.
The aggressive profile now launches at 1.2 times screened target defense;
other profiles retain 1.5. Screening already multiplies decoded defender
strength by two, with additional terrain screening. This is a deliberate
increase in combat risk to exploit an earlier attack window, not a combat-odds
guarantee. Recruitment, activation, target screening and launch use the same
profile margin. Home-guard, escort, cohesion and full-movement checks remain.
While assembling, the force can switch to a weaker reachable hostile city
without releasing its troops or resetting its time budget. It rejects an
alternative whose known garrison count would exhaust its population before
capture. This remains a heuristic, not a guarantee against razing.

The native city watcher exposed a concrete roster failure: the small font read
BYZANTIUM as BY?ANTIUM. Roster matching now resolves a sufficiently readable
name uniquely against owned cities, with no leading-junk allowance. Ambiguous,
foreign, duplicate, and mostly unreadable names remain rejected. The real city
screenshot is a regression fixture; the selected Info-tab gate and exact-unit
activation verification remain required.
The aggressive profile can plan against a civilization without a peace treaty
before a formal war flag is set, and can reassign explorers as escorts. Existing
peace treaties remain protected. Stronger escorts take precedence over proximity.
A quiet secondary city may retain its existing Militia; incoming field threats,
riots, and the capital retain stronger requirements. The previous fixed target
defense cutoff of eight is replaced by a limit derived from up to four existing
attackers' strength (with eight as the floor for assembling a new army). Actual
recruitment, garrison and launch checks still apply. The live nearby Egyptian
city scored fifteen, exposing the old cutoff as a concrete planning blocker.

The saved-game loader now navigates the recognized five-option title menu and
verifies the load-option highlight instead of depending on an ineffective `L`
shortcut. All 337 tests and seven frozen screen cases passed for the v12 local
candidate. These checks alone do not establish a city capture.

Local native trials: `comparisons/capture-priority-loader-20261020` (600 AD) and
`comparisons/capture-priority-1ad-20261020` (1 AD), followed by the separately
versioned `comparisons/capture-priority-v7-20261020` and
`comparisons/capture-priority-v8-20261020`,
`comparisons/capture-priority-v9-20261020`, and
`comparisons/capture-priority-v10-20261020` (1 AD), each bounded to 40 turns or
20 minutes. These are functional trials from distinct unmodified saves. They
are not a controlled comparison of overall strategy performance. The initial
`comparisons/capture-priority-20261020` attempt failed during startup with zero
turns; that technical failure is retained separately. No new candidate has been
published to the server yet.
The lower-margin trial is `comparisons/capture-priority-v11-20261020`,
bounded to 40 turns or 15 minutes, from the same unmodified 1 AD save.
The final trial with city-name resolution and weaker-city retargeting is
`comparisons/capture-priority-v12-20261020`, with the same bounds and start.

## Live evidence as of October 20, 19:18 EDT

No verified campaign city capture or Catapult city-attack input has been recorded
in these functional tests. Passing code checks does not establish that the bot
can capture a Civ city.

- Published-policy 600 AD test: completed 60 turns, zero city attacks/captures,
  eight cities reduced to two. Campaigns withdrew without assaulting.
- Aggressive-guard intermediate candidate: completed 20 turns, zero city
  attacks/captures, eight cities reduced to six.
- Adaptive candidate: completed 30 turns from 600 AD (eight cities to four) and
  25 turns from 1 AD (nine cities to seven), with zero city attacks/captures.
  The 600 AD campaign lost its staging city at turn nine; the 1 AD campaign
  withdrew after peace at turn three. These are different starting positions,
  not a controlled comparison of performance.

The adaptive candidate requests additional attackers when the enemy reinforces
(up to four), protects its selected home guard from reassignment, and permits
the aggressive profile to retain one modern defender in a quiet secondary city.
It passed 326 automated tests, seven frozen screen cases, and the native worker
package integrity check. Package version: `20261020T231512Z`. This candidate has
not replaced the published package. Its live effectiveness remains unproved.

All functional-test telemetry stays local and is excluded from training.

## Published-policy changes

The saved records contained 78 aggressive-bot campaign plans and seven launches
across five games, but no recorded campaign capture. These counts cover the
deduplicated local batch episodes and downloaded server episodes inspected in
`build/aggression-review-20261020.json`; they are not a complete live-server census.

Changes:

- Parked units can be reserved for a campaign, but cannot satisfy its launch
  condition. The whole party must gather, have enough strength, retain its home
  garrison, and have verified active orders before a launch is announced.
- Surplus aggressive-bot defenders stay awake after required garrison,
  reinforcement and exploration work. Parked attackers can be activated through a
  verified own-city Info roster when the force can depart. Units waiting at the
  base remain parked while other members gather or the home guard is incomplete.
  The bot confirms the exact unit's changed state;
  failed clicks are blocked, and unverified city visits have a bounded budget.
  These activation visits preserve current production.
- Reserved escorts are excluded from the defenders that stay home. If that
  leaves too few, campaign production requests the replacement defender before
  additional attackers, avoiding an assembly deadlock.
- Attackers and escorts share one reachable approach square beside the target.
  The escort waits there while the strongest ready attacker enters the enemy city.
- An attacker needs at least one full movement point for the assault. A weaker
  ready attacker defers to a stronger one, retaining its opportunity to follow up.
- The launch strength margin remains 1.5 times screened defense. Retreat uses
  1.0 times screened defense so a viable surviving attacker can continue.
- Saved games use their explored-terrain mask for campaign routes. Unexplored
  terrain is excluded.
- A city with sufficient defenders can build campaign units despite nearby
  enemies. Existing emergency defense, modern-garrison, happiness and support
  limits retain priority.
- Fortified or sentry defenders inside enemy cities still count toward assault
  strength. They are excluded from incoming field threats when calculating the
  campaign's home-garrison requirement; active enemies and entrenched field
  troops still count. Shared emergency production rules retain their checks.
- Actual attack inputs emit `campaign_attack_order`, explicitly labeled as
  input sent rather than combat confirmed. City capture still requires observing
  the target city's ownership change; securing it additionally requires defenders.

Validation includes dormant-escort rejection, a bent-corridor formation, siege
attack ordering and movement strength, viable follow-up after a loss, saved-game
knowledge, attack telemetry, and frontline production with defense/support limits.
The complete suite passed 320 tests; the frozen bot passed seven screen cases.

The unchanged 600 AD saved position was used for the completed local functional
test under `comparisons/coordinated-siege-20261020`. Its negative live results
are listed above separately from rule-level checks. The test directory is marked
`TELEMETRY_LOCAL_ONLY`.
