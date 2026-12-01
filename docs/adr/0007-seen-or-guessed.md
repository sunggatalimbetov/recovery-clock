# 0007: Seen or guessed players

Status: accepted, 30 Nov 2026. Consequences amended 1 Dec 2026 for kloppy input, see the note below.

## Context

SkillCorner extrapolates players the broadcast camera cannot see. The prototype figure named two off-camera players.

## Decision

Every record carries whether the defender was seen at the loss and at the moment he got back. A player is only named, in figures or player results, if he was seen at both moments. Team clocks count everyone and report how many were guessed. Figures draw guessed players in grey without names.

## Consequences

The SkillCorner adapter must keep `is_detected`. kloppy users get "unknown" until kloppy keeps the flag. (Amended: see the note below.)

## Note, 1 Dec 2026: kloppy input

The kloppy adapter does not get a detection flag (kloppy 3.19.1 drops `is_detected`), so it marks every player as guessed, not "unknown" as said above. This is the safe side of the rule: no player read through kloppy is ever named, and reports on kloppy input count every record as guessed. On kloppy input, "guessed" means "not known to be seen". When kloppy keeps the flag, the adapter should pass it through.
