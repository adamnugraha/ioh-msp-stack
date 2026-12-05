# Plans

Every change bigger than a typo starts here, as one file: `plans/<yyyy-mm-dd>-<topic>.md`, copied from
[TEMPLATE.md](TEMPLATE.md), using letters, digits, dots, dashes and underscores in the name. The plan says what was
asked, what will change, what would make the change wrong, how it will be checked and how to undo it. Nothing is
built until the owner approves it.

| `status` | Means |
|---|---|
| `draft` | Written and waiting for the owner. Nothing is built yet. |
| `approved` | The owner said yes; `approved_by` and `approved_on` say who and when. The build may start. |
| `done` | Merged. The file stays as the record of what was asked, approved and checked. |

Each pull request brings its own plan. A plan that is already approved or done on `main` approves nothing new, so a
later change cannot ride on an old approval. A plan merged as a draft (a plan up for review) can be approved in the
pull request that builds it.

## What checks it

- **Plan check** ([plan-check.yml](../.github/workflows/plan-check.yml)) runs on every pull request. It fails a
  pull request that changes the kit without its own approved plan. It runs from `main`, so a pull request cannot
  edit it to pass.
- **Review** ([review.yml](../.github/workflows/review.yml)) runs the unit tests, then hands the plan, the change
  and the test output to a reviewer that never saw the work. It reads "What would make this wrong" first, so
  write that section as the failure you fear most.

Two kinds of pull request need no approved plan:

- one that only adds or edits plans: a plan up for review, which may be a draft. It gets no review.
- one labelled `trivial`: 30 changed lines or fewer, no binary files, and none of the checks (`.github/`,
  `.claude/`, `CLAUDE.md`, `AGENTS.md`, `scripts/plan_gate.py`, `scripts/review_comment.py`, and agent instruction
  files such as a `CLAUDE.md` in any folder). It is still reviewed, and the reviewer checks that it really is
  trivial.

A plan that changes one of the checks names it by its full path under "What will change".

Undoing a change: revert it in a pull request with a short plan of its own. The whole way of working, including
what to do in an emergency, is in [docs/changes.md](../docs/changes.md).
