# Local defensive counterattacks

The rule policy can now build one mobile reserve per city, preferring Catapult
among early choices and Cannon/Artillery/Armor when available. Dedicated
garrison, disorder handling, available technology/menu choices and support
budget remain prerequisites. A threatened city can request a reserve; peaceful
cities prepare one after at least two cities exist and city size reaches three.
Existing reserves supported by or standing in the city count against the cap.
This is a production rule, independent of the offline city-danger ML candidate.

Attackers no longer become routine scouts. Before a sortie, a city must retain
its required number of dedicated defenders. The reserve checks hostile field
stacks within three tiles of a friendly city and within a route of three steps.
Peace treaties, foreign cities, strong stacks and unreachable targets are
excluded. Strength screening uses decoded attack/defence, veteran/fortified
flags and a conservative rough-terrain multiplier; it is a heuristic, not
calibrated combat odds. Targets are reconsidered on every active-unit decision.
Blocked directed moves use the movement guard. When no target qualifies,
reserves return to the nearest friendly city and skip their turn while staying
available for later threats. Required garrisons are not sent out to pursue.

Movement verification now looks up IDs within our civilization. The earlier
implementation searched all civilizations even though IDs are local to each
civilization; it could inspect the wrong unit. This may explain part of the
large overnight rejected-move count, but that count has not been reclassified.

Validation: 190 automated tests pass (`build/counterattack-tests.log`), including
production cap/upkeep checks, peaceful units, strong targets, naval targets,
foreign cities, garrison preservation and duplicate IDs across civilizations.
`counterattack_order` records an order, not proof of a successful attack.
New build: `dist-counterattack/Civ Auto Player.exe`.

Live smoke trial `batches/parallel-test-20261018-081812` completed 150 turns
in 399 seconds, with no control failure. It remained a one-city empire with
limited upkeep and did not produce a reserve or demonstrate a counterattack.
This verifies basic live operation, not combat effectiveness. The parallel
launcher now defaults to this experimental build for the next games. No
new twelve-worker or overnight batch was started.
