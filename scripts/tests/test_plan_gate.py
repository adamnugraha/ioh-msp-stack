"""Tests of scripts/plan_gate.py. Run from the repository root: python -m pytest -q scripts/tests"""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "plan_gate.py"
spec = importlib.util.spec_from_file_location("plan_gate", SCRIPT)
gate = importlib.util.module_from_spec(spec)
sys.modules["plan_gate"] = gate  # dataclasses look their module up here
spec.loader.exec_module(gate)
Change = gate.Change

PLAN = """---
title: Send the chosen devices to playbooks
status: approved            # draft, approved or done
approved_by: Adam Nugraha
approved_on: 2026-12-05
---

## Request
Bounce interface fails from the console.

## What will change
- glue/msp_glue/console/actions.py sends the device list.

## What would make this wrong
A playbook runs on every device of the customer.

## How we will check it
Unit tests, then Bounce interface in the lab.

## How to undo it
Revert the merge.
"""
PLAN_PATH = "plans/2026-12-05-bounce-devices.md"
CODE = Change("glue/msp_glue/console/actions.py", lines=12)
TEMPLATE = (Path(__file__).resolve().parents[2] / "plans" / "TEMPLATE.md").read_text()


def plan_change(lines=20):
    return Change(PLAN_PATH, lines=lines)


def with_change_line(text, line):
    return text.replace("sends the device list.", f"sends the device list.\n- {line}")


def test_no_changes_pass():
    result = gate.decide([], [], {})
    assert (result.kind, result.ok) == ("none", True)


def test_code_without_a_plan_fails_and_says_how_to_fix():
    result = gate.decide([CODE], [], {})
    assert (result.kind, result.ok) == ("planned", False)
    assert "plans/TEMPLATE.md" in result.problems[0]


def test_code_with_an_approved_plan_passes():
    result = gate.decide([CODE, plan_change()], [], {PLAN_PATH: PLAN})
    assert (result.kind, result.ok, result.plans) == ("planned", True, [PLAN_PATH])


def test_done_counts_as_approved():
    result = gate.decide([CODE, plan_change()], [], {PLAN_PATH: PLAN.replace("status: approved", "status: done")})
    assert result.ok


def test_a_draft_plan_does_not_allow_a_build():
    result = gate.decide([CODE, plan_change()], [], {PLAN_PATH: PLAN.replace("status: approved", "status: draft")})
    assert not result.ok
    assert any('status is "draft"' in p for p in result.problems)


def test_a_plan_up_for_review_may_be_a_draft():
    draft = PLAN.replace("status: approved", "status: draft")
    result = gate.decide([plan_change()], [], {PLAN_PATH: draft})
    assert (result.kind, result.ok) == ("plan-only", True)


def test_approver_and_date_are_required():
    text = PLAN.replace("approved_by: Adam Nugraha", "approved_by: <name>").replace("2026-12-05", "today")
    problems = gate.decide([CODE, plan_change()], [], {PLAN_PATH: text}).problems
    assert any("approved_by" in p for p in problems)
    assert any("approved_on" in p for p in problems)


def test_every_section_is_required():
    text = PLAN.split("## How to undo it")[0]
    result = gate.decide([CODE, plan_change()], [], {PLAN_PATH: text})
    assert not result.ok
    assert any("How to undo it" in p for p in result.problems)


def test_a_section_with_only_the_template_hint_is_empty():
    text = PLAN.replace("A playbook runs on every device of the customer.", "<!-- The failure that matters most -->")
    result = gate.decide([CODE, plan_change()], [], {PLAN_PATH: text})
    assert any("What would make this wrong" in p for p in result.problems)


def test_template_and_readme_are_not_plans():
    changes = [CODE, Change("plans/TEMPLATE.md", lines=3), Change("plans/README.md", lines=2)]
    assert gate.is_plan(PLAN_PATH)
    assert not gate.is_plan("plans/TEMPLATE.md") and not gate.is_plan("plans/README.md")
    result = gate.decide(changes, [], {})
    assert not result.ok


