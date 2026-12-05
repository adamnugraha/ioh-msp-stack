---
title: A plan the owner approves before each build, and a separate review on every pull request
status: approved
approved_by: Adam Nugraha (in chat, "yes sure" to the two-part proposal)
approved_on: 2026-12-05
---

## Request

Adam, after comparing this repository's history with the kaizen project (hfadhlullah/kaizen): "yes sure", to the
offer "add the two parts that matter most to ioh-msp-stack: a plan you approve before each build, and a separate
reviewer check on every pull request."

## What will change

- `CLAUDE.md` (new): the house rules for any agent: plan first, wait for approval, build on a branch, cold review,
  at most two fix rounds, the owner merges. Also the repository's main risks and the traps found in the November
  audit.
- `AGENTS.md` (new): points Codex, Gemini and other agents to the same rules.
- `plans/` (new): `README.md`, `TEMPLATE.md` and this plan.
- `.claude/agents/reviewer.md` (new): the reviewer's instructions, written for this repository's risks (customer
  fences, device targeting, secrets, steps that run again, roles, webhook signatures).
- `.claude/commands/plan.md` and `.claude/commands/review.md` (new): `/plan` and `/review` in Claude Code.
- `scripts/plan_gate.py` (new) and its tests in `scripts/tests/`: decides whether a pull request has an approved
  plan, reading git objects only.
- `scripts/review_comment.py` (new) and its tests: turns the reviewer's result into one comment per round and
  counts the findings that block.
- `.github/workflows/plan-check.yml` (new): runs `plan_gate.py` from `main` with `pull_request_target`.
- `.github/workflows/review.yml` (new): three jobs. Unit tests on every pull request; a review by Claude through
  `anthropics/claude-code-action` (pinned to v1.0.295 by commit), when a Claude secret is present, in a job where
  nothing from the pull request runs and Claude may only read; and a job that posts the result with main's
  `scripts/review_comment.py`.
- `.github/pull_request_template.md` (new).
- `docs/changes.md` (new), and a few lines in `README.md` pointing to it.
- `.gitattributes`: keep `plans/`, `.claude/`, `CLAUDE.md` and `AGENTS.md` out of the kit's release zips.

## What would make this wrong

- A pull request could pass the plan check, or soften its own review, by editing the checks in the same pull
  request.
- The review workflow could expose the Claude secret to code from someone else's fork, or let the reviewer
  change files, push or comment freely.
- The checks could block normal work: failing on pull requests that should pass (plan-only, trivial), or on a
  repository with no Claude secret.
- Something in the kit itself changes: the release zip, the images, the installer.

## How we will check it

- `python -m pytest -q scripts/tests`: every rule of the plan check (the ways round it found in review included,
  several against real git repositories), and the comment rendering, including a missing or broken review result.
- `cd glue && python -m pytest -q`: still 148 passed.
- `actionlint` on both new workflows.
- `plan_gate.py` run on this branch: passes with this plan; fails on a copy of the branch without it.
- `git archive` of the branch: the new folders are not in the zip.
- A fresh reviewer that never saw the build reviews the branch with `.claude/agents/reviewer.md`.
- After the merge, on GitHub: a pull request without a plan fails Plan check; with a Claude secret added, the
  Review workflow comments on the next pull request.

## How to undo it

Revert the merge, in a pull request with a short plan of its own (docs/changes.md, "Undoing a change"). Nothing
else changes: no setting, image or data. If branch protection was turned on for the new checks, turn it off first.

## Changes after approval

The scope is what Adam approved. Two rounds of review by a fresh reviewer changed how it is built:

- Round 1 (4 high, 4 medium, 1 low, all fixed): a plan counts only for the pull request that adds or approves
  it; checks are named by path in "What will change", outside comments; binary files are never trivial; odd file
  names are refused; the review no longer depends on the trivial label; nothing from the pull request runs in the
  jobs that decide and post the review; how to undo a change is written down.
- Round 2 (2 high, 1 medium): the test steps use pipefail, so a failing test fails the check; the reviewer's
  inputs sit outside the checkout, links are removed, and Claude can only read files there, with the other tools
  removed and a guard that never posts a review containing a secret; agent instruction files in any folder count
  as checks.

## Out of scope

- Making the checks binding (branch protection on `main`) and adding the Claude secret: the owner's settings.
- A kaizen-like board or app.
