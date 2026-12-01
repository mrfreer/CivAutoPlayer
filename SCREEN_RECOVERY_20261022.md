# Overnight full-screen and idle failures

Seven technical failures from October 21–22 now have replay fixtures and
specific handling. The separate 2060 AD Hall of Fame is an endgame report,
not one of these seven technical cases; this change does not claim a victory
or alter historical run labels.

| Saved failures | Cause | Handling |
| --- | --- | --- |
| Two idle screens | Notices spell the advance `MapMaking.` while the vocabulary uses `Map Making` | Match complete known advance names with whitespace ignored; require the adjacent `take` line and dialog frame. Acknowledge with Enter, at most twice on an unchanged notice. |
| Two leader offers/demands | Long narration/highlighting lowers paper-color agreement below the old threshold | Accept denser text while retaining enclosing horizontal rules and decorated rails. Read actual choices and highlight using the existing diplomacy policy. |
| Two welcome scenes | Two scene fonts are absent from panel OCR; unusual sprite graphics obscure the portraits | Read the complete fixed welcome phrase using separate verified glyph references, require a painted second line, and acknowledge with Space. Portrait animation cannot reset the two-attempt retry guard. |
| One city-founding animation | Generic unknown-screen wait expires after three seconds | Require the `founded:` title/date structure and a large coloured landscape. Send one Space, then allow up to 20 seconds for transition without repeated input. |

Scene glyphs live in `scene_text_glyphs.json`, bundled into the executable.
They do not teach or change the status-panel OCR dictionary. City names may
contain unfamiliar glyphs; recognition depends on the fixed title wording,
date structure and landscape, rather than one exact Rome screenshot.

Unknown full-screen and idle stops now retain the recent frame history.
Idle failures also save the final frame, in addition to the earlier warning.
Unknown scenes still receive no generic confirmation input.

## Verification

`test_overnight_scenes.py` checks the seven real captures, routing through the
controller, unchanged-page retry bounds, missing text/rails, and animation.
The new captures also join the full labelled screen-replay corpus. The frozen
audit includes all seven plus the seven prior technical-screen fixtures.

Results, executable hashes and the portable package location are recorded in
`build/scene-recovery-candidate.json`. The desktop candidate also includes the
preceding stable unit-selection changes. No bots are started and nothing is
deployed or uploaded to the remote server by this work.

These are offline recognition/controller checks. They do not prove that the
original saved games can resume, or that the unusual portrait rendering is
repaired. A bounded live test is still needed to measure recovery in gameplay.
