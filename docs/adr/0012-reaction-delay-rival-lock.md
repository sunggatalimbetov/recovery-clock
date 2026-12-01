# 0012: Reaction-delay rival lock

Status: superseded by [ADR 0013](0013-time-to-intercept-rival-lock.md), 1 Dec 2026

## Context

ADR 0008 puts an unravelsports-style `time_to_intercept` rival (reaction delay, then top speed) on the proof figure. Its delay must be set like every other number: on the 6 build matches by the 1% rule, before it is measured on the check matches ([ADR 0005](0005-calibrate-then-lock.md)).

## Decision

Calibrated on the 6 build matches only (`exploration/data-build`), grid 0.0 to 2.0 s in 0.05 s steps (the exploration verifier's step; a coarser grid would only make the rival looser), with the ADR 0011 numbers fixed: reaction delay **0.15 s** (0.34% violations, mean slack 2.11 s; 0.2 s gives 1.34%). On 595 achieved recoveries, 0.34% is 2 violations, so the pick is noisy. It runs at the shared top speed, or the start speed if higher. The acceleration limit and constant-speed rival reproduce at 5.0 and 5.5.

## Consequences

`RecoverySettings.rival_reaction_delay = 0.15`. The ADR 0011 numbers are unchanged. The rival is measured once on the check matches for the proof figure.
