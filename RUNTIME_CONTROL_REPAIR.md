# Runtime controller repair — October 17, 2026

Candidate: `dist-runtimechecked-v2/Civ Auto Player.exe`.

## Changes

- Government and science menus locate their enclosing black frame and read
  only the text-safe interior. Frame rules that join unexplored black map
  pixels are handled using the title row's horizontal limits.
- Small technology notices use the same bounds, including multiword advances.
- Vocabulary matching tolerates exact-letter case/spacing variations such as
  `MapMaking`, without teaching glyphs against a differently spaced label.
- Diplomacy recognizes the paper texture, enclosing rules and decorated rails
  without assuming warm paper. Option bullets supply their own ink color;
  highlight detection uses contrast with the paper, including dark fills.
- Science choices use the verified list selector. Selection verification waits
  for rendering, and menu-acceptance waits ignore unrelated cursor/map animation.
- Government/science highlight failures get semantic reason codes rather than
  being misleadingly reported as production failures.

## Evidence

171 automated tests pass, including an archived real OCR cache and later-era
diplomacy themes. The **packaged executable** passed all 312 labelled audit
frames using `C:/Users/David/AppData/Local/CivAutoPlayer/glyphs.json` (176 glyphs).
This includes the 118 audited continuous-run failures, the earlier 193-frame
corpus, and the live compound-spacing regression. Results are in
`build/control-repair-packaged-v2.json`. No generic confirmation-key fallback
was added, and the running games' OCR cache was not reset.

The first live candidate stopped after 18 turns because `MapMaking` was missing
from its recognized choices. That frame is now a regression fixture. Its records
are retained in `batches/parallel-test-20261017-142614`.

Final-build live validation: `batches/parallel-test-20261017-143152`.
Recorded-frame recognition is not proof of every future screen or action.
The rare production stall's original cause is unconfirmed; semantic acceptance
waits address premature retries, but a genuine input failure still stops safely.

## Deployment

The original continuous batch's twelve supervisors were stopped cleanly and
their data preserved. The user then explicitly requested twelve more workers
for a fresh twelve hours. The replacement batch is
`batches/parallel-test-20261017-181538`, using this build, no turn cap,
automatic retries, and a twelve-hour limit per worker. Its expected finish is
approximately 6:15–6:18 a.m. October 18, local time.
