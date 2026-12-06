#!/usr/bin/env python3
"""Turn the reviewer's result into one pull request comment, and count what blocks the merge.

The Review workflow passes the Claude action's structured output in the REVIEW environment variable. This writes
the comment to --out and writes blocking=<n> to GITHUB_OUTPUT: the number of critical and high findings, or 1
when the review returned nothing usable. The workflow posts the comment, then fails the check when blocking is
not 0. No network and no git here.

    review_comment.py --out comment.md [--round 2] [--head <sha>] [--plans "plans/x.md"]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

MARKER = "<!-- msp-review -->"  # the workflow counts earlier rounds by it
ORDER = ("critical", "high", "medium", "low")
MAX_FIX_ROUNDS = 2


def cell(value: object) -> str:
    """One line of text that is safe inside a Markdown table or list item."""
    return " ".join(str(value).split()).replace("|", "\\|")


def load(raw: str | None) -> dict | None:
    try:
        data = json.loads(raw or "")
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list) \
            or not isinstance(data.get("checks"), list):
        return None
    return data


def render(data: dict | None, round_no: int = 1, head: str = "", plans: str = "") -> tuple[str, int]:
    """The comment's Markdown, and how many findings block the merge."""
    lines = [MARKER]
    if data is None:
        lines += [f"### Review round {round_no}: no result", "",
                  "The reviewer returned no usable result, so this change has not been reviewed. Open the workflow "
                  "run's log to see why, then run the job again (Re-run jobs)."]
        return "\n".join(lines) + "\n", 1

    rank = {s: i for i, s in enumerate(ORDER)}
    findings = sorted((f for f in data["findings"] if isinstance(f, dict)),
                      key=lambda f: rank.get(f.get("severity"), len(ORDER)))
    counts = {s: sum(1 for f in findings if f.get("severity") == s) for s in ORDER}
    checks = [c for c in data["checks"] if isinstance(c, dict)]
    open_checks = [c for c in checks if c.get("result") == "CANNOT VERIFY"]
    blocking = counts["critical"] + counts["high"]

    if findings:
        status = ", ".join(f"{n} {s}" for s, n in counts.items() if n) or f"{len(findings)} findings"
    elif open_checks:
        status = f"no findings, {len(open_checks)} for you to check"
    else:
        status = "passed"
    reviewed = f"`{head[:7]}`" if head else "this pull request"
    against = " against " + ", ".join(f"`{p}`" for p in plans.split()) if plans.split() else ""
    lines += [f"### Review round {round_no}: {status}", "",
              f"Reviewed {reviewed}{against} by a reviewer that never saw the work.", ""]
    summary = str(data.get("summary", "")).strip()
    if summary:
        lines += [summary, ""]
    if findings:
        lines += ["**Findings**", ""]
        lines += [f"{i}. **{cell(f.get('severity', '?'))}** `{cell(f.get('where', '?'))}`: "
                  f"{cell(f.get('problem', ''))} Fix: {cell(f.get('fix', ''))}" for i, f in enumerate(findings, 1)]
        lines.append("")
    if open_checks:
        lines += ["**Needs you**: the reviewer could not check these.", ""]
        lines += [f"- {cell(c.get('id', ''))} {cell(c.get('criterion', ''))}: {cell(c.get('detail', ''))}"
                  for c in open_checks]
        lines.append("")
    if checks:
        lines += ["<details><summary>Every check</summary>", "", "| | Criterion | Result |", "|---|---|---|"]
        lines += [f"| {cell(c.get('id', ''))} | {cell(c.get('criterion', ''))} | "
                  f"{cell(c.get('result', ''))}: {cell(c.get('detail', ''))} |" for c in checks]
        lines += ["", "</details>", ""]
    if blocking:
        lines.append("This check fails until the critical and high findings are fixed.")
        if round_no > MAX_FIX_ROUNDS:
            lines.append(f"This is round {round_no}. The rule is at most {MAX_FIX_ROUNDS} rounds of fixes, so what "
                         "is left is the owner's call.")
    return "\n".join(lines).rstrip() + "\n", blocking


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="where to write the comment")
    parser.add_argument("--round", type=int, default=1, help="which review of this pull request this is")
    parser.add_argument("--head", default="", help="the reviewed commit")
    parser.add_argument("--plans", default="", help="the plan files, separated by spaces")
    args = parser.parse_args(argv)
    text, blocking = render(load(os.environ.get("REVIEW")), args.round, args.head, args.plans)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    for name, content in (("GITHUB_OUTPUT", f"blocking={blocking}\n"), ("GITHUB_STEP_SUMMARY", text)):
        if os.environ.get(name):
            with open(os.environ[name], "a", encoding="utf-8") as fh:
                fh.write(content)
    print(f"blocking={blocking}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
