# 0004: One shared top speed

Status: accepted, 1 Dec 2026

## Context

The prototype used each player's season psv99 from SkillCorner's aggregates. On the 14 check matches a single league-median top speed was equally tight at equal validity (difference -0.001 s, CI spans zero).

## Decision

`max_speed` is one number with a documented default. Callers may pass one value per player. The tool no longer reads the aggregates file.

## Consequences

Input is tracking plus losses only. One less data dependency and one less claim to defend.
