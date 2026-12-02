# 0016: Off-ball run reachability parameter lock

Status: accepted, 2 Dec 2026.

## Context

[ADR 0015](0015-unified-reachability-and-slices.md) brought the provider-free 2D off-ball run reachability slice (`recovery_clock.runreach`) into `recovery-clock` under the same calibration governance as [ADR 0005](0005-calibrate-then-lock.md): calibrate strictly on the 6 build matches, lock the chosen numbers in code and an ADR before looking at the 14 held-out check matches, and never change a locked number after seeing a check-match result.

## Decision

Swept `(max_acceleration, velocity_margin, position_margin)` on the 6 build matches only (`scripts/runreach_calibrate.py`, 2,840 qualifying off-ball runs with `horizon >= 0.5 s`, 2,093 free runs), holding the shared top speed at `7.9 m/s` ([ADR 0004](0004-shared-top-speed.md)), `speed_margin = 0.0`, `reach_distance = 3.0 m`, `minimum_horizon_seconds = 0.5 s`, and the shared past-only smoothed velocity pipeline (`smoothing_seconds = 0.5 s`, `velocity_lag_seconds = 0.2 s`).

Grid: `max_acceleration in (5.0, 6.0, 7.0, 8.0)`, `velocity_margin in (0.0, 0.25, 0.5, 0.75, 1.0)`, `position_margin in (0.1, 0.2, 0.3, 0.5)` (80 combinations).

Pick rule (same 1% violation rule as [ADR 0005](0005-calibrate-then-lock.md)): among all combinations with defender-pair violation rate `<= 0.01` (`pair_soundness >= 0.99`), pick the tightest lens — highest `unreachable_of_free` share — breaking ties by smallest `(max_acceleration, velocity_margin, position_margin)`.

Locked values:

- **`max_acceleration = 5.0 m/s^2`**
- **`velocity_margin = 0.25 m/s`**
- **`position_margin = 0.1 m`**

On the 6 build matches at these locked values: defender-pair soundness `99.08%` (`pair_violation_rate = 0.00922 <= 0.01`), all-defenders run soundness `91.51%`, and `20.83%` of free runs proven unreachable.

## Consequences

- `RunReachSettings` defaults are locked to `max_acceleration=5.0`, `velocity_margin=0.25`, `position_margin=0.1` (with shared `top_speed=7.9` documented in [ADR 0004](0004-shared-top-speed.md), not calibrated).
- All four honest rivals (speed-only disc, momentum-only drift disc, 2D `unravelsports.time_to_intercept` at its upstream defaults `0.7 s` and `12.0 m/s`, and SkillCorner's nearest-defender-at-run-start heuristic) and the locked lens now run once on the 14 held-out check matches and are recorded in `docs/PROOF.md` section 12.
- Existing Recovery Clock locked numbers ([ADR 0011](0011-phase-2-lock.md), [ADR 0013](0013-time-to-intercept-rival-lock.md)) are untouched.
