# Science Bot — experimental rules profile

`--bot-profile science` focuses on research infrastructure and technologies
leading toward a spaceship victory. It shares defense, city spacing, support
limits, invested-project safeguards, exploration and disorder recovery.

The research order favors Writing/Literacy and University after basic survival
and government, then advances toward Space Flight, Superconductor and Fusion
Power using the existing prerequisite graph. Production gives safe cities
Libraries and Universities ahead of optional military reserves, supports early
expansion, and prioritizes Apollo Program and spaceship parts when actually
offered by the game. Optional offensive campaigns are disabled. Legal menu
availability and shared emergency defenses take precedence over the plan.

This is a strategy profile, not a trained ML model. Spaceship construction
priorities are implemented; automatic spaceship launch and confirmed science
victory recognition are not yet implemented. Do not describe the profile as a
demonstrated science winner. Its priorities require controlled A/B evaluation.

Rate changes now require a decoded-memory check after returning to the map.
A failed change records `rate_change_result` and waits three turns before
retrying that rate, allowing other city work to proceed. Selected menu text
alone is not treated as successful execution. Live rate-menu validation remains
necessary; this change does not establish why the original click failed.

Science is available in the bot/batch CLI, desktop launchers, collector profile
schema, package profile metadata, and worker menu (option 6). Mixed mode now
uses four profiles and accepts 4, 8 or 12 workers. The comparison option defaults to Balanced A/A and can select Balanced versus
Science with --compare-profile-a balanced --compare-profile-b science.
These are whole-profile comparisons, not single-rule experiments. Existing running
bots and the active A/A executable must not be modified midway.

The Science profile and these interfaces are published in the Windows package
20261019T210513Z, with collector compatibility and dashboard labels deployed.
The initial approval-service capacity block was resolved on October 19. This
release includes the later screen-recognition repairs. Publication and offline
tests do not establish live spaceship performance; the limitations above remain.
