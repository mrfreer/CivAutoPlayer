# Prompt Catapult deployment

Policy `prompt_siege_deployment_v17` passed all 359 regression tests, all seven frozen screen checks, and Windows package manifest verification.

New Catapults, Cannon and Artillery no longer default to waiting in their home city after checking for nearby counterattacks. With at least one dedicated defender left home, they move toward an explored hostile city's rally position. When no hostile city is known, they move along explored land toward a frontier to reveal adjacent terrain. At a target they wait for the campaign assault order; an ordinary deployment order is not evidence of combat.

Campaign assembly now occurs on a reachable land tile outside the city, approximately two tiles from the target. Reserved parked troops can be activated and mobilized before the entire force is ready. Siege can depart with one dedicated home defender, while escorts still honor their home garrison requirement. Army-aggressive campaigns may launch with one sufficiently strong attacker and an escort; other personalities retain the two-attacker launch minimum. The existing strength screen, treaty exclusions, movement checks, and campaign budgets remain.

Siege may now travel before the escort reaches the rally. The overnight test should measure departure delay, field losses, actual city-attack orders, and ownership changes separately. A dispatch order or army launch is not a capture.

Deployment uses `siege_deployment_order` events, including unit ID/type, turn, origin, destination and reason. The recorded unit snapshots can verify subsequent physical departure; first appearance is still not an exact production-completion timestamp.

The V16 desktop segment `batches/attacking-12hour-20261021T225913Z` stopped cleanly for this update, retaining its data. Twelve V17 workers started at 8:25 p.m. EDT in `batches/attacking-12hour-20261022T002526Z`. Their original deadline remains October 22 at 6:59 a.m. EDT. Both folders contain `POLICY_UPDATE.json` linking the segments. Results remain local; no server deployment or data upload occurred.
