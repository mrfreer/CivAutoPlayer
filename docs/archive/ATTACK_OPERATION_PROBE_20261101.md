# Attack-operation diagnostic

Two archived starts were inspected by loading disposable copies with current local source. CIVIL2 qualified: an eligible hostile target, two recruited Catapults and one Phalanx, recorded strength 15 against required 4.8, retained home guard 2 against required 1. Some members were parked and all still needed assembly. CIVIL3 did not qualify: peace/hostility and unexplored-land filters rejected its targets. Remaining survey candidates were deferred after finding the first qualifying position; this is not a completed four-position survey.

The first experiment is two serial 20-native-turn replays of CIVIL2 with identical Army Aggressive control policy and paired seed. This diagnoses operation execution and repeatability; it is not a production-treatment comparison. The existing frozen sustained-army executable supports the control variant, and its relevant modules were checked against current source. The larger-army variant is disabled. No new treaty-breaking behavior is enabled.

Follow recruitment, activation, assembly, launch, attack orders, ownership change and retention. Attack orders alone do not establish combat or capture. Twenty turns may leave an operation unfinished; an unfinished operation is not automatically a failure. Report home-city losses as well as attack progress.

Each game has a 15-minute wall cap and five-minute native-progress watchdog. The controller runs one game at a time and stops on low commit reserve. A STOP file in the experiment directory requests termination of its owned run. No retries, uploads, model training, deployment or changes to original saves are included.

`build/attack-operation-probe-latest.json` points to the session, frozen controller, protocol and raw episodes. The runner writes `operation-trace.json` after completion. `build/attack-operation-survey-latest.json` contains the loaded-position evidence.

Next: identify the earliest failed transition in the operation. Repair or test that mechanism before adding production changes. If the operation executes, compare proactive production alone while keeping launch requirements fixed, then validate on additional independently selected positions.
