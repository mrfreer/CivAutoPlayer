# Civilization I Autoplayer — Project Charter

**Effective:** November 30, 2026 (baseline `d4a8988`)

This charter defines the non-negotiable architectural boundaries, scientific rules, and engineering guardrails for every human and AI session working on this repository.

## 1. Mission & Victory Ladder

- **Goal:** Build a genuinely competent autonomous player that **wins** original 1991 Sid Meier's Civilization (DOS, v474.05) in DOSBox without human intervention.
- **First Victory Path:** **Science / Spaceship Victory** (expansion, Monarchy → Republic/Democracy economy, Railroads, Caravans, Apollo Program, Spaceship assembly and launch). Conquest and amphibious warfare follow after Science victory is repeatable.
- **Difficulty Progression:** Prove repeatable end-to-end wins on **Chieftain → Warlord** before returning to **Prince / King / Emperor**.

## 2. Perception & Integrity Contract

- **Gameplay Agent = 100% Pure Vision-Only:** The playing agent perceives Civilization strictly through the 320×200 VGA screen and acts strictly via keyboard and mouse input. It must **never** read DOSBox RAM during gameplay decisions; fog-of-war is respected by construction.
- **Evaluation Harness = Isolated Read-Only RAM Oracle (Allowed):** The external benchmark/scoring harness may read DOSBox RAM read-only *solely* for ground-truth evaluation (scoring perception accuracy of the agent's belief map, counting exact native turns, and detecting Victory/Defeat). Zero RAM data may cross from the harness into the agent.

## 3. Target Architecture

We are decomposing the legacy monolith (`civbot.py`) into four clean packages with strict one-way dependencies:

1. **`civ_env/`** — DOSBox capture, exact 320×200 pixel/sprite/minimap/font decoders, explicit Screen State Machine, and verified `Action -> ActionResult` input primitives.
2. **`civ_world/`** — Persistent, fog-of-war-safe World Belief Model built purely from screen observations (minimap viewport tracking, tile/city/unit map, `F1`/`F6`/City Screen advisor syncing).
3. **`civ_strategy/`** — 100% pure-Python strategic planner (no Windows, PIL, OCR, or DOSBox imports; deterministic and unit-testable in milliseconds).
4. **`civ_eval/`** — Tiered benchmarks, mid-game frozen `.SVE` capability scenarios, DOSBox cycle/speed tuning, automated Victory/Defeat detection, and isolated RAM oracle scoring.

## 4. Explicitly On Hold / Retired

- **On Hold:** Ollama LLM integration (`brain.py`), `production_memory.py`, and supervised `city_danger_model.py` / `learned_defense.py`. Do not spend effort on ML/LLM layers until the pure-vision agent wins Chieftain and Warlord reliably.
- **Retired:** Personality tournaments, `berzerker`, `surprise-attack`, and ad-hoc `expansion_trial.VARIANTS` / `CIV_*` feature flags.

## 5. Engineering Guardrails (Anti-Drift Rules)

1. **No Additive Sprawl:** Do not add new root `.py` scripts, `CIV_*` environment flags, `dist-*` build folders, or dated root `.md` memos. Archive historical notes under `docs/archive/` and delete superseded code (Git preserves history).
2. **Always-Green Core Suite:** Every change happens on a short-lived Git branch off `main`. Core unit tests must be **100% green** before merging. Do not write new tests that bypass constructors via `Bot.__new__(Bot)` to poke private attributes.
3. **1991 Civilization I Accuracy Only:** Every building, wonder, technology, unit, and combat/yield formula must match 1991 Civilization I (never Civilization II).
4. **Tiered Fast Benchmarks:** Validate strategy changes with offline deterministic tests and fast mid-game `.SVE` capability scenarios (20–50 turns) before running long multi-hour full games.
5. **Pre-Declared Kill Criteria:** Every experiment declares its pass/fail gate before execution. Failed experiments are removed from `main`.
