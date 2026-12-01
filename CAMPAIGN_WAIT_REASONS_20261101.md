# Explicit campaign wait reasons

Local source now emits `campaign_order_blocked` for every campaign-order wait/defer branch, with identical consecutive decisions deduplicated per unit within a turn. A changed reason/context or a new turn is recorded again. Events are flushed immediately after selecting the order, including at the last decision before a run ends.

Reasons: `unit_identity_unconfirmed`, `at_assembly_destination`, `at_retreat_destination`, `at_hold_destination`, `no_reachable_approach`, `escort_holding_approach`, `escort_not_at_assault_square`, `insufficient_movement`, `no_ready_attacker`, `stronger_attacker_first`, `no_route_with_current_constraints`, `no_companion`, and `formation_spacing`.

Each event records phase, unit identity/type/role, origin, target, approach, applicable goal, remaining movement and current member positions/movement/parked flags. Formation failures include proposed destination and companion distances. Deferrals identify the chosen leading attacker. Route failures include blocked squares, rejected edges and the bounded search limit; they do not claim that no route can ever exist. These explanations describe planner decisions, not verified execution or combat. Home-guard overrides retain their existing separate `attacker_wait` reason, and assembly strength is still recorded in `campaign_assembly_status`.

Validation: 59 focused tests passed. A separate deterministic comparison of 400 generated party states against the previous frozen controller source returned identical orders across assembly, march, retreat and hold. This is decision-equivalence evidence, not a gameplay outcome.

No new executable was built, no games launched, and no server or stable package changed in this logging-only task. The next test executable must include these source changes before new events will appear. Previous recordings cannot retrospectively supply these reasons.
