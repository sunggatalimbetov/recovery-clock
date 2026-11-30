# 0004: One shared top speed

Status: accepted, 30 Nov 2026

## Context

The prototype used each player's season psv99 from SkillCorner's aggregates. On the 14 check matches, with the acceleration limit calibrated on build, one league-median top speed was 0.05 s [0.04, 0.05] looser than per-player psv99. When both were tuned to the same validity on the check matches the difference vanished (-0.001 s, CI spans zero). Per-player psv99 buys at most 0.05 s and needs a second data file and a season aggregate that covers the very matches being judged.

## Decision

`max_speed` is one number with a documented default. Callers may pass one value per player. The tool no longer reads the aggregates file.

The default is 7.9 m/s: the median season psv99 of the 268 players in SkillCorner's open-data A-League 2024/25 physical aggregates (median 28.4 km/h; 10th to 90th percentile 7.4 to 8.4 m/s).

## Consequences

Input is tracking plus losses only. We accept up to about 0.05 s of tightness for one less data dependency. Phase 2 re-measures this on build after recalibration.
