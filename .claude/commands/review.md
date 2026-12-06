---
description: Review the current branch with a reviewer that never saw the work
---

1. Find the plan: the file under `plans/` that this branch adds or changes
   (`git diff --name-only origin/main...HEAD -- plans/`). If there is none and the change is not trivial, stop
   and tell the owner that a plan is missing.
2. Start the `reviewer` agent with only three things: the plan's path, the range `origin/main...HEAD`, and the
   instruction to follow `.claude/agents/reviewer.md`. Tell it nothing about how the work was done, what was
   hard, or what you think is fine: its value is that it does not know.
3. Show the owner the verdict, every critical and high finding, and every CANNOT VERIFY line.
4. Fix the critical and high findings, then run `/review` again. Stop after two rounds of fixes and list what is
   left; medium and low findings go in the pull request description under "Left for later".
