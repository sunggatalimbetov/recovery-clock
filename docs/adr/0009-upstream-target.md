# 0009: Upstream target

Status: accepted, 1 Dec 2026

## Decision

After submission, open a PR adding the core as a features module to databallpy. Publish `recovery-clock` on PyPI as well, so the grant does not depend on one maintainer accepting the PR.

## Consequences

The core API stays small and numpy-only so it can move into databallpy unchanged.
