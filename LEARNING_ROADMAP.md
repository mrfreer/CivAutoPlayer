# Learning to play Civilization I with the existing bot

Implementation status: episode recording, production execution verification,
per-run evaluation reports, and verified train-split trajectory export are now
implemented. See `LEARNING.md`. Verified reset/paired evaluation and model
training remain future milestones.

Outcome labeling and opt-in production experience retrieval are now implemented.
See `PRODUCTION_MEMORY.md`. A frozen initial artifact contains 28 verified
unit-production experiences from one eligible run. No measured improvement or
weight updates have been demonstrated.

## Objective

Reuse the current DOSBox bot as the execution layer. Run a local language
model for strategic decisions, collect verified game trajectories, train
candidate policies, and promote candidates only after evaluation against
the current baseline. Improvement is measured, not assumed.

## What already exists

- `winio.py`, `ocr.py`, `menus.py`, `diplomacy.py`: screen and input handling.
- `gamestate.py`, `terrain.py`: structured memory observations.
- `civbot.py`, `production.py`, `workers.py`, `sites.py`: executable decisions.
- `brain.py`: local Ollama requests, option validation, rule fallback,
  and decision logging. Existing logs include `gemma3:12b` runs.
- `strategist.py`: plans with city roles and research goals.
- `chronicle.py`: turn snapshots and loss reports.

These components provide a starting agent, not a completed RL environment.
The current code has no optimizer or automatic model-weight updates.

## Local hardware and model approach

Observed on this computer: RTX 4070 Laptop GPU, 8188 MiB VRAM. Ollama has
gemma3:12b, deepseek-r1:14b, and llama3.3:latest installed.

1. Use the installed Gemma model as an inference baseline before downloading
   anything else. Measure response time, fallback rate, and game outcomes.
2. Benchmark quantized Qwen3-4B as a smaller inference candidate. This is a
   candidate, not a claim that it plays Civ better than Gemma.
3. Use a smaller checkpoint such as Qwen3-1.7B for initial adapter-training
   experiments. Determine actual memory use with short contexts and small
   batches; do not assume that inference fit implies training fit.
4. Keep inference and training separate. Ollama serves decisions; a training
   stack updates a checkpoint or adapter. Validate export/runtime support
   for the exact model before committing to an adapter format.

Official references:
- https://huggingface.co/Qwen/Qwen3-4B
- https://huggingface.co/Qwen/Qwen3-1.7B
- https://huggingface.co/docs/trl/main/grpo_trainer
- https://docs.ollama.com/import
- https://ollama.com/blog/structured-outputs

## Milestone 1: trustworthy experiments and trajectories

Add an episode recorder with a unique run ID, bot/config/model versions,
starting save identifier, difficulty, turn limit, and observation schema.
For each decision record:

    observation -> legal options -> proposed action -> safety override
    -> attempted action -> verified executed action -> next observation
    -> reward components -> terminal/truncated status

Log the final action after overrides. `brain.py` currently logs its own
answer before `civbot.py` may overrule it, so those rows alone cannot be
treated as accurate executed-action trajectories. Record model timeouts,
control failures, ambiguous memory state, and menu stalls separately.

Separate player-visible observations from diagnostic memory. Rival data
and hidden map information must not leak into an agent advertised as
playing with normal fog of war. A full-information experiment is also
valid, but should be explicitly labelled and evaluated separately.

Create dedicated experimental save files, a verified load/reset flow,
and independent training/evaluation start sets. Current save/load prompt
cancellation needs a controlled experiment mode, not blanket removal.
Check reproducibility rather than assuming saved state restores all RNG.

Initial baseline: fixed-turn runs with the rules policy and installed local
model, using paired starts where possible. Track menu reliability, completed
turns, city losses, expansion, research, military upkeep losses, and latency.
Stalls and user interruptions are truncations, not ordinary game defeats.

## Milestone 2: a narrow learning task

Start with city production. Keep movement, menu handling, and diplomacy
deterministic while learning one strategic decision type. Add research and
long-term plans after production improves on held-out games.

The first learning experiment can train a small action scorer from structured
features to rank legal builds. The LLM can propose plans while the scorer
learns which choices tend to work. This is cheaper than LLM reinforcement
learning and gives an independent baseline; the initial scorer can be
supervised rather than an RL algorithm.

For the LLM itself, begin with supervised fine-tuning on vetted examples or
preference training from alternative actions evaluated from the same saved
position. Do not copy every action from a winning game indiscriminately or
assume a plausible explanation proves an action was good.

## Milestone 3: actual reinforcement learning

Expose an environment interface: reset(start), observe(), legal_actions(),
step(action), and close(). A macro action might choose a city build and then
run the deterministic controller until the next decision boundary. Include
elapsed game turns when assigning delayed rewards.

TRL's GRPO trainer is a possible LLM training component; its documented
environment interface supports reset and environment-owned rewards. It
does not supply the Civ environment or solve reliable reset/execution.

Start rewards with survival and actual game outcomes. Test small shaping
terms for sustainable city growth, research, and retained productive cities,
with penalties for city loss and avoidable unit disbands. Do not reward raw
unit counts or founding cities without accounting for their sustainability.
Keep reward components visible to detect exploitation.

Use short branching scenarios before full campaigns. A single foreground
DOSBox session is slow and cannot safely act as several parallel rollout
workers. Large-scale training will require isolated emulator instances and
more reliable capture/input control; this is an engineering milestone.

## Milestone 4: evaluation and promotion

Train a candidate, freeze it, compare with the incumbent on held-out starts,
and retain both checkpoints. Track uncertainty and scenario coverage; a few
good games do not establish an improvement. Avoid tuning on the evaluation
set. Promote only if gameplay improves without unacceptable reliability or
latency regressions. A candidate may become worse and should be rejected.

## First concrete deliverable

The recorder and fixed-turn report are implemented. The next deliverable is
verified reset to repeat experimental starting states and compare Gemma with
the rules baseline on paired starts. No model downloads, training jobs, or
weight changes have been performed as part of this milestone.