def test_one_good_plan_is_enough():
    other = "plans/2026-12-01-old.md"
    texts = {PLAN_PATH: PLAN, other: PLAN.replace("status: approved", "status: draft")}
    result = gate.decide([CODE, plan_change(), Change(other)], [], texts)
    assert result.ok and result.plans == [PLAN_PATH]


@pytest.mark.parametrize("status", ["approved", "done"])
def test_a_plan_approved_on_main_approves_nothing_new(status):
    as_done = PLAN.replace("status: approved", "status: done")
    result = gate.decide([CODE, plan_change(lines=1)], [], {PLAN_PATH: as_done}, {PLAN_PATH: status})
    assert not result.ok
    assert "approves nothing new" in result.problems[0]


def test_an_old_plan_does_not_cover_a_new_draft():
    old, new = "plans/2026-12-01-old.md", PLAN_PATH
    texts = {old: PLAN.replace("status: approved", "status: done"), new: PLAN.replace("status: approved", "status: draft")}
    result = gate.decide([CODE, Change(old, lines=1), plan_change()], [], texts, {old: "approved"})
    assert not result.ok


@pytest.mark.parametrize("on_main", ["", "draft"])
def test_a_plan_that_is_new_or_was_a_draft_on_main_counts(on_main):
    assert gate.decide([CODE, plan_change()], [], {PLAN_PATH: PLAN}, {PLAN_PATH: on_main}).ok


@pytest.mark.parametrize("name", ["plans/my plan.md", "plans/-x.md", "plans/sub/x.md", "plans/x;rm.md"])
def test_a_plan_needs_a_plain_file_name(name):
    result = gate.decide([CODE, Change(name, lines=20)], [], {name: PLAN})
    assert not result.ok
    assert "name the plan" in result.problems[0]


def test_a_small_trivial_change_needs_no_plan():
    result = gate.decide([Change("README.md", lines=4)], ["trivial"], {})
    assert (result.kind, result.ok) == ("trivial", True)


def test_trivial_has_a_size_limit():
    result = gate.decide([Change("README.md", lines=20), Change("docs/install.md", lines=11)], ["trivial"], {})
    assert not result.ok
    assert "31 lines" in result.problems[0]


def test_a_binary_change_is_never_trivial():
    result = gate.decide([Change("dist/ioh-msp-stack-v1.6.0.zip", binary=True), Change("dist/SHA256SUMS", lines=2)],
                         ["trivial"], {})
    assert not result.ok
    assert "binary" in result.problems[0]


@pytest.mark.parametrize("path", [".github/workflows/review.yml", ".claude/agents/reviewer.md", "CLAUDE.md",
                                  "AGENTS.md", "scripts/plan_gate.py", "scripts/review_comment.py"])
def test_changing_the_checks_is_never_trivial(path):
    result = gate.decide([Change(path, lines=1)], ["trivial"], {})
    assert not result.ok
    assert path in result.problems[0]


def test_other_scripts_may_be_trivial():
    assert gate.decide([Change("scripts/backup.sh", lines=2)], ["trivial"], {}).ok


def test_a_plan_that_changes_the_checks_has_to_name_them():
    workflow = Change(".github/workflows/review.yml", lines=5)
    silent = gate.decide([workflow, plan_change()], [], {PLAN_PATH: PLAN})
    assert not silent.ok
    assert ".github/workflows/review.yml" in silent.problems[0]
    for mention in (".github/workflows/review.yml gets a step", "`.github/workflows/review.yml` (changed)"):
        assert gate.decide([workflow, plan_change()], [], {PLAN_PATH: with_change_line(PLAN, mention)}).ok
    for vague in ("the .github folder", "review.yml gets a step"):
        assert not gate.decide([workflow, plan_change()], [], {PLAN_PATH: with_change_line(PLAN, vague)}).ok


def test_a_checked_script_is_named_by_its_full_path():
    script = Change("scripts/plan_gate.py", lines=5)
    for vague in ("a fix in scripts/", "plan_gate.py reads labels"):
        assert not gate.decide([script, plan_change()], [], {PLAN_PATH: with_change_line(PLAN, vague)}).ok
    named = with_change_line(PLAN, "scripts/plan_gate.py reads labels")
    assert gate.decide([script, plan_change()], [], {PLAN_PATH: named}).ok


