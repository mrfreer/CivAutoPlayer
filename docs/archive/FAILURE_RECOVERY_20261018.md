# Screen failure investigation and candidate

The initial server snapshot contained 59 recordings: 37 confirmed defeats,
six technical failures, two interrupted records, one turn horizon, and 13
records without final summaries. Defeats are not technical failures; unfinished
records are not proof of running games.

## Reproduced evidence

Four Builder failures have local screenshots under the October 18 18:44:04
batch. Copies at native game resolution are in `tests/fixtures/failure_*.png`.

| Run | Reason | Completed turns | Finding |
| --- | --- | ---: | --- |
| 20261018T234907_4932c3c2 | unrecognized_idle_screen | 361 | Saved frame has an End of Turn prompt; current source already recognizes it. |
| 20261018T235008_e594072b | unrecognized_idle_screen | 469 | Saved frame is a newspaper acknowledgement; current source already recognizes it. |
| 20261018T225036_3fde732a | unknown_fullscreen | 399 | Emissary question is readable although the surrounding map capture is corrupted. |
| 20261018T230607_4f0270d5 | production_title_unknown | 132 | Production rows are readable; the first glyph of Zimbabwe is unknown to OCR. |

Static replay does not establish why the two idle runs failed at runtime.
Frame timing and runtime glyph state remain possible causes. Preserve these
cases in regression coverage rather than claiming their original causes solved.
All four being Builder games is a correlation, not evidence of personality causation.

## Changes

- Identify the emissary header, question, relative row positions, black Yes
  text and cyan selection before confirming. Map pixels do not need to be intact.
- Bound unchanged emissary confirmations to two, resetting after leaving the
  prompt. Missing text or highlight causes no new confirmation action.
- Preserve an unknown initial production-title glyph. Resolve damaged names
  only against a unique, equal-length known city with at least three readable
  letters. Ambiguous or missing matches stop input.
- Add all four screens to offline replay and focused recovery tests. Existing
  unknown-screen tests still prohibit blind confirmation.

## Validation

- 70 targeted screen/menu/government tests passed.
- Full discovery: 241 tests passed (`build/failure-recovery-full-tests.log`).
- Rebuilt executable passed `--help`; build log is `build/recovery-build.log`.
- Candidate SHA256: `451326ce8713830be45f82af88f80298e47348a71f678ce4ad1a69c75967c038`.
- Candidate path on server: `/var/lib/civwine/candidates/recovery-20261019/Civ Auto Player.exe`.
- A separate ten-turn Wine evaluation validates startup/gameplay and ingestion.
  Run `20261019T004154_a27c5313` completed ten turns, founded one city and
  uploaded 56 events with no upload errors. Its finalized horizon summary was
  verified through the website API before promotion. A horizon is not a victory
  or proof of long-game reliability.
- The exact candidate binary was promoted and the always-on service resumed.
  Code fingerprint: `b456dbf4bca9ebbc40c544bbc4bcbc60841b0c011900eb24943e695e9ab02b76`.
  The prior binary is retained at `/opt/civ-wine/civbot-before-recovery-20261019.exe`.
- Five focused recovery tests also pass, including a controller-level check
  that ambiguous names send no production input.
- Website result rows now include the reason for each technical failure.

The server remains a continuous evaluator, not an automatic code repair system.
The Windows executable is built locally. Existing desktop processes keep their
already-loaded versions; the downloadable Windows ZIP is a separate artifact.
