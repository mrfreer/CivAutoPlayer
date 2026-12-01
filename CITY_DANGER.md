# Our first trained Civ I model

October 17 update: a separate offline candidate is saved under
`models/city-danger-v1-20261017`. It uses 40,241 city-turn windows from 329
closed recordings (including partial games), with 18 distinct captures.
Original holdouts were preserved. On 45 new test recordings, both v0 and v1
missed all three captures; v1 added false alerts. It was not promoted and does
not affect running games. See that folder's `UPDATE_REPORT.md` and
`comparison.json` for the frozen comparison. Neither model is deployed.

This is a small logistic-regression model trained from scratch on our recordings.
NumPy supplies matrix arithmetic; the coefficients are fitted here, not downloaded
from a language model. Training is supervised city-risk prediction, not reinforcement
learning. It has no connection to game decisions and is not deployed.

## Initial frozen experiment

Artifacts: `models/city-danger-v0/model.json`, `REPORT.md`,
`training-report.json`, `heldout-predictions.jsonl`, `city-turns.jsonl`, and
`dataset-manifest.json`. The manifest records source files and hashes; the model
records training source hashes, dataset hash, NumPy version and random seed.

- 6,906 labelled city-turn windows from 22 fresh-game recordings.
- Only **four distinct captured cities**, spread over three games. Overlapping
  windows do not turn those into dozens of independent examples.
- Whole games separated into 16 training, three validation and three test games.
- Threshold selected using validation data only, never the test data.
- At that threshold, the model missed the one capture event in the test games.

The first model is therefore **not ready to control defense**. It has fitted
weights and learns a training signal, but has not demonstrated reliable warnings
on unseen games. Changing the threshold after seeing that failure would invalidate
the held-out result; it was left unchanged.

The prototype uses own-city features: population, defenders and defensive strength,
veterans, supported units, treasury, technology count, disorder, food/shields,
government, year, empire size and distance to other friendly cities. It produces
an uncalibrated risk score, not a trustworthy probability of losing the city.
Games and classes are weighted to reduce domination by long games and safe turns.

## Labels, censoring and leakage controls

The target is **observed capture within ten future turns**. It is narrower than
all possible city destruction or game defeat. Labels require decoded ownership
changing to another civilization, either from new structured telemetry or an
existing Chronicle line identifying the taker. Disappearances marked “nobody
(destroyed)” or with no ownership evidence are censored, not positive captures
or safe examples. A human-confirmed game defeat alone is not a city-capture label.

A safe label requires the same city ID and coordinates to remain ours throughout
all ten consecutive future observations. Missing turns, unexplained disappearances
and incomplete tails are excluded. Nonperiodic production-decision observations
cannot masquerade as extra turns. At most one periodic observation per turn is used.
Only closed episodes are read; active writers are not raced. Decoder/control quality
errors exclude the episode. Clean fully observed prefixes can be used even if the
game later exits unexpectedly: no defeat is inferred from that exit.

City names, run IDs, future outcomes and capture evidence are not model inputs.
Train/validation/test splitting is by whole games, with declared evaluation games
reserved for test. Standardization is learned from training data only. Historical
hidden-unit caches and ownership decoding can still be wrong, so these labels need
more independent confirmation. Mixed old bot policies are another limitation.

## Enemy telemetry and the baseline comparison

Old records did not store enemy proximity, so they cannot fairly reproduce the
three-square threat alert. Missing enemy data is marked unavailable, never treated
as zero nearby enemies. The initial report explicitly leaves that comparison blank.

The new recorder adds diagnostic ownership records and hostile military units
within six squares of our cities, using existing diplomacy flags. Treaty partners
are excluded. It preserves east-west world wrapping. A future tactical feature set
can use enemy counts/attack strength at three and six squares plus nearest distance.
Its baseline is explicitly “any hostile attacker within three squares,” not every
condition in the controller's garrison logic. Rule and model metrics are compared
on exactly the same held-out rows when these fields exist.

This data uses diagnostic memory, including hidden information; it is not a normal
fog-of-war player. More enemy telemetry does not itself make the model accurate.

## Collection and reproduction

The telemetry-enabled executable is built separately at
`dist-danger/Civ Auto Player.exe`. The existing long autoplay uses its original
executable and was not interrupted or switched. It will not acquire the new fields
until a future collection session uses the new build.

After stopping the current batch, a future collection session can use:

```powershell
python batch.py --output batches/danger-collection --bot 'dist-danger/Civ Auto Player.exe' --games 100 --turns 300 --max-attempts 100 --continue-on-failure --keep-awake
```

This command has not been run automatically. No learned scores affect gameplay.

To build a NEW version from subsequently closed recordings and train offline:

```powershell
python city_danger_data.py --runs-dir batches --output models/city-danger-v1
python city_danger_model.py --data models/city-danger-v1 --features own
```

Use `--features tactical` only after enough rich enemy telemetry has been collected.
It refuses to train without two-class training data. Keep versioned datasets and a
new, untouched evaluation set for later improvements; do not repeatedly optimize
against the v0 test capture. Prediction is available as the Python function
`city_danger_model.predict(model_dictionary, feature_dictionary)` for offline work.

Before deployment we need many more independent captures, reliable observations,
and a held-out comparison showing useful recall with acceptable false alarms
against the existing alert. No automatic promotion or continuous retraining exists.
