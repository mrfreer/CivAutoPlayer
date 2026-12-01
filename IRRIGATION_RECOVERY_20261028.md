# Irrigation, error-message resources and readiness repair

The overnight run ended 46 attempts with unit_readiness_timeout after failed
irrigation orders. All 46 had the same invalid selector owner/displayed pair
(-3988 / 5114); 45 showed a thin Civilization Note banner. The map panel still
showed a Settler, so the error scene was misrouted into unit readiness.

## Root causes and changes

**ERROR.TXT is a required game resource.** It contains the game's *NOWATER and
*NOIRR messages. build_worker_bundle.py excluded it as though it were a generated
log. The overnight packages and worker game folders lacked it. Comparison copies
also explicitly excluded it, and game-asset fingerprints ignored it.

Packages and comparison copies now retain ERROR.TXT; fingerprints include it.
Package construction checks for the expected water/irrigation message sections.
The rebuilt worker's integrity check requires game/ERROR.TXT, so an incomplete
bundle cannot silently pass validation. No historical recordings were modified.

The installed game text says that irrigation may use an adjacent river/ocean
or an irrigated **non-city** square. terrain.WorldMap.water_access previously
allowed an irrigated city as the source. That condition is corrected. Actual
river/ocean sources remain valid. Immediately before irrigation, the controller
rechecks the selected unit, exact square and current legal irrigation conditions.
Invalid jobs are remembered without sending an irrigation key. This preflight
is restricted to irrigation: strategic roads are not vetoed merely because
they provide no immediate trade yield.

worker_notice.py recognizes the Civilization Note title and red header on both
the malformed thin banner and the restored complete message. It routes these
before readiness and ordinary unit planning. A recent verified worker command
also supplies a strictly scoped recovery for the bannerless rejected-job state:
same native turn, civilization, unit cursor, position, recognized layout and
the observed rejection signature, within fifteen seconds of the command.

Recovery sends one Escape and observes for up to three seconds. It records the
rejected job and clears its assignment, invalidates cached selection/readiness
state, and requires the notice/rejected mode to disappear. An unchanged notice
stops with diagnostic evidence; there is no repeated Enter/Space sequence and
no guessed unit order. Strict unit-ID checks remain unchanged.

## Validation

- All **652 regression tests** passed, including resource preservation and
  hashing, mandatory-resource integrity checks, water-source legality, no-key
  irrigation preflight, preservation of strategic roads, exact notice matching,
  hidden-context rejection limits, one-Escape recovery and bounded failure.
- The saved-screen audit passed **81/81** cases. All 45 visible overnight banners
  are recognized; the one bannerless frame requires recent worker context.
- An isolated fresh Prince fixture moved its initial Settler by ordinary UI
  orders to dry land and deliberately sent one illegal irrigation command.
  This bypassed planner preflight only inside the diagnostic fixture; no RAM,
  resources or opponents were edited. The restored file rendered the complete
  water-access explanation. The first response still appeared as no popup to
  the old thin-banner detector, exercising the scoped hidden-context recovery.
  One Escape restored own selected unit 0 at native turn 1, normal play resumed,
  and the game advanced to native turn 7 with zero control errors.
- The complete captured notice was then added to recognition regression and
  screen-audit coverage. The final detector supports both complete and malformed
  forms. Frozen bot and worker code were checked against the final source.
- Two earlier saved-game fixture attempts did not exercise the rejection: one
  reached its target at the horizon, and another lost its Settler before arrival.
  Their failed coverage receipts and recordings are preserved. They are not
  represented as successful tests. The successful test is source execution plus
  frozen-code equivalence, not a separate frozen-executable gameplay replay.

## Local release

Version **20261028T160359Z** contains the repaired bot, rebuilt worker and the
required message resource. Manifest, ZIP, frozen-code and packaged-worker checks
passed. Receipt: build/irrigation-recovery-candidate.json. Desktop Autoplay,
twelve-hour and fresh-capture launchers now prefer this package. Earlier releases
remain available for rollback and historical reproduction.

Live fixture: build/irrigation-recovery-replay-latest.json, output under
comparisons/irrigation-recovery-20261028T155913Z. Final tests are in
build/irrigation-recovery-verified-tests.log; screen audit is in
build/irrigation-recovery-screen-audit.json. This validates a targeted recovery,
not an overall speedup or proof that every future worker failure is resolved.
No new overnight run was started. Records remain local and the remote server
has not been changed.