@pytest.mark.parametrize("path", ["ansible/CLAUDE.md", "glue/CLAUDE.local.md", "lab/AGENTS.md",
                                  "glue/.claude/skills/x/SKILL.md"])
def test_agent_instructions_in_any_folder_are_checks(path):
    assert gate.is_protected(path)
    assert not gate.decide([Change(path, lines=2)], ["trivial"], {}).ok
    top_level_only = with_change_line(PLAN, "CLAUDE.md and AGENTS.md get a line")
    assert not gate.decide([Change(path, lines=2), plan_change()], [], {PLAN_PATH: top_level_only}).ok
    assert gate.decide([Change(path, lines=2), plan_change()], [], {PLAN_PATH: with_change_line(PLAN, path)}).ok


def test_a_nested_name_does_not_name_the_top_level_file():
    assert gate.names("- ansible/CLAUDE.md, new", "ansible/CLAUDE.md")
    assert not gate.names("- ansible/CLAUDE.md, new", "CLAUDE.md")
    assert gate.names("- `CLAUDE.md` gets a rule.", "CLAUDE.md")


def test_the_template_hint_names_no_check():
    """A plan copied from the template keeps its HTML hints; they must not count as naming anything."""
    text = TEMPLATE.replace("status: draft ", "status: approved ").replace("approved_by:  ", "approved_by: Adam ")
    text = text.replace("approved_on:  ", "approved_on: 2026-12-05 ")
    for title in gate.REQUIRED_SECTIONS:
        text = text.replace(f"## {title}\n", f"## {title}\n\nFilled in.\n")
    changed = [Change(".claude/agents/reviewer.md", lines=3), Change(".github/workflows/review.yml", lines=40),
               plan_change()]
    assert gate.parse_plan(text)[0]["status"] == "approved"
    result = gate.decide(changed, [], {PLAN_PATH: text})
    assert not result.ok
    assert sum("one of the checks" in p for p in result.problems) == 2


def test_a_check_named_outside_what_will_change_does_not_count():
    text = PLAN.replace("Revert the merge.", "Revert the merge, including .claude/agents/reviewer.md.")
    result = gate.decide([Change(".claude/agents/reviewer.md", lines=3), plan_change()], [], {PLAN_PATH: text})
    assert not result.ok


def test_a_path_with_a_control_character_is_refused():
    result = gate.decide([CODE, Change("plans/x\nkind=trivial\nz=y.md", lines=3)], [], {})
    assert (result.kind, result.ok) == ("invalid", False)
    assert "\\n" in result.problems[0] and "\n" not in result.problems[0]


def test_front_matter_comments_and_quotes_are_ignored():
    meta, sections = gate.parse_plan(PLAN.replace("approved_by: Adam Nugraha", 'approved_by: "Adam Nugraha"'))
    assert meta["status"] == "approved"
    assert meta["approved_by"] == "Adam Nugraha"
    assert sections["how to undo it"] == "Revert the merge."


def test_subheadings_stay_inside_their_section():
    text = PLAN.replace("Revert the merge.", "### Steps\nRevert the merge.")
    _, sections = gate.parse_plan(text)
    assert "### Steps" in sections["how to undo it"]


# Against a real git repository -----------------------------------------------------------------------------

