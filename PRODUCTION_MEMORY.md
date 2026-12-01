# Production experience memory

The first learning milestone is an optional, frozen collection of past production
experiences. Retrieval adds examples to the local model's prompt. This is not
fine-tuning, reinforcement learning, or evidence that the policy improves.
Rules-only play remains available without any memory setting.

## Outcome labels

Reports distinguish `confirmed_defeat`, `survived_horizon`, `interrupted`,
`technical_failure`, `unknown`, and `unfinished`. Victory can currently only
be human-confirmed. Process exits and old automatic defeat flags are not proof
of defeat. New automatic confirmation requires no cities and no units in two
observations on different turns after cities previously existed. A city loss
with surviving Settlers never suffices. This conservative memory-based check
still depends on observation accuracy; defeat-screen recognition is future work.

Human observations are saved in a separate `outcome.json`; raw episodes are
never rewritten. For example, the user-witnessed barbarian capture in
`batches/validation-20261016` has a human-confirmed defeat annotation.

To annotate an episode you actually watched:

```powershell
python outcomes.py 'path/to/episode' --outcome confirmed_defeat --evidence 'What you saw happen'
```

Existing annotations cannot be overwritten by the command. Outcome labels and
data quality are separate: a confirmed defeat does not excuse capture errors
or unverified actions. Technical failures remain excluded from memory exports.

## Build the data and memory artifact

```powershell
python production_memory.py --runs-dir batches --output memory/production-v1.json
python evaluate.py --runs-dir batches --output memory/baseline-report.md --json memory/baseline-report.json
```

The builder also writes `production-v1.transitions.jsonl`, the verified dataset
underlying the index. Only train-split, quality-eligible episodes enter it. Every
example requires a memory-verified executed action and a later observation.
Unverified building selections, unresolved final actions, technical failures,
and evaluation runs are excluded. Deltas have no numeric reward assigned.

The initial artifact contains 28 verified unit-production experiences from one
eligible 300-turn rules run. This is a small, biased dataset, not 28 examples of
optimal play. Building and wonder choices currently cannot be verified and
therefore are not represented. Missing building examples are not evidence
against constructing buildings. Later rebuilding may change these counts.

## Enable memory explicitly

For a direct bot run on an already opened game:

```powershell
& '.\dist\Civ Auto Player.exe' --brain gemma3:12b --brain-cpu --production-memory memory/production-v1.json --difficulty prince --turns 300 --no-wait
```

For a fresh, single-attempt batch (when ready to start another game):

```powershell
python batch.py --output batches/memory-pilot --bot 'dist/Civ Auto Player.exe' --games 1 --turns 300 --max-attempts 1 --brain gemma3:12b --brain-cpu --production-memory memory/production-v1.json
```

Neither command is run automatically. The flag requires a local-model setting.
Without the flag, the model receives no retrieved experience. The flag changes
production prompts only, even when other model-driven decisions are enabled.

The artifact is loaded once before the episode and identified by SHA-256 in
metadata. Retrieval filters current legal options, difficulty, government,
disorder state, observation mode, and the current run ID. It ranks nearby
city size, garrison, unit support, technology count, and empire size. Up to three
examples are supplied, at most two per historical run. Retrieval does not rank
examples as good or bad. Prompts label empire metric changes as observational,
with no causal attribution to the build. Production traces retain example IDs,
the artifact hash, the full model prompt, the model proposal and any safety
override. Existing fallback, garrison and support checks remain active.

## Measure before claiming improvement

Compare rules, model without memory, and model with a frozen memory artifact.
Reports group memory fingerprints separately. Reserve evaluation games that
will never enter the artifact and use verified matching starts for paired
comparisons. Verified save/load and paired-start evaluation are still missing;
current random-start results must be treated as unpaired observations.

Do not train on an evaluation run or rebuild the artifact midway through an
evaluation series. Model latency and fallback rate must be measured too: a
memory prompt may make CPU inference slower. No live model-with-memory quality
comparison or model-weight training has been performed yet.
