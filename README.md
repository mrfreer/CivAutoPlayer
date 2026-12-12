# CivAutoPlayer — A Pure-Vision Autonomous Player for 1991 *Civilization I*

> **Watch the bot play live:** [https://civ.freerschool.com](https://civ.freerschool.com) *(live 3-second snapshots served via Cloudflare Pages + R2)*

An open-source research and engineering project building a **pure vision-only** autonomous player for original 1991 **Sid Meier's Civilization** (DOS, 320×200 VGA) running inside DOSBox—no game API, no modified game files, and **zero memory reading** inside the gameplay agent.

Co-engineered by a computer science professor and modern AI coding agents (OpenAI Codex and Google Antigravity), this repository is both a working *Civilization I* bot and an empirical case study in **long-horizon autonomous agents** and **AI-assisted software engineering**.

| *R.S.S. Caesar* assembled & launched from raw pixels | Live launch banner (`320×200`) | Alpha Centauri victory cutscene |
|---|---|---|
| ![R.S.S. Caesar HUD](tests/fixtures/spaceship_launched_hud.png) | ![Launch Banner](tests/fixtures/spaceship_launched_live.png) | ![Alpha Centauri Victory](tests/fixtures/victory_alpha_centauri_cutscene.png) |

---

## Verified Results (Chieftain Science / Spaceship Victory)

Using the pure-vision controller (`civ_env/` + `civ_world/` + `civ_strategy/`), scored externally by an isolated read-only RAM referee (`civ_eval/`):

| Run | Mode | Outcome | Launch → Arrival | Turns / Wall Time | Empire at Victory | F6 Tech Parity | Mean Perception Accuracy |
|---|---|---|---|---|---|---|---|
| `20261211T022805Z` | Checkpoint (`1750 AD` save from our own Turn-0 pure-vision game) | **`spaceship_victory`** | **1914 AD → 1940 AD** | 140 turns / 22.8 min (`9.8 s/turn`) | 5 cities, 39 pop, 24 bld, **0 riots**, Republic | **51 / 51** (100%) | **93.85%** |
| `20261212T040556Z` | Same checkpoint (final committed codebase) | **`spaceship_victory`** | **1913 AD → 1939 AD** | 139 turns / 22.5 min (`9.7 s/turn`) | 5 cities, 39 pop, 24 bld, **0 riots**, Republic | **52 / 52** (100%) | **90.72%** |
| Full Turn-0 runs (`4000 BC`) | Fresh random Chieftain maps (`550–625` turns) | Space Race / multi-module ships | — | `~60–90 min` | Up to 5 cities, 43 pop, **0 riots across 600 turns**, **37–38 techs by 1 AD** | **56/56 – 63/63** (100%) | ~71–91% |

> **Transparency on scope & integrity:**
> - **Pure vision-only player:** `civ_env/`, `civ_world/`, and `civ_strategy/` never import `gamestate`, `terrain`, or `ReadProcessMemory`. Fog of war is respected by construction, enforced by automated tests in [`test_architecture_boundaries.py`](test_architecture_boundaries.py).
> - **Isolated read-only referee:** `civ_eval/` inspects DOSBox memory strictly read-only *outside* the agent to score perception accuracy, count native turns, and detect Victory/Defeat. Zero RAM state flows back into the player.
> - **Checkpoint verification:** End-to-end automated Spaceship Victories (`1939 AD` and `1940 AD`) were verified from a Turn-350 (`1750 AD`) checkpoint saved from one of our own Turn-0 pure-vision games so late-game Space Race iterations take ~22 minutes instead of 90+ minutes. Full Turn-0 (`4000 BC`) runs reliably play 550–625 turns with 0 riots and 100% F6 tech parity, assembling multi-module starships; pushing full Turn-0 win rate higher and advancing to Warlord/Prince are the next milestones.
> - **Test suite:** **844 / 844** automated unit and captured-screen regression tests passing (`python -m unittest discover -s .`).

---

## Architecture

Following the project reset in [`CHARTER.md`](CHARTER.md), the system is decomposed into four clean packages with strict one-way dependencies:

```mermaid
flowchart LR
    DOS["1991 Civilization I<br/>(DOSBox 320x200 VGA)"]
    ENV["civ_env/<br/>Pure-Vision Decoders &amp;<br/>Verified Input Controller"]
    WORLD["civ_world/<br/>Fog-of-War-Safe<br/>WorldBelief State"]
    STRAT["civ_strategy/<br/>100% Pure-Python<br/>1991 Civ I Science Planner"]
    EVAL["civ_eval/<br/>Isolated Read-Only RAM Oracle<br/>&amp; Benchmark Harness"]

    DOS -- "320x200 RGB pixels" --> ENV
    ENV -- "Verified keyboard &amp; mouse" --> DOS
    ENV --> WORLD
    WORLD --> STRAT
    STRAT -- "(decision, reason)" --> ENV
    DOS -. "Read-only RAM (grading only)" .-> EVAL
    WORLD -. "Perception accuracy scoring" .-> EVAL
```

* **`civ_env/`** — Frame normalization, exact 320×200 screen classification (`ScreenKind`), map/panel/minimap/city/F1/F6/Spaceship/Quiz/Diplomacy decoders, DOSBox turbo-cycle config generation, and the closed-loop `VisionController`.
* **`civ_world/`** — Persistent `WorldBelief` model (minimap viewport registration, discovered cities, buildings, techs, gold, tax/luxury/science rates, stalled-city tracking) updated purely from `VisionObservation`s.
* **`civ_strategy/`** — 100% pure-Python strategic planner (`civ1_rules.py`, `science_agent.py`) with zero PIL, OCR, Windows, or DOSBox dependencies and zero *Civilization II* hallucinations. Runs offline in milliseconds.
* **`civ_eval/`** — Turbo DOSBox pilot runner (`pilot.py`) and strictly external RAM oracle (`oracle.py`) for perception scoring, turn heartbeats, and automated `SPACESHIP_VICTORY` / `CONQUEST_VICTORY` / `DEFEAT` detection.

---

## What We Learned Building This With AI Coding Agents

Early in the project, development hit a classic AI-assisted engineering wall: **we were accumulating complexity faster than we were accumulating intelligence.** Fixing one late-game issue silently broke something else; dead scripts and experimental flags piled up; a local LLM integration (`brain.py`) added latency without measurable win rate; and every experiment required a 30–60 minute Turn-0 run.

Four disciplined changes broke the plateau:

1. **A 1-page charter and ruthless pruning ([`CHARTER.md`](CHARTER.md)):** Locking down pure-vision boundaries, targeting Chieftain Science Victory first, pausing the LLM, deleting dead scripts, and enforcing boundaries in unit tests.
2. **Separating the player from the referee:** Keeping the agent 100% pure vision while letting `civ_eval/` grade every turn against ground truth eliminated blind debugging.
3. **Cutting feedback-loop latency:** Combining DOSBox `cycles=max` turbo tuning with mid-game `.SVE` checkpoints turned 60-minute guess-and-pray runs into 8–22 minute surgical iterations.
4. **Turning every live failure screenshot into a permanent test fixture:** Nearly every major breakthrough came from saving the exact failing 320×200 frame in `tests/fixtures/`, diagnosing it offline in seconds, and locking in a deterministic regression test.

---

## A Museum of 320×200 Bugs

Almost none of the bugs that blocked victory were glamorous “AI reasoning” failures. Nearly all of them were concrete perception, timing, palette, or state-machine edge cases:

1. **The 7-pixel vs. 8-pixel F6 font collision** ([`f6_52techs.png`](tests/fixtures/f6_52techs.png))  
   Early-game F6 Science Reports space tech names generously. Once a civilization knows ~40+ technologies, 1991 *Civ I* quietly packs them at a **7px row pitch**, while `ocr.LINE_H` is `8px`. Row `y+7` bled into the top stroke of the next same-colored tech name, silently dropping 13 of 52 technologies. Cropping each 7px row onto an 8px background strip restored **52/52 (100%)** character-exact OCR in [`civ_env/advisors.py`](civ_env/advisors.py).
2. **Dark navy `(0, 0, 48)` is not black `(0, 0, 0)`** ([`spaceship_type_dialog.png`](tests/fixtures/spaceship_type_dialog.png))  
   The Spaceship screen loads `sp256.pal`, rendering its `Type?` subpart picker (`Habitation / Life Support / Solar Panel`, `Propulsion / Fuel`) and HUD labels in dark navy `(0, 0, 48)` instead of black `(0, 0, 0)`. To human eyes it looks black; to an exact-pixel matcher it was invisible.
3. **The 0.4-second spaceship draw race condition**  
   Once a ship has 10+ `SS Structural` girders, *Civ I* takes ~0.3–0.45s to animate drawing the ship *before* popping up the `Type?` dialog. Without a frame-settle wait, pressing Space to close the Spaceship screen landed directly on the newly popped dialog and picked the default subpart every time.
4. **The ambiguous “President” header & Democracy Senate collapses**  
   In 1991 *Civ I*, **both** Republic and Democracy title the leader `President Caesar`. Parsing only the leader line tricked the bot into thinking Republic was already Democracy; once fixed, upgrading to Democracy late-game caused repeated Senate-collapse Anarchy loops. Staying in Republic—which grants the identical `+1 Trade/tile` bonus with zero Senate collapse risk—kept all 5 cities riot-free and productive.
5. **`"building"` matched `"build"` on the Apollo Program**  
   Matching `"apollo program"` + `"build"` caused *"Romans have started building Apollo Program"* to falsely flag Apollo as completed, looping production switches while sitting on 1,200+ gold. Matching `"builds"` / `"built"` / `"completed"` (and treating `"Apollo Program"` appearing in a city build menu as authoritative proof it is not yet finished) eliminated the bug permanently.
6. **The ghost starship (`Population: 00,000` & `Mass: 0 tons`)** ([`spaceship_zero_pop_100prob.png`](tests/fixtures/spaceship_zero_pop_100prob.png))  
   When a rival captures your capital mid-Space-Race, *Civ I* destroys your unfinished spaceship. Rebuilding produced a 6,100-ton ship with `100%` Support, `200%` Energy, `100%` Fuel, and `Prob. of Success: 100%`—with no `LAUNCH` button because `Population` was `00,000` (missing Habitation). Meanwhile, unconnected first Components/Modules *before* Structurals legitimately show `Mass: 0 tons`. Tracking peak observed mass (`_max_mass_tons_seen >= 400`) and closed-loop 6-metric HUD self-correction handles both cases cleanly.

![Late-game 52-tech F6 Science Report at 7px pitch](tests/fixtures/f6_52techs.png)

---

## Broader Takeaways

- **Reliable plumbing beats heavier “brains” on 500-turn control loops.** A clean, deterministic, inspectable classical planner paired with verified visual perception outperformed a slow LLM loop and made every failure reproducible in milliseconds.
- **Fast, honest measurement is the highest-leverage engineering investment.** Separating the pure-vision player from the read-only referee, introducing checkpoints, and turning live failures into unit tests mattered far more than any single heuristic tweak.
- **With AI coding agents, the human’s core job is scientific and architectural direction.** When code generation becomes abundant, problem framing, strict module boundaries, pruning, and honest evaluation harnesses become the real differentiators.

---

## Running Tests & Playing Locally

> **Note:** Original 1991 *Sid Meier's Civilization* DOS binaries are copyrighted and are **not** included in this repository. Running live DOSBox games requires your own copy of *Civilization* (DOS) and [DOSBox](https://www.dosbox.com/). All **844 offline unit and captured-screen tests** run without DOSBox or game files.

### Setup
```bash
pip install pillow numpy
```

### Run the Test Suite (844 tests, no DOSBox required)
```bash
# Full repository test suite
python -m unittest discover -s .

# Focused pure-vision, strategy, and architecture boundary tests
python -m unittest test_vision_foundation.py test_science_agent.py test_architecture_boundaries.py -v

# Local HTTP server / telemetry tests
python -m unittest discover -s tests/server
```

### Run the Pure-Vision Pilot in DOSBox (Windows)
```bash
# Fresh Turn-0 Chieftain game at turbo cycles
python -m civ_eval.pilot --turns 650 --difficulty chieftain --cycles max --max-seconds 7200

# Resume from a mid-game .SVE/.MAP checkpoint folder (fast Space Race iteration)
python -m civ_eval.pilot --save-dir path/to/checkpoint_dir --turns 200 --cycles max --max-seconds 2600
```

Outputs (JSON telemetry, perception accuracy samples, decision logs, and live spaceship/victory captures) are written to `build/vision-pilot-<timestamp>/` and `build/vision-pilot-latest.json`.

---

## Repository Map

- [`CHARTER.md`](CHARTER.md) — Project charter, pure-vision contract, and anti-sprawl guardrails
- [`civ_env/`](civ_env/) — Pure-vision screen classifier, pixel/OCR/minimap/advisor decoders, DOSBox turbo launcher, and `VisionController`
- [`civ_world/`](civ_world/) — Fog-of-war-safe `WorldBelief` state model
- [`civ_strategy/`](civ_strategy/) — Pure-Python authentic 1991 *Civilization I* rules (`civ1_rules.py`) and Science/Spaceship planner (`science_agent.py`)
- [`civ_eval/`](civ_eval/) — External read-only RAM oracle (`oracle.py`) and live benchmark runner (`pilot.py`)
- [`test_vision_foundation.py`](test_vision_foundation.py), [`test_science_agent.py`](test_science_agent.py), [`test_architecture_boundaries.py`](test_architecture_boundaries.py) — Pure-vision fixture, strategy, and architectural invariant tests
- [`tests/fixtures/`](tests/fixtures/) — Captured 320×200 DOSBox regression frames (F1, F6, quizzes, diplomacy, spaceship assembly, launch, and victory)
- [`docs/archive/`](docs/archive/) — Historical experiment reports and pre-reset notes
