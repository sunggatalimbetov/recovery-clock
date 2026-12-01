# 0010: Test points, checks and workflow

Status: accepted, 30 Nov 2026

## Test points

Tests attach only here, never below:

1. The maths: possible time and actual time functions, tested with hypothesis property tests. Widened 1 Dec 2026: 2D reachable lens, exact distance and reaction budget functions are tested with hypothesis property tests here too ([ADR 0015](0015-unified-reachability-and-slices.md)).
2. One call for the whole job: tracking plus losses in, one row per defender per loss out, tested on small made-up matches with hand-computed answers. Widened 1 Dec 2026: the per-loss outcomes that call is built from (window, records and why a loss was dropped) are tested at this point too.
3. The adapters: SkillCorner files and kloppy datasets, tested on tiny fake files written by the tests.
4. Calibration (added 30 Nov 2026): the grid sweep and the pick rule, tested on small made-up tables.
5. Pre-registered statistics (added 1 Dec 2026): the formulas in `PREREG.md`, tested on small made-up data with known answers.
6. The violation rule (added 1 Dec 2026, phase 5 finding 10): when a recorded time counts as a violation of a bound, tested on one-row made-up tables.
7. Recovery record measures (added 1 Dec 2026): recovery debt, seen at both, and the could-be-back and was-back counts by a time, tested on small made-up tables.
8. The counter moment (added 1 Dec 2026): which loss is picked for the figure and the replay, its could-have-stopped count and its title, tested on small made-up matches.
9. One call for off-ball runs (`match_run_verdicts`, added 1 Dec 2026): tracking plus off-ball runs and settings in, one verdict row per run out (verdict, reach gap, reaction budget, best-placed defender, seen flags, minimum-horizon drop reason), tested on small made-up matches with hand-computed answers ([ADR 0015](0015-unified-reachability-and-slices.md)).
10. One call for single-match debrief (`match_debrief`, added 1 Dec 2026): tracking plus losses and off-ball runs in, structured shortlist (transition buckets, off-ball run buckets and Sportscode/Metrica CSV timeline rows) out, tested on a small made-up match ([ADR 0015](0015-unified-reachability-and-slices.md)).

Every change is test-first: a failing test, then the smallest code that passes it.

## Checks

One command, `mise run check`, runs everything. CI runs the same command. It covers lint and format, types, tests, the no-comments rule, the import layers, the responsibilities list, no data files in git, spelling, secrets and workflow lint. CI also runs a real-data job on one SkillCorner open-data match and a vulnerability scan. A pre-commit hook runs the fast part; a pre-push hook runs the whole check.

## Workflow

One small PR per change, each in its own worktree. A separate read-only review agent checks every PR; confirmed findings are fixed in the same PR. PRs merge once findings are fixed and CI is green. Each phase in `docs/PLAN.md` ends with the author's approval.
