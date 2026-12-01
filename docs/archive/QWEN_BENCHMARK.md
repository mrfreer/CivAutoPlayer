# Qwen3 4B Instruct candidate

Installed October 16, 2026: `qwen3:4b-instruct`, Ollama ID `0edcdef34593`,
approximately 2.5 GB download. Current rules-only autoplay was left running.

Six saved production situations from the earlier Gemma memory pilot were each
replayed with and without the frozen memory artifact. Each used the existing
JSON protocol, 80 output tokens and a 20-second deadline. Arm order alternates
across cases. Warm-up is reported separately. These are development prompts,
not a gameplay comparison or evidence of stronger strategy.

| Execution | Without memory | With memory |
|---|---|---|
| CPU | 6/6 valid; mean 9.24 s, max 13.44 s | 6/6 valid; mean 13.26 s, max 18.38 s |
| Confirmed GPU | 6/6 valid; mean 3.19 s, max 3.38 s | 6/6 valid; mean 3.29 s, max 3.48 s |

Exact results and raw requests are under `benchmarks/qwen3-4b-instruct/cpu` and
`benchmarks/qwen3-4b-instruct/gpu-confirmed`. The latter's `hardware.txt` records
Ollama reporting 100% GPU execution.

## Loading and hardware

The first GPU load exceeded 20 seconds and was canceled. After CPU testing,
an automatic request reused the CPU-loaded model. That interrupted comparison
is preserved as `auto-cpu-partial`; it is not a GPU benchmark. Explicit GPU
offload then succeeded in about 28.5 seconds including loading and response.
The subsequent confirmed-GPU saved-prompt comparison completed successfully.
Gemma's earlier CUDA failure did not establish that all models could not use
this GPU.

The candidate bot allows up to 120 seconds for one-time model warm-up, then
restores the 20-second production deadline. Use `ollama ps` to verify actual
hardware: omitting `--brain-cpu` alone does not prove GPU execution.

## Strategy limitations

Qwen chose **Settlers in every measured situation**, with and without memory.
Only two of six choices agreed with the rules baseline in each arm. Agreement
is diagnostic, not ground truth, but this shows a strong expansion bias.
Memory did not change actions in this sample. The smoke test also gave poor
advice about an undefended city. No stronger play has been demonstrated.

The candidate retains the empty-city defense guard and adds rejection of
size-one Settlers and Settlers when support is full. Raw proposals and safety
overrides remain separate in logs. No model weights were trained or updated.

## Candidate build and future pilot

`dist-qwen/Civ Auto Player.exe` is built separately to preserve the active
baseline. The regression suite passes 110 tests, including safety overrides
and restoration of the decision timeout after warm-up.

After stopping/pausing long autoplay, a separate single-attempt pilot can use:

```powershell
python batch.py --output batches/qwen-game-pilot --bot 'dist-qwen/Civ Auto Player.exe' --games 1 --turns 300 --max-attempts 1 --brain qwen3:4b-instruct --production-memory memory/production-v1.json
```

This command was not automatically run. Omit the memory flag for a model-only
arm. Current fresh starts are unpaired; verified matching starts are still
needed before claiming an improvement from memory.

The reusable offline CPU benchmark is:

```powershell
python benchmark_model.py --episodes batches/memory-pilot-20261016 --output benchmarks/new-qwen-check --samples 6 --cpu
```

Remove `--cpu` for automatic hardware selection, then verify with `ollama ps`.
Do not run CPU and GPU tests concurrently; runner reuse/reloading confounds timing.
