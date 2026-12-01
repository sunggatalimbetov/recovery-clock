# 0009: Upstream target

Status: accepted, 30 Nov 2026. Timing superseded by [ADR 0015](0015-unified-reachability-and-slices.md), 1 Dec 2026.

## Decision

After submission, open a PR adding the core as a features module to databallpy. Publish `recovery-clock` on PyPI as well, so the grant does not depend on one maintainer accepting the PR.

## Consequences

The core API stays small, depends only on numpy and pandas, and can move into databallpy unchanged.
