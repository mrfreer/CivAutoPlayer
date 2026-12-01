# Focused surprise-attack mechanism test

**The adjacent-city mechanism check passed.** Army Aggressive canceled the attack
at the treaty warning and kept peace. Surprise Attack authorized rival 4, selected
Break treaty, cleared the game's peace flag and spent the existing Catapult's
movement. No city capture or improved final score is established by this test.
All diagnostic DOSBox processes have closed.

## Why the earlier runs never rolled

Read-only surveys of the original saved positions explained the missing gates:

- Start 02: six mobile offensive units; the known Egyptian city Gaza was within
  three tiles, but Egypt had no signed peace. The Chinese had peace, but no Chinese
  city was explored.
- Start 03: a known peaceful English city existed, but the closest eligible mobile
  attacker was seven tiles away; the policy's limit is six. Peaceful Egyptian
  cities were undiscovered.
- The previously completed start-01 Surprise run had no attack-strength-three units.

The new diagnostic helper in `tools/surprise_diagnostics.py` explains every rival's
peace, explored-city and attacker-distance gates without consuming a random roll.
The production surprise policy source was restored byte-for-byte to its released
hash; adding diagnostic reporting did not change its probability or strategy.

## Final test setup and evidence

Output: `build/surprise-mechanism-test-20261024T013538Z`.

Both arms loaded identical copies of start 02. Only the copied save was edited:
the reciprocal Roman/Egyptian treaty words were set to peace, and the existing
veteran Catapult #12 was placed on the verified empty, explored forest tile
(50, 34), directly south of Gaza at (50, 33). Unit strength, movement allowance,
city defenses and the map were not changed. The original save's hash remains
unchanged. Initial loaded-state fingerprints and diplomatic table bytes matched;
the actual live Catapult position, terrain and reciprocal peace were verified.

The diagnostic harness requested one attack from the identified Catapult. It
deliberately bypassed the normal combat-strength/campaign screen and disabled
unrelated empire actions. This isolates the treaty UI and authorization path.
Seed **6** was deliberately selected to cover the acceptance branch: its roll was
**0.10149305673696585**, below the unchanged 0.20 threshold. This seed selection is
not an unbiased trial of the natural attack frequency.

| Observation | Army Aggressive | Surprise Attack |
|---|---|---|
| Initial peace verified | Yes | Yes |
| Actual treaty popup observed | Yes | Yes |
| Popup choice | Cancel action | Break treaty |
| Final peace flag | True | False |
| Catapult movement remaining | 1 | 0 |
| Catapult position | (50, 34) | (50, 34) |

The Surprise stream contains `surprise_eligibility_audit`,
`surprise_attack_opportunity` and `surprise_treaty_break_order`. Screenshots include
`army-aggressive/treaty-prompt.png`, `surprise-attack/treaty-prompt.png`, and each
arm's final frame. Raw initial snapshots, input records, save edit offsets and
source hashes are retained locally in the test folder.

Thirteen focused regression tests passed, including actual treaty-screen row and
highlight recognition, eligibility explanations, reciprocal-save edit limits and
coordinate-only staging. No new worker executable or remote deployment was needed
to establish this mechanism result.

## Preserved preliminary attempts

- `build/surprise-mechanism-test-20261024T012757Z`: an approach check from the
  original unit position, editing only peace. The control reached the popup and
  canceled. In Surprise, authorization occurred, but peace ended without our
  treaty-break order and the Catapult vanished from the decoded roster during
  the approach. That attempt did not verify a surprise attack.
- `build/surprise-mechanism-test-20261024T013305Z`: both arms rejected the initial
  staging setup before running any game orders. A terrain survey confirmed that
  the proposed (49, 32) tile was ocean. The final setup uses verified land.

These attempts remain preserved and are not counted as successes. None of the
engineered scenarios belongs in training data or win-rate comparisons. They are
stored under build with diagnostic metadata and local-only markers; nothing was
uploaded.

## What remains unproven

The normal bot must still assemble and move attackers, pass its ordinary combat
screen, hold captured cities and improve civilization outcomes. Those are separate
questions. This check establishes that an authorized Surprise bot can operate the
real treaty warning, while the ordinary aggressive bot keeps its treaty.
