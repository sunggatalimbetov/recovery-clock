# recovery-clock

After a ball loss, a physics bound on when each defender could be goal-side, against when he was.

## Read first

- `docs/PLAN.md`: phases, the current phase and its check. Do not start work from a later phase.
- `docs/GLOSSARY.md`: use these words in code, tests and docs.
- `docs/adr/`: decisions. Do not reverse one without a new ADR.
- `PREREG.md`: never edit after it is merged; add a dated addendum instead.
- `docs/REVIEW.md`: what a review checks and how many review agents a diff gets. Read it before reviewing or briefing a reviewer.

## Checks

- `mise run setup` once after cloning: installs dependencies and the git hooks.
- `mise run check` runs every check. It must pass before a change is done; CI runs the same command.
- `mise run fix` applies safe autofixes. `mise run real-data` runs the tool on one public SkillCorner match. `mise run fetch-data <folder>` downloads all 20 matches into build and check folders.
- `mise run compare-outputs <build folder>` proves a refactor changed no output. `mise run land <pr>` merges a reviewed PR once CI is green and cleans up its worktree.
- `uv.lock` is generated: change it only through `uv add` or `uv lock`.
- `pyproject.toml` has no type-check exceptions. Adding one follows the exception rule under Rules.

## Rules

- Test-first at the test points in ADR 0010 only. No tests of private functions.
- Code: full domain names, one job per line, small functions, no comments or docstrings. Update `RESPONSIBILITIES.md` (one line per function) in the same change.
- Core modules never import an adapter. Only adapters know a provider.
- Durations are in seconds in every setting, argument and output. A frame number only names a moment (a loss's frame, a row of the tracking arrays), never a duration.
- Functions stay small: ruff caps them at 15 statements and 6 arguments.
- Never commit data or outputs. Never read SkillCorner data outside a path given on the command line.
- Never change a locked number (ADR 0005) after seeing a check-match result.
- Never disable a lint rule to pass. An exception names one path and one rule with a reason, and needs the author's decision.
