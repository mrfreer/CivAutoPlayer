# Government interaction repair

The recognized government dialog can open without a selected row. The old
selector immediately aborted if it could not find cyan pixels, and its
wide production-menu scan could also mistake unrelated map colors for a
highlight. Recognition-only screen audits did not exercise these failures.

The government selector now restricts highlight detection to the enclosing
dialog. If no row is selected, it checks two stable parsed frames, then sends
one Down key to establish keyboard focus. It reads the resulting row before
calculating any further navigation, and verifies the named target row before
Enter. No visible highlight after the bounded attempt still stops safely;
there is no blind confirmation fallback.

After the menu closes, the actual decoded government must match the intended
choice before revolution flags clear or `government_choice` is recorded. A
wrong/unavailable government causes `government_unverified`, not success.
Verified events carry `verified_by: decoded_government` and a log message.

Regression fixture: `tests/fixtures/government_unfocused.png`, the actual
failure from `parallel-test-20261018-090953`. Tests exercise unhighlighted
opening, focus acquisition, verified navigation, no-response refusal, unrelated
cyan pixels, and wrong government after dialog closure. All 209 tests pass;
the final government suite has 14 passing tests. Candidate executable:
`dist-government-focus/Civ Auto Player.exe`.

Live acceptance: `batches/parallel-test-20261018-092324`, two dedicated games,
each bounded to 150 turns / ten minutes. A watcher cleanly stops a worker
after its recorded decoded government is Monarchy. Such deliberate acceptance
stops are not full games or defeats. Results and evidence will be retained in
the batch's `government-acceptance.json`. No twelve-worker collection is run.

First pair outcome: worker 2 verified Monarchy at turn 60 and was deliberately
stopped. Worker 1 stopped at `science_highlight_unknown` before government.
The same bounded focus recovery and dialog-local highlight detection are now
applied to the science selector too, using the actual failed science frame
as `science_unfocused.png`. The final build has 210 passing tests and logs
initial highlight absence and rendering recovery as well as navigation-key
initialization. Final candidate: `dist-menu-focus/Civ Auto Player.exe`.

Final acceptance pair: `batches/parallel-test-20261018-092909`. The same watcher
stops each game only after a recorded decoded-government verification.

## Final live result

Both final trials passed and stopped cleanly after verified Monarchy:

- Worker 1: government choice at turn 34. Its government dialog had no initial
  highlight; one Down initialized focus, the named Monarchy row was verified,
  and decoded government confirmed Monarchy. This worker also exercised the
  same unhighlighted science-menu recovery.
- Worker 2: government choice at turn 41, independently verified from decoded
  government. This covers the already-highlighted path as well.

The exact recovery logs are at 09:31:38–09:31:40 in worker 1's `bot.log`.
Worker 2 verification is at 09:33:22. `government-acceptance.json` contains
both recorded events with `verified_by: decoded_government`. The test watcher
requested STOP only after those events; these are intentional acceptance
interruptions, not complete games. No DOSBox test processes remain.

The final shared-focus build passes 210 tests (including 15 government-suite
cases) and 10/10 packaged screen smoke cases. The parallel launcher now
defaults to `dist-menu-focus/Civ Auto Player.exe`; the other production,
counterattack, movement and explorer safeguards are retained. No large batch
was started. This fixes the reproduced focus failure and verifies resulting
government; it is not a guarantee against every future menu/control failure.
