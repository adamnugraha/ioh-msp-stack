# Plans

Every change bigger than a typo starts here, as one file: `plans/<yyyy-mm-dd>-<topic>.md`, copied from
[TEMPLATE.md](TEMPLATE.md). The plan says what was asked, what will change, what would make the change wrong,
how it will be checked and how to undo it. Nothing is built until the owner approves it.

| `status` | Means |
|---|---|
| `draft` | Written and waiting for the owner. Nothing is built yet. |
| `approved` | The owner said yes; `approved_by` and `approved_on` say who and when. The build may start. |
| `done` | Merged. The file stays as the record of what was asked, approved and checked. |

The files stay in the repository after the merge, so the folder is the history of every change: who asked, who
approved, what was checked.

## What checks it

- **Plan check** ([plan-check.yml](../.github/workflows/plan-check.yml)) runs on every pull request. It fails a
  pull request that changes the kit without an approved plan. It runs from `main`, so a pull request cannot
  edit it to pass.
- **Review** ([review.yml](../.github/workflows/review.yml)) runs the unit tests, then hands the plan, the change
  and the test results to a reviewer that never saw the work. It reads "What would make this wrong" first, so
  write that section as the failure you fear most.

Two kinds of pull request need no approved plan:

- one that only adds or edits plans: a plan up for review, which may be a draft;
- one labelled `trivial`: 30 changed lines or fewer, and nothing under `.github/` or `.claude/`, nor
  `CLAUDE.md`, `AGENTS.md`, `scripts/plan_gate.py` or `scripts/review_comment.py`. These get no review either.

The whole way of working is in [docs/changes.md](../docs/changes.md).
