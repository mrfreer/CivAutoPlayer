# Repository baseline

This repository starts with the November 30, 2026 working source snapshot.
It is not the previously validated November 15 executable and is not a claim
that the current player passes the 100-turn reliability milestone.

## Included

- Python gameplay, controller, experiment, and reporting source.
- Launch scripts, deployment templates, and dashboard source.
- Tests and curated screen/memory fixtures; quiz reference images and OCR data.
- Existing engineering reports, preserving the project's documented history.

The first commit records the current state. Earlier development is documented
in the dated reports; it has not been reconstructed as fictional Git commits.

## Local-only material

The original workspace retains Civilization game files, DOSBox distributions,
save/map files, frozen builds, experiment recordings, model artifacts, telemetry,
credentials, and generated test reports. These are excluded from Git. Nothing
is deleted by setting up this repository.

Historical reports contain references to those local artifacts and machine
paths. A fresh clone will not contain those targets. Several launchers and
integration tests still require local assets and receipts under `build/`.
The fixed-save benchmark generator is tracked; its generated plans and saves
remain local. Do not assume a clean clone can immediately run the full game.

The root allowlist in `.gitignore` deliberately excludes unknown file types
and new top-level directories. When adding a new source directory or asset,
review and update the allowlist rather than force-adding generated output.

## Validation at import

The engineering review recorded 71 passing focused tests. Full discovery ran
876 tests with 3 failures and 23 errors, including restricted local socket
access and existing launcher/profile/overlay issues. See `ENGINEERING_REVIEW.md`.
No full-suite success, live benchmark success, or new validated release is
implied by this initial import.

## Working convention

Keep `main` as the recorded project baseline; use short-lived branches for
changes, with focused checks and explicit evidence before merging. Record the
exact commit and runtime configuration in future experiments. Tag a release
only after its stated acceptance tests pass. Keep the previous validated
executable and its original receipts locally for comparison.

The repository is initially private. No open-source license is being assigned
as part of the import; publication and licensing are separate decisions.
