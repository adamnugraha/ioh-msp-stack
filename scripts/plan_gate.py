#!/usr/bin/env python3
"""Plan check for pull requests (see plans/README.md).

A pull request that changes the kit needs its own plan in plans/, approved by the owner, unless it only adds or
edits plans, or it is labelled "trivial" and stays small. A plan that main already holds as approved or done
approves nothing new. The check reads git objects only and never runs anything from the pull request, so the Plan
check workflow can run it from main with pull_request_target, and a pull request cannot edit the check to pass.

    plan_gate.py --base <sha> --head <sha> [--labels '["trivial"]'] [--repo <path>] [--classify]

Exit code 0 when the pull request may go on, 1 when it may not, 2 when git fails. With --classify it only reports
the kind of change (for the Review workflow) and exits 0 unless git fails.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import uuid
from dataclasses import dataclass, field

PLAN_DIR = "plans/"
NOT_PLANS = {"plans/README.md", "plans/TEMPLATE.md"}
PLAN_NAME = re.compile(r"^plans/[A-Za-z0-9][A-Za-z0-9._-]*\.md$")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
TRIVIAL_LABEL = "trivial"
TRIVIAL_MAX_LINES = 30
# The checks themselves. Never trivial, and a plan that changes them has to name them by path.
PROTECTED = (".github/", ".claude/", "CLAUDE.md", "AGENTS.md", "scripts/plan_gate.py", "scripts/review_comment.py")
# Agents read these in any folder, so a pull request could leave instructions for its own reviewer in one
AGENT_FILES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"}
REQUIRED_SECTIONS = ("Request", "What will change", "What would make this wrong", "How we will check it",
                     "How to undo it")
APPROVED = {"approved", "done"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HOW_TO_FIX = ("Add a plan: copy plans/TEMPLATE.md to plans/<yyyy-mm-dd>-<topic>.md, fill it in and get the "
              f"owner's approval. A change of {TRIVIAL_MAX_LINES} lines or fewer that leaves the checks alone "
              f"can take the label \"{TRIVIAL_LABEL}\" instead.")


@dataclass
class Change:
    path: str
    deleted: bool = False
    lines: int = 0  # lines added plus lines removed
    binary: bool = False


@dataclass
class Result:
    kind: str  # none, plan-only, trivial, planned or invalid
    ok: bool
    plans: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def is_plan(path: str) -> bool:
    return path.startswith(PLAN_DIR) and path.endswith(".md") and path not in NOT_PLANS


def is_protected(path: str) -> bool:
    if path.rsplit("/", 1)[-1] in AGENT_FILES or "/.claude/" in f"/{path}":
        return True
    return any(path == p or (p.endswith("/") and path.startswith(p)) for p in PROTECTED)


def names(text: str, path: str) -> bool:
    """Whether text names this path as a whole, so CLAUDE.md is not named by glue/CLAUDE.md."""
    return re.search(rf"(?<![\w./-]){re.escape(path)}(?![\w/-])", text) is not None


def parse_plan(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """The front matter as a dict, and each '## ' section's text (HTML comments removed) by lower-case title."""
    meta: dict[str, str] = {}
    lines = text.splitlines()
    body = lines
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                for line in lines[1:i]:
                    if ":" in line and not line.lstrip().startswith("#"):
                        key, value = line.split(":", 1)
                        value = re.split(r"\s+#", value, maxsplit=1)[0]
                        meta[key.strip().lower()] = value.strip().strip("\"'")
                body = lines[i + 1:]
                break
    text_body = re.sub(r"<!--.*?-->", "", "\n".join(body), flags=re.S)
    sections: dict[str, list[str]] = {}
    current = None
    for line in text_body.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            current = heading.group(1).lower()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return meta, {title: "\n".join(content).strip() for title, content in sections.items()}


def plan_problems(path: str, text: str, protected_changed: list[str], status_on_main: str = "") -> list[str]:
    """Why this plan cannot approve the pull request; empty when it can."""
    problems = []
    if not PLAN_NAME.match(path):
        problems.append(f"{path}: name the plan plans/<yyyy-mm-dd>-<topic>.md, using letters, digits, dots, "
                        "dashes and underscores only.")
    if status_on_main in APPROVED:
        return problems + [f"{path} was already {status_on_main} on main before this pull request, so it approves "
                           "nothing new. Add a plan for this change."]
    meta, sections = parse_plan(text)
    status = meta.get("status", "").lower()
    if status not in APPROVED:
        problems.append(f"{path}: status is \"{status or 'missing'}\"; the owner has to approve the plan "
                        "before the build (status: approved).")
    approver = meta.get("approved_by", "")
    if not approver or approver.startswith("<"):
        problems.append(f"{path}: approved_by is empty; fill in who approved the plan.")
    if not DATE.match(meta.get("approved_on", "")):
        problems.append(f"{path}: approved_on needs the approval date as yyyy-mm-dd.")
    for title in REQUIRED_SECTIONS:
        if not sections.get(title.lower()):
            problems.append(f"{path}: the section \"## {title}\" is missing or empty.")
    will_change = sections.get("what will change", "")
    for changed in protected_changed:
        if not names(will_change, changed):
            problems.append(f"{path}: this pull request changes {changed}, one of the checks; name it by its full "
                            "path under \"What will change\".")
    return problems


