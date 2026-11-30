# 0011: Phase 2 lock

Status: accepted, 30 Nov 2026

## Context

Phase 2 changed the model: start velocity from past positions only (PR #9), one shared top speed (PR #10), seen-or-guessed marks (PR #11), and calibration that sweeps each grid on its own (PR #4). With the prototype's `a = 4.0 m/s^2`, the envelope broke on 2.2% of build recoveries, above the 1% rule in [ADR 0005](0005-calibrate-then-lock.md).

## Decision

Calibrated on the 6 build matches only (`exploration/data-build`, the split in ADR 0005), and locked:

- acceleration limit `a = 5.0 m/s^2` (0.67% violations, 595 achieved recoveries);
- constant-speed rival `5.5 m/s` (0.67%);
- top speed `7.9 m/s`, the documented default from [ADR 0004](0004-shared-top-speed.md), not calibrated.

The values are the defaults in `RecoverySettings` and are recorded in `docs/PROOF.md` sections 2 to 4.

## Consequences

Phase 3 runs the pre-registered tests with these numbers. They are not changed after any check-match result. The numbers were set on A-League broadcast tracking; for another league or provider, users rerun `recovery-clock-calibrate` on their own matches.
