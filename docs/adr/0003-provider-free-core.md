# 0003: Provider-free core with two adapters

Status: accepted, 30 Nov 2026

## Context

kloppy reads SkillCorner tracking but not SkillCorner dynamic events (where losses come from), and it drops `is_detected`.

## Decision

The core is `envelope.py` and `team_clock.py` (the maths), plus the recovery pipeline that turns tracking arrays and a table of losses into records. It knows no provider. Two adapters feed it:

- SkillCorner adapter (main path): reads tracking, `is_detected`, dynamic events and match metadata.
- kloppy adapter: any kloppy tracking dataset plus a table of losses (frame, losing team). A parity test checks it matches the SkillCorner adapter on one match.

## Consequences

Any provider kloppy supports works. An import rule in CI stops core modules importing an adapter.