def decide(changes: list[Change], labels: list[str], plan_texts: dict[str, str],
           status_on_main: dict[str, str] | None = None) -> Result:
    """Judge a pull request. plan_texts holds the pull request's version of every plan it adds or changes, and
    status_on_main the status those plans have on main ("" where main does not have the file)."""
    status_on_main = status_on_main or {}
    if not changes:
        return Result("none", True, notes=["The pull request changes no files."])
    odd = [c.path for c in changes if CONTROL.search(c.path)]
    if odd:
        return Result("invalid", False, problems=["These changed paths contain a control character, such as a new "
                                                  "line, which the checks refuse: " + ", ".join(map(repr, odd))])
    paths = [c.path for c in changes]
    if all(p.startswith(PLAN_DIR) for p in paths):
        return Result("plan-only", True, sorted(plan_texts),
                      notes=["Only plans change: a plan up for review, so a draft is fine."])
    protected = [c.path for c in changes if is_protected(c.path)]

    if TRIVIAL_LABEL in labels:
        lines = sum(c.lines for c in changes)
        binary = [c.path for c in changes if c.binary]
        problems = []
        if lines > TRIVIAL_MAX_LINES:
            problems.append(f"Labelled {TRIVIAL_LABEL}, but it changes {lines} lines (at most "
                            f"{TRIVIAL_MAX_LINES}). Remove the label and add a plan.")
        if binary:
            problems.append(f"Labelled {TRIVIAL_LABEL}, but it changes binary files ({', '.join(binary)}), whose "
                            "size in lines means nothing. Remove the label and add a plan.")
        if protected:
            problems.append(f"Labelled {TRIVIAL_LABEL}, but it changes the checks ({', '.join(protected)}), "
                            "which is never trivial. Remove the label and add a plan.")
        return Result("trivial", not problems, problems=problems,
                      notes=[] if problems else [f"Trivial change: {lines} changed lines, no plan needed."])

    plans = sorted(p for p in plan_texts if p in paths)
    if not plans:
        return Result("planned", False, problems=["This pull request changes the kit but adds or edits no plan "
                                                  "in plans/. " + HOW_TO_FIX])
    problems_by_plan = {p: plan_problems(p, plan_texts[p], protected, status_on_main.get(p, "")) for p in plans}
    good = [p for p, problems in problems_by_plan.items() if not problems]
    if good:
        notes = [f"Approved plan: {p}" for p in good]
        if protected:
            notes.append("It changes the checks themselves (" + ", ".join(protected) + "); the plan names them.")
        return Result("planned", True, good, notes=notes)
    return Result("planned", False, plans, problems=[x for p in plans for x in problems_by_plan[p]])


# git, reading objects only ------------------------------------------------------------------------------

def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout


def read_changes(repo: str, base: str, head: str) -> list[Change]:
    span = f"{base}...{head}"
    flags = ("--no-ext-diff", "--no-textconv", "--no-renames", "-z")
    changes: dict[str, Change] = {}
    fields = git(repo, "diff", *flags, "--name-status", span).split("\0")
    for status, path in zip(fields[0::2], fields[1::2]):
        if path:
            changes[path] = Change(path, deleted=status.startswith("D"))
    for entry in git(repo, "diff", *flags, "--numstat", span).split("\0"):
        parts = entry.split("\t")
        if len(parts) == 3 and parts[2] in changes:
            change = changes[parts[2]]
            change.binary = parts[0] == "-"
            change.lines = sum(int(n) for n in parts[:2] if n.isdigit())
    return list(changes.values())


def read_plans(repo: str, head: str, changes: list[Change]) -> dict[str, str]:
    return {c.path: git(repo, "cat-file", "blob", f"{head}:{c.path}")
            for c in changes if is_plan(c.path) and not c.deleted and not CONTROL.search(c.path)}


def read_status_on_main(repo: str, base: str, plan_paths: list[str]) -> dict[str, str]:
    statuses = {}
    for path in plan_paths:
        found = subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{base}:{path}"], capture_output=True)
        text = git(repo, "cat-file", "blob", f"{base}:{path}") if found.returncode == 0 else ""
        statuses[path] = parse_plan(text)[0].get("status", "").lower() if text else ""
    return statuses


def report(result: Result, classify: bool) -> None:
    title = f"Plan check: {'passed' if result.ok else 'failed'} ({result.kind})"
    lines = [f"### {title}", ""] + [f"- {n}" for n in result.notes] + [f"- {p}" for p in result.problems]
    print("\n".join(lines))
    if not classify:
        for problem in result.problems:
            print(f"::error title=Plan check::{problem}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and not classify:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        values = {"kind": result.kind, "ok": "true" if result.ok else "false", "plans": " ".join(result.plans)}
        with open(output, "a", encoding="utf-8") as fh:
            for name, value in values.items():
                end = f"END_{uuid.uuid4().hex}"  # a value can never end the block early
                fh.write(f"{name}<<{end}\n{value}\n{end}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="the pull request's base commit")
    parser.add_argument("--head", required=True, help="the pull request's head commit")
    parser.add_argument("--labels", default="[]", help="the pull request's labels as a JSON list")
    parser.add_argument("--repo", default=".", help="the git repository to read")
    parser.add_argument("--classify", action="store_true", help="report the kind of change, never fail")
    args = parser.parse_args(argv)
    try:
        labels = json.loads(args.labels or "[]")
    except json.JSONDecodeError:
        labels = [x.strip() for x in args.labels.split(",") if x.strip()]
    try:
        changes = read_changes(args.repo, args.base, args.head)
        plans = read_plans(args.repo, args.head, changes)
        result = decide(changes, labels, plans, read_status_on_main(args.repo, args.base, sorted(plans)))
    except subprocess.CalledProcessError as error:
        print(f"::error title=Plan check::git failed: {' '.join(error.cmd)}: {error.stderr.strip()}")
        return 2
    report(result, args.classify)
    return 0 if result.ok or args.classify else 1


if __name__ == "__main__":
    sys.exit(main())
