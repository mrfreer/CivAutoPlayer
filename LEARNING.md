# Local learning experiments

This is the data and evaluation foundation. It does not update model weights
or claim that repeated play alone teaches the model. Everything described
here runs locally, using the existing bot and Ollama.

## Record a rules baseline

From this project directory, start or manually load Civilization, then run:

```powershell
python civbot.py --turns 50 --runs-dir experiments --label rules-baseline --split eval --start-id manual-start-A --difficulty prince --seed 42
```

Each run creates a unique directory containing `metadata.json`, append-only
`events.jsonl`, and a final `summary.json`. An abruptly killed process may
have no summary; reports flag it as unfinished rather than guessing its result.

The packaged executable accepts the same options. Without `--runs-dir`,
Python records under the project `experiments/`; the executable records under
`%LOCALAPPDATA%\CivAutoPlayer\experiments`. Use an explicit directory when
mixing Python and executable runs. `--no-record` disables the recorder.
`--no-wait` avoids the executable's final Press Enter prompt.

## Run the existing local model

Check that Ollama is running and `ollama list` includes `gemma3:12b`.
Manually reload the same experimental starting save before comparing policies:

```powershell
python civbot.py --turns 50 --brain gemma3:12b --brain-scope production --runs-dir experiments --label gemma-baseline --split eval --start-id manual-start-A --difficulty prince --seed 42
```

The default model scope is now production only: deterministic strategy,
research, movement, and UI handling remain the controller. Use
`--brain-scope all` to include model plans and research as before.
Ollama must have the named model installed; no run command downloads it.

`--seed` controls Python tie-breaking, not Civ world generation or its RNG.
`--start-id` and `--difficulty` are declarations, not verified game state.
The current reporter explicitly labels comparisons unpaired. Automated,
verified save/load/reset is the next prerequisite for controlled experiments.
Do not compare continuations of one game as if they had identical starts.
`--new-game prince` is for a fresh startup; it refuses to send setup keys
into a game that is already open.

## Collect separate training games

Use different starts from the evaluation set and set `--split train`:

```powershell
python civbot.py --turns 50 --brain gemma3:12b --runs-dir experiments --label gemma-training --split train --start-id train-A --difficulty prince
```

Train is the default split, but make it explicit in experiment commands.
Give evaluation starts distinct labels and keep them out of training.

## Build a report and export data

```powershell
python evaluate.py --runs-dir experiments --output experiments/report.md --json experiments/report.json --export-training experiments/training.jsonl
```

The report lists per-run outcomes, grouped gameplay metrics, execution
verification, model request time, fallbacks, overrides, suspected upkeep
losses, and technical errors. Groups separate code version, model digest,
policy scope, declared difficulty, turn limit, and split.

Technical failures, missing observations, interrupted runs, and mismatched
production are excluded from gameplay aggregates and training export.
Switching away from DOSBox is recorded as a normal focus pause, not a control
error; resuming an otherwise healthy recording does not invalidate it.
Reaching a turn limit is truncation, not a win. City loss can be a terminal
defeat when the recorder observes the last owned city disappear. Victory
detection is not implemented yet.

Training export includes only completed train-split runs and unit builds
verified against their live production code, with a subsequent turn
observation. It excludes unverified buildings, failed inputs, and unresolved
last actions. A verified action is not necessarily a good action.

## Record semantics

- `decision.trace.raw_model_choice`: the model's returned choice, even if invalid.
- `decision.trace.proposed_action`: validated model choice or rules fallback.
- `decision.trace.override`: why a safety rule changed that choice.
- `decision.selected_action`: the choice the controller attempted.
- `action_result.executed_action`: populated only after memory verification.
- `transition`: next-turn observation and elapsed turns for a verified action.

Metric changes are shared world outcomes, not isolated causal effects of
one decision. Reward is deliberately `null` until we define and test an
objective. Do not feed all rows directly into an optimizer as positive examples.

Current policy observations use diagnostic memory and can include hidden
rival/map information. Files are labelled `diagnostic_memory_not_fog_of_war_safe`.
This is not yet a fair fog-of-war agent. The observation's unit count also
inherits the existing decoder's hidden-unit cache uncertainty.

## Validation and next milestone

```powershell
python -m unittest test_experiments test_bot_recording test_navigation test_menus test_scouts -v
```

Next: verified experimental save/reset, paired baselines across held-out
starts, trustworthy reward design, then a small learned action scorer or
adapter fine-tuning. See `LEARNING_ROADMAP.md` for the longer plan.
