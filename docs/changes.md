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
| **Plan check / plan check** | Fails a pull request that changes the kit without an approved plan. Runs from `main`, so a pull request cannot edit it to pass. | Nothing |
| **Review / unit tests** | The glue unit tests and the tests of the two check scripts. | Nothing |
| **Review / review by Claude** | Claude reviews the change against the plan with [.claude/agents/reviewer.md](../.claude/agents/reviewer.md), posts one comment per round, and fails on a critical or high finding. It can only read. | A Claude secret |

No plan is needed for a pull request that only adds or edits plans (a plan up for review), or for one labelled
`trivial`: 30 changed lines or fewer that leave the checks alone. Neither gets a review. Draft pull requests
and pull requests from forks get no review either.

The review comment lists the findings by severity, a "Needs you" list of what the reviewer could not check
itself (a lab run, a real device, a sign-in as one role), and every criterion with its result.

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
"Require status checks to pass before merging", then add **plan check**, **unit tests** and **review by
Claude**. Until the secret is in place, review by Claude passes with a note that no review ran; it passes the
same way for trivial, plan-only and draft pull requests.

## What the checks cannot do

- **They cannot prove that you approved.** The plan file says who approved it, and whoever writes the file
  writes that line. The checks confirm that a plan exists and says it is approved. Your merge is the real
  approval, so read the plan's summary before you merge.
- **The Review workflow runs from the pull request.** A pull request could change it. The plan check, which runs
  from `main`, makes any change to the checks appear in the plan by name, and the reviewer treats such changes
  as high risk.
- **A review finds problems; it does not prove there are none.** Changes to playbooks, device handling or
  customer set-up still need a lab run: `./lab/run-lab.sh`.
