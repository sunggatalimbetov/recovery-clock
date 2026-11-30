# 0003: Provider-free core with two adapters

Status: accepted, 1 Dec 2026

## Context

kloppy reads SkillCorner tracking but not SkillCorner dynamic events (where losses come from), and it drops `is_detected`.

## Decision

The core takes plain arrays and a table of losses and knows no provider. Two adapters feed it:

- SkillCorner adapter (main path): reads tracking, `is_detected`, dynamic events and match metadata.
- kloppy adapter: any kloppy tracking dataset plus a table of losses (frame, losing team). A parity test checks it matches the SkillCorner adapter on one match.

## Consequences

Any provider kloppy supports works. An import rule in CI stops core modules importing an adapter.
