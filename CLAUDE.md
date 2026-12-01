# recovery-clock

After a ball loss, a physics bound on when each defender could be goal-side, against when he was.

## Read first

- `docs/PLAN.md`: phases, the current phase and its check. Do not start work from a later phase.
- `docs/GLOSSARY.md`: use these words in code, tests and docs.
- `docs/adr/`: decisions. Do not reverse one without a new ADR.
- `PREREG.md`: never edit after it is merged; add a dated addendum instead.

## Checks

- `mise run setup` once after cloning: installs dependencies and the git hooks.
- `mise run check` runs every check. It must pass before a change is done; CI runs the same command.
- `mise run fix` applies safe autofixes. `mise run real-data` runs the tool on one public SkillCorner match. `mise run fetch-data <folder>` downloads all 20 matches into build and check folders.
- `uv.lock` is generated: change it only through `uv add` or `uv lock`.
- Type-check exceptions in `pyproject.toml` are a baseline from the prototype. Shrink it, never grow it.

## Rules

- Test-first at the three test points in ADR 0010 only. No tests of private functions.
- Code: full domain names, one job per line, small functions, no comments or docstrings. Update `RESPONSIBILITIES.md` (one line per function) in the same change.
- Core modules never import an adapter. Only adapters know a provider.
- Time in seconds, never frame counts.
- Never commit data or outputs. Never read SkillCorner data outside a path given on the command line.
- Never change a locked number (ADR 0005) after seeing a check-match result.
- Never disable a lint rule to pass. An exception names one path and one rule with a reason, and needs the author's decision.