def run(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    run(tmp_path, "init", "-q", "-b", "main")
    run(tmp_path, "config", "user.email", "test@example.com")
    run(tmp_path, "config", "user.name", "Test")
    (tmp_path / "glue").mkdir()
    (tmp_path / "glue" / "actions.py").write_text("def bounce():\n    return None\n")
    (tmp_path / "plans").mkdir()
    (tmp_path / "plans" / "2026-12-01-old.md").write_text(PLAN)
    run(tmp_path, "add", "-A")
    run(tmp_path, "commit", "-q", "-m", "base")
    run(tmp_path, "checkout", "-q", "-b", "work")
    return tmp_path


def commit(repo, message="change"):
    run(repo, "add", "-A")
    run(repo, "commit", "-q", "-m", message)


def change_code(repo):
    (repo / "glue" / "actions.py").write_text("def bounce(devices):\n    return devices\n")


def gate_main(repo, *extra):
    return gate.main(["--repo", str(repo), "--base", "main", "--head", "work", *extra])


def outputs(path):
    """Parse a GITHUB_OUTPUT file written with name<<END blocks."""
    found, lines = {}, Path(path).read_text().split("\n")
    i = 0
    while i < len(lines):
        match = re.match(r"^(\w+)<<(END_\w+)$", lines[i])
        if match:
            end = lines.index(match.group(2), i + 1)
            found[match.group(1)] = "\n".join(lines[i + 1:end])
            i = end
        i += 1
    return found


def test_git_code_without_a_plan_fails(repo, capsys):
    change_code(repo)
    commit(repo)
    assert gate_main(repo) == 1
    assert "::error title=Plan check::" in capsys.readouterr().out


def test_git_code_with_a_new_approved_plan_passes(repo):
    change_code(repo)
    (repo / PLAN_PATH).write_text(PLAN)
    commit(repo)
    assert gate_main(repo) == 0


def test_git_an_old_plan_marked_done_approves_nothing(repo, capsys):
    change_code(repo)
    old = repo / "plans" / "2026-12-01-old.md"
    old.write_text(old.read_text().replace("status: approved", "status: done"))
    commit(repo)
    assert gate_main(repo) == 1
    assert "approves nothing new" in capsys.readouterr().out


def test_git_a_draft_on_main_can_be_approved_in_the_build(repo):
    run(repo, "checkout", "-q", "main")
    (repo / PLAN_PATH).write_text(PLAN.replace("status: approved", "status: draft"))
    commit(repo, "plan up for review")
    run(repo, "checkout", "-q", "-B", "work")
    (repo / PLAN_PATH).write_text(PLAN)
    change_code(repo)
    commit(repo)
    assert gate_main(repo) == 0


def test_git_deleted_plan_and_binary_file_are_handled(repo):
    (repo / "plans" / "2026-12-01-old.md").unlink()
    (repo / "logo.png").write_bytes(bytes(range(256)) * 4)
    commit(repo)
    changes = {c.path: c for c in gate.read_changes(str(repo), "main", "work")}
    assert changes["plans/2026-12-01-old.md"].deleted
    assert changes["logo.png"].binary
    assert gate.read_plans(str(repo), "work", list(changes.values())) == {}
    assert gate_main(repo, "--labels", '["trivial"]') == 1


def test_git_labels_come_as_json_or_a_list(repo):
    (repo / "README.md").write_text("typo fixed\n")
    commit(repo)
    assert gate_main(repo, "--labels", '["trivial"]') == 0
    assert gate_main(repo, "--labels", "docs, trivial") == 0
    assert gate_main(repo, "--labels", "[]") == 1


def test_git_classify_never_fails_and_writes_outputs(repo, tmp_path_factory, monkeypatch):
    out = tmp_path_factory.mktemp("gh") / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    change_code(repo)
    commit(repo)
    assert gate_main(repo, "--classify") == 0
    assert outputs(out) == {"kind": "planned", "ok": "false", "plans": ""}


def test_git_a_file_name_cannot_forge_an_output(repo, tmp_path_factory, monkeypatch):
    out = tmp_path_factory.mktemp("gh") / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    change_code(repo)
    (repo / "plans" / "x\nkind=trivial\nz=y.md").write_text(PLAN)
    commit(repo)
    assert gate_main(repo, "--classify") == 0
    assert outputs(out) == {"kind": "invalid", "ok": "false", "plans": ""}
    assert gate_main(repo) == 1


def test_git_failure_is_exit_code_2(repo, capsys):
    assert gate.main(["--repo", str(repo), "--base", "main", "--head", "no-such-branch"]) == 2
    assert "git failed" in capsys.readouterr().out
