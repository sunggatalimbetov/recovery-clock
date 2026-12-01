# 0015: Unified physical reachability engine and independent feature slices

Status: accepted, 1 Dec 2026. Partially supersedes [ADR 0001](0001-scope-and-done.md) (scope deferral of off-ball run reachability and post-submission release timing) and [ADR 0009](0009-upstream-target.md) (post-submission timing of PyPI and upstream PRs).

## Context

`recovery-clock` currently answers 1D goal-ward recovery after a possession loss, while [ADR 0001](0001-scope-and-done.md) deferred off-ball run reachability out of scope and [ADR 0009](0009-upstream-target.md) deferred PyPI publication and upstream PRs until after submission.

In practice, defensive transition recovery and 2D off-ball run reachability answer the same physical counterfactual from the same tracking primitives (shared past-only smoothed velocity and shared top speed), and shipping live PyPI and upstream `kloppy` / `databallpy` PRs before submission proves open-source impact directly while fixing `kloppy`'s dropped `is_detected` flag.

## Decision

Expand `recovery-clock` into a unified, provider-free physical reachability library while keeping the package name, every existing CLI command, every locked Recovery Clock parameter (`a = 5.0 m/s^2`, constant-speed rival `5.5 m/s`, time-to-intercept rival `0 s` failing the 1% rule, shared top speed `7.9 m/s`), and every pre-registered and ethics constraint ([ADR 0006](0006-preregistered-questions.md), [ADR 0007](0007-seen-or-guessed.md), [ADR 0014](0014-players-in-one-moment.md), `PREREG.md`) unchanged.

1. **Architecture (Ports & Adapters + Shared Kernel + Independent Feature Slices)**:
   - **Shared Kernel**: `match_model`, `kinematics`, `statistics`.
   - **Feature Slice 1 (Transitions — provider-free core)**: existing 1D goal-ward core modules (`envelope`, `team_clock`, `record_measures`, `attack_direction`, `recovery`, `report`, `open_questions`, `evaluation`, `evidence`).
   - **Feature Slice 2 (Off-Ball Runs — provider-free core)**: self-contained `recovery_clock.runreach` subpackage providing the 2D reachable lens, exact distance to the lens, bisected reaction budget, run verdicts, and off-ball run rivals and calibration.
   - **Adapters and wiring (outer shell)**: `skillcorner_adapter`, `kloppy_adapter`, `pipeline`, `figure`, `counter_moment` (SkillCorner-wired counter-moment picker), and CLI entry points.
   - **Enforcement**: `import-linter` contracts in `pyproject.toml` forbid Slice 1 and Slice 2 from importing each other, forbid both slices from importing any adapter, and forbid core modules from importing plotting libraries.
2. **Governance for Slice 2**: calibrate off-ball run reachability parameters strictly on the 6 build matches, lock them in a new ADR (ADR 0016) before running the single 14-match check evaluation, and record full results in `docs/PROOF.md` ([ADR 0005](0005-calibrate-then-lock.md)).
3. **Single-match analyst debrief and public API**: expose both slices independently at the top-level `recovery_clock` package and ship `recovery-clock-debrief` producing a structured shortlist and Sportscode/Metrica-compatible CSV timeline without cross-moment player ratings or rankings ([ADR 0014](0014-players-in-one-moment.md)).
4. **Pre-submission OSS release**: publish `recovery-clock` to PyPI and open focused upstream PRs to `kloppy` (preserving SkillCorner `is_detected`) and `databallpy` (contributing the pure-`numpy`/`pandas` core) before the 17 Dec 2026 submission. Submission deliverables stay unchanged: public MIT repo, README of at most 1,000 words with at most two figures, and a video of at most 3 minutes voiced by the author.

## Consequences

- `recovery_clock.runreach` can be developed, tested, imported and upstreamed without coupling to transition-recovery internals or any tracking provider.
- Every existing Recovery Clock output stays byte-identical (`mise run compare-outputs`).
- [ADR 0010](0010-workflow.md) adds `match_run_verdicts` and `match_debrief` as high-level test points.
