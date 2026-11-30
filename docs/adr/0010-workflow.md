# 0010: Test points, checks and workflow

Status: accepted, 30 Nov 2026

## Test points

Tests attach only here, never below:

1. The maths: possible time and actual time functions, tested with hypothesis property tests.
2. One call for the whole job: tracking plus losses in, one row per defender per loss out, tested on small made-up matches with hand-computed answers.
3. The adapters: SkillCorner files and kloppy datasets, tested on tiny fake files written by the tests.

Every change is test-first: a failing test, then the smallest code that passes it.

## Checks

One command, `mise run check`, runs everything. CI runs the same command. It covers lint and format, types, tests, the no-comments rule, the core-imports-no-adapter rule, no data files in git, secrets, and a real-data run on one SkillCorner open-data match. A pre-commit hook runs the fast part.

## Workflow

One small PR per change, each in its own worktree. A separate read-only review agent checks every PR; confirmed findings are fixed in the same PR. PRs merge once findings are fixed and CI is green. Each phase in `docs/PLAN.md` ends with the author's approval.
