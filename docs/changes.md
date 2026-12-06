# How changes are made

Every change to the kit goes the same way, whoever makes it, a person or an agent:

1. **A plan** in `plans/`, approved by the owner before anything is built ([plans/README.md](../plans/README.md)).
2. **The build**, on a branch, with the checks the plan names.
3. **A review** by an agent that never saw the build: it gets the plan, the change and the test results, and
   nothing about how the work went.
4. **At most two rounds of fixes** for critical and high findings. What is left after that is the owner's call.
5. **The owner merges.**

The rules for agents are in [CLAUDE.md](../CLAUDE.md). This page is for people: what the checks do on GitHub, and
how to turn them on.

## The checks on every pull request

| Check | What it does | Needs |
|---|---|---|
| **Plan check / plan check** | Fails a pull request that changes the kit without its own approved plan. Runs from `main`, so a pull request cannot edit it to pass. | Nothing |
| **Review / unit tests** | The glue unit tests and the tests of the two check scripts. | Nothing |
| **Review / review by Claude** | Claude reviews the change against the plan with [.claude/agents/reviewer.md](../.claude/agents/reviewer.md). Nothing from the pull request runs in this job, and Claude can only read files. | A Claude secret |
| **Review / review result** | Posts the review as one comment per round, using `main`'s copy of `scripts/review_comment.py`, and fails on a critical or high finding. | A Claude secret |

No plan is needed for a pull request that only adds or edits plans (a plan up for review), or for one labelled
`trivial`: 30 changed lines or fewer, no binary files, and none of the checks. Plan-only pull requests are not
reviewed; trivial ones are, and the reviewer checks that they really are trivial. Draft pull requests and pull
requests from forks are not reviewed.

The review comment lists the findings by severity, a "Needs you" list of what the reviewer could not check itself
(a lab run, a real device, a sign-in as one role), and every criterion with its result.

## Turn on the review (once)

Add one secret: Settings > Secrets and variables > Actions > New repository secret.

| Secret | What it uses |
|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Your Claude subscription, so no separate bill. On a computer with Claude Code, run `claude setup-token` and paste what it prints. |
| `ANTHROPIC_API_KEY` | A key from the Claude Console, paid per review. |

Optional: a repository variable `REVIEW_MODEL` (Settings > Secrets and variables > Actions > Variables), for
example `claude-sonnet-5-5` to use less of the plan, or `claude-opus-5-5` for the most thorough review.

## Make the checks binding (optional)

Until you do this, a failing check is a red mark and the merge button still works.

Settings > Branches > Add branch protection rule, for `main`: tick "Require a pull request before merging" and
"Require status checks to pass before merging", then add **plan check**, **unit tests**, **review by Claude** and
**review result**. Before the secret is in place, the review jobs pass with a note that no review ran.

## Undoing a change

Revert it in a pull request with a short plan of its own: the request ("undo the change from plan X"), what the
revert touches, and how you will know the kit works again. In an emergency, merge the revert yourself past the
checks: GitHub lets a repository admin do that unless the rule's "Do not allow bypassing the above settings" is
ticked.

## What the checks cannot do

- **They cannot prove that you approved.** The plan file says who approved it, and whoever writes the file writes
  that line. The checks confirm that the pull request brings its own plan marked approved. Your merge is the real
  approval, so read the plan's summary before you merge.
- **The Review workflow file comes from the pull request.** A pull request could change the workflow itself. The
  plan check, which runs from `main`, makes the plan name that file under "What will change", and the reviewer
  treats such changes as high risk, so you see it in the plan before you merge.
- **The tests run the pull request's own code**, so a pull request could fake its test output. The reviewer reads
  the code as well, and nothing from the pull request runs in the jobs that decide and post the review.
- **A review finds problems; it does not prove there are none.** Changes to playbooks, device handling or customer
  set-up still need a lab run: `./lab/run-lab.sh`.
