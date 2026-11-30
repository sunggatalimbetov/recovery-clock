# 0007: Seen or guessed players

Status: accepted, 30 Nov 2026

## Context

SkillCorner extrapolates players the broadcast camera cannot see. The prototype figure named two off-camera players.

## Decision

Every record carries whether the defender was seen at the loss and at the moment he got back. A player is only named, in figures or player results, if he was seen at both moments. Team clocks count everyone and report how many were guessed. Figures draw guessed players in grey without names.

## Consequences

The SkillCorner adapter must keep `is_detected`. kloppy users get "unknown" until kloppy keeps the flag.
