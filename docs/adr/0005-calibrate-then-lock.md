# 0005: Calibrate on build, check on the rest, lock before testing

Status: accepted, 30 Nov 2026

## Context

The exploration split 20 matches with seed 20261130: build 1886347, 1986691, 2006363, 2007448, 2007721, 2011166. The other 14 were run once by the frozen prototype and by the verifier, but never used to choose a number.

## Decision

Top speed and acceleration limit are set on the 6 build matches only, by the rule "tightest value with at most 1% violations". They are then locked in code and in `docs/PROOF.md` before any test on the 14 check matches. A number is never changed after seeing a check-match result.

## Consequences

Any later change to the model means a new calibration on build and a new lock, recorded in this folder.
