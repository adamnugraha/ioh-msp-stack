---
description: Write a plan for a change and stop for the owner's approval
argument-hint: <what you want changed>
---

Write a plan for this request, then stop: $ARGUMENTS

1. Read CLAUDE.md, then enough of the code the request touches to name the files that will change.
2. Copy `plans/TEMPLATE.md` to `plans/<today, yyyy-mm-dd>-<short-topic>.md` and fill in every section. Put the
   request in the owner's own words. Under "What would make this wrong", name the failure that would hurt a
   customer most. Under "How we will check it", name each check and what passing looks like.
3. Leave `status: draft`. Show the owner at most eight lines: what changes, what could go wrong, how it will be
   checked, how to undo it.
4. Stop and wait. Build nothing yet.

When the owner approves in words, set `status: approved`, `approved_by` and `approved_on`, create a branch,
commit the plan as its first commit and start the build. When they ask for changes, edit the plan and show it
again.
