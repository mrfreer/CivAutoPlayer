# Continuous-run failure analysis — October 17, 2026

Snapshot: 118 technical stops in `batches/parallel-test-20261017-120016`.
The running games were not changed during this audit.

| Screen family | Failures | Evidence |
|---|---:|---|
| Government selection | 91 | 90 idle stops plus one misleading `production_highlight_unknown` reason |
| Diplomacy | 22 | Unknown fullscreen scenes with blue/cyan paper, pink text, and later-era decorations |
| Technology-taking notices | 3 | Small `Egyptians take Monarchy` / `Mongols take Bronze Working` dialogs |
| Science selection | 1 | Unknown fullscreen screen is a science-advisor choice menu |
| Production selection | 1 | Repeated Phalanx selection reached `production_stalled` |

These add to 118. The original reason codes were 93 idle stops, 23 unknown
fullscreen stops, one production stall, and one unknown production highlight.

## Reproduced government failure

The current source parser recognizes 89 of the 93 idle screenshots with the
repository glyph dictionary. Three of the others are technology notices and
one is another government dialog.

Replaying with the packaged application's effective dictionary (the persistent
`C:/Users/David/AppData/Local/CivAutoPlayer/glyphs.json`, merged with bundled
glyphs) recognizes zero of these 93 screens as government menus. There are no
conflicting letter mappings. Instead, the extra learned glyphs recognize dialog
border pixels as `t`: rows become `t Despotism t` and `t Monarchy t`. The parser
tolerates leading noise but fails on the trailing recognized border. This is a
widget-boundary problem and a missing runtime-configuration regression test,
not evidence that the letters themselves were learned incorrectly.

## General conclusions

1. About 77% of stops belong to government selection, so this is primarily a
   recurring menu bottleneck, not 118 unrelated failures.
2. OCR must operate inside detected dialog/text bounds. Recognizing more
   glyphs must not make border or map pixels invalidate correct menu text.
3. The previous diplomacy generalization was too narrow: it still requires
   warm paper colors and dark text. Later themes violate both assumptions.
   Dialog geometry, paper/ink contrast, and choice-state verification need to
   be separate from palette and decoration.
4. Regression replay must exercise the deployed executable's persistent OCR
   state as well as a clean source dictionary. Both are legitimate runtime
   configurations.
5. Failure names need semantic context: a government highlight failure was
   called a production failure because those menus share the selector.
6. The single production stall needs separate action-timing/confirmation
   investigation. Its cause is not established by this visual audit.

Next priorities: bound government/menu text regions, test against the real OCR
cache, broaden theme-independent dialog recognition, then investigate the rare
selection-confirmation stall. No new model training is needed to address these
controller failures.
