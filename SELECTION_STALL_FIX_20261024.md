# Unit selection stall repair

The fresh Science run at batches/single-science-diagnostic-20261024T223941Z stopped after 96 completed turns, while acquiring another unit after Rome production. The final frames were a readable map; no crash dialog appeared. The historical attempt has no final stack or selector snapshot, so its exact internal path cannot be conclusively replayed.

## Confirmed retry defect and repair

Unit capture failures cleared the separate unresolved-location retry counter. Conversely, passing the screen/memory capture checks cleared the capture instability timer before a unit had actually been located. Alternating these failures could evade both limits. A stable new-panel branch also returned before its timeout check.

The full unit acquisition now shares one deadline, cleared on successful identity resolution or handoff to a different UI scene. At fifteen seconds it can issue one native Wait (W), only with a current map, readable matching panel, matching civilization, eligible roster unit, and a stable memory selection signature. Wait cycles the active unit without moving it or changing its standing orders. If acquisition is still unresolved by thirty seconds, or that recovery cannot be validated, input stops with saved frames and a specific failure reason. No movement, fortification, disbanding, or memory writes are used to guess an identity.

An exhausted unit may still advance to a new stable panel during capture. Its reacquisition deferral preserves the shared deadline, so repeated tail observations no longer renew the wait.

Telemetry now records unit_selection_retry_started, unit_selection_wait_recovery, and unit_selection_recovered. Existing bounded unidentified-unit and exhausted-unit safeguards remain.

## Evidence

- 496 regression tests pass, including alternating capture/location failures, repeated stable tails, unsafe recovery rejection, and successful reset after acquisition.
- Frozen executable recognizes all 20 labelled screenshots.
- Disposable native saved-game recovery probe: actual city return followed by an injected location failure; Wait changed selection from Settlers #9 to Catapult #12, identification succeeded, and every unit record remained unchanged. This is a recovery mechanism check, not strategy evidence. See build/selection-recovery-probe-latest.json.
- Native method-traced ordinary city returns continued without reproducing the historical stall. See build/stall-transition-probe-latest.json.
- Packaged ten-turn Science smoke: see build/selection-stall-smoke-latest.json.

This fixes the demonstrated unbounded acquisition retry path. A longer ordinary run is still needed to establish whether it also eliminates the historical stall. No long batch, remote deployment, upload, or model training is part of this repair.
