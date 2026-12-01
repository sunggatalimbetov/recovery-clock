# Review

What a read-only review checks, beyond what `mise run check` already enforces. The hard rules are in `CLAUDE.md`; this file holds the judgement calls.

## Reviewers per diff

- Docs-only diff of about 20 changed lines or fewer: one agent covers both standards and spec.
- Any other diff: two agents in parallel, one for standards (`CLAUDE.md`, this file, `docs/GLOSSARY.md`) and one for spec (the `docs/PLAN.md` item or the author's decision, quoted in the brief).
- Each brief gives the worktree, `git diff origin/main...HEAD`, and asks for confirmed problems only, each with a quoted line and its source.

## Claims (docs, README, PR bodies, figure text)

- Every number and factual claim traces to a test, a property check, a pre-registered result or the code. The reviewer finds the source line, not just a plausible one.
- Only `a` (5.0 m/s^2), the rival speed (5.5 m/s) and the rival reaction time (0 s, failing the 1% rule) are calibrated (PROOF section 3, [ADR 0013](adr/0013-time-to-intercept-rival-lock.md)). Top speed (7.9 m/s) is a documented default ([ADR 0004](adr/0004-shared-top-speed.md)). Calling any other number "calibrated" or "tuned" is wrong.
- The bound "holds on about 99%" of recoveries. Never "99%-valid" or "always".
- Team clock counts say "of the defenders caught upfield" (PLAN known problem 8).
- Recovery debt never "causes" or "predicts" chances ([ADR 0006](adr/0006-preregistered-questions.md), `PREREG.md`).
- No player rating or ranking across moments. One moment may show what each seen player did, and the text says how the moment was picked ([ADR 0014](adr/0014-players-in-one-moment.md)).
- A reading that was not tested is labelled "not part of the test" and hedged ("may"), never stated as a finding.
- `PREREG.md` changes only by lines appended after the last addendum. Check `git diff origin/main...HEAD -- PREREG.md`.
- Words match `docs/GLOSSARY.md` (seen, guessed, possible time, could be back). Links resolve.

## Code

- A refactor keeps every line doing at most one job. Flag calls inlined into constructor or function arguments, and one-line helpers that only rename an expression.
- A change meant to keep behaviour shows `mise run compare-outputs` with every file `same` in the PR body.
- `RESPONSIBILITIES.md` lines match the new or renamed functions.

## README

- At most 1,000 words, at most two figures, and clean-environment steps that were run ([ADR 0001](adr/0001-scope-and-done.md)).
- A coach can follow it: each term is defined before its first use, and the plain idea comes before the formula.
