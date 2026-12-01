# 0013: Time-to-intercept rival lock

Status: accepted, 1 Dec 2026. Supersedes the rival description in [ADR 0012](0012-reaction-delay-rival-lock.md).

## Context

ADR 0012's rival stood still for the reaction time, then ran at top speed. That is not unravelsports `time_to_intercept` (1.2.1, `unravel/soccer/models/utils.py`): `t = |u|·angle/π + τ + |d − (p + v·τ)| / v_max`. The player keeps his start velocity during the reaction time, pays a turning term, then runs at top speed in a straight line (phase 5 finding 1).

## Decision

The rival is a one-direction, goal-ward version of that formula. With the start goal-ward speed `v`, the angle is 0 when `v ≥ 0` and π when `v < 0`, so the turning term is `max(−v, 0)` seconds. Before the turning term plus `τ` nothing is reachable; after it the reach is `v·τ + v_max·(t − turn − τ)`.

Two choices differ from a literal port:

- Goal-side means at least the required distance. A defender who passes it during the reaction time counts as there at `τ`; upstream (arrival at a point) would charge the way back. This only makes the rival earlier, never later.
- `v_max` is the shared top speed (7.9 m/s, ADR 0011) alone, as upstream uses one `max_object_speed`. The other rivals use the higher of top speed and start speed.

Calibrated on the 6 build matches only (`exploration/data-build`), grid 0.0 to 2.0 s in 0.05 s steps, ADR 0011 numbers fixed. **No reaction time meets the 1% rule.** At 0 s the rival misses on 14.5% of 595 achieved recoveries (mean slack 1.41 s); every longer reaction time misses more (0.15 s: 17.0%; 2.0 s: 61.3%). All misses at 0 s come from defenders running away from goal at the loss (30% of those 287), none from defenders already running back (split by the sign of the start speed in a one-off look at the build records, not a repo command): the turning term charges a defender's speed in seconds, so one jogging upfield at 2.8 m/s pays 2.8 s to turn.

The reaction time is locked at **0 s**, the value closest to the rule, and reported as failing it (`rival_reaction_time_meets_target: false` in `calibration.json`). The acceleration limit and constant-speed rival reproduce at 5.0 and 5.5.

## Consequences

`RecoverySettings.rival_reaction_time = 0.0`. The ADR 0011 numbers are unchanged. The rival is measured once on the check matches, and PROOF sections 3, 5 and 11 and the proof figure are redone. Documents say the upstream formula, pointed at a goal-side target, is not a valid bound on build; they never call it calibrated by the 1% rule.
