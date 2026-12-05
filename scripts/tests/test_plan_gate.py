"""Tests of scripts/plan_gate.py. Run from the repository root: python -m pytest -q scripts/tests"""
import importlib.util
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


def plan_change(lines=20):
    return Change(PLAN_PATH, lines=lines)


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


def test_a_small_trivial_change_needs_no_plan():
    result = gate.decide([Change("README.md", lines=4)], ["trivial"], {})
    assert (result.kind, result.ok) == ("trivial", True)


def test_trivial_has_a_size_limit():
    result = gate.decide([Change("README.md", lines=20), Change("docs/install.md", lines=11)], ["trivial"], {})
    assert not result.ok
    assert "31 lines" in result.problems[0]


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
    for mention in (".github/workflows/review.yml", "the .github folder"):
        text = PLAN.replace("sends the device list.", f"sends the device list.\n- {mention}")
        assert gate.decide([workflow, plan_change()], [], {PLAN_PATH: text}).ok


def test_a_checked_script_is_named_by_its_path_or_file_name():
    script = Change("scripts/plan_gate.py", lines=5)
    vague = PLAN.replace("sends the device list.", "sends the device list.\n- a fix in scripts/")
    assert not gate.decide([script, plan_change()], [], {PLAN_PATH: vague}).ok
    named = PLAN.replace("sends the device list.", "sends the device list.\n- plan_gate.py reads labels")
    assert gate.decide([script, plan_change()], [], {PLAN_PATH: named}).ok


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
    (tmp_path / "plans" / "old.md").write_text(PLAN)
    run(tmp_path, "add", "-A")
    run(tmp_path, "commit", "-q", "-m", "base")
    run(tmp_path, "checkout", "-q", "-b", "work")
    return tmp_path


def commit(repo, message="change"):
    run(repo, "add", "-A")
    run(repo, "commit", "-q", "-m", message)


def gate_main(repo, *extra):
    return gate.main(["--repo", str(repo), "--base", "main", "--head", "work", *extra])


def test_git_code_without_a_plan_fails(repo, capsys):
    (repo / "glue" / "actions.py").write_text("def bounce(devices):\n    return devices\n")
    commit(repo)
    assert gate_main(repo) == 1
    assert "::error title=Plan check::" in capsys.readouterr().out


def test_git_code_with_an_approved_plan_passes(repo):
    (repo / "glue" / "actions.py").write_text("def bounce(devices):\n    return devices\n")
    (repo / PLAN_PATH).write_text(PLAN)
    commit(repo)
    assert gate_main(repo) == 0


def test_git_deleted_plan_and_binary_file_are_handled(repo):
    (repo / "plans" / "old.md").unlink()
    (repo / "logo.png").write_bytes(bytes(range(256)) * 4)
    commit(repo)
    changes = {c.path: c for c in gate.read_changes(str(repo), "main", "work")}
    assert changes["plans/old.md"].deleted
    assert changes["logo.png"].lines == 0
    assert gate.read_plans(str(repo), "work", list(changes.values())) == {}


def test_git_labels_come_as_json_or_a_list(repo):
    (repo / "README.md").write_text("typo fixed\n")
    commit(repo)
    assert gate_main(repo, "--labels", '["trivial"]') == 0
    assert gate_main(repo, "--labels", "docs, trivial") == 0
    assert gate_main(repo, "--labels", "[]") == 1


def test_git_classify_never_fails_and_writes_outputs(repo, tmp_path_factory, monkeypatch):
    out = tmp_path_factory.mktemp("gh") / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    (repo / "glue" / "actions.py").write_text("def bounce(devices):\n    return devices\n")
    commit(repo)
    assert gate_main(repo, "--classify") == 0
    assert "kind=planned\nok=false\nplans=\n" in out.read_text()


def test_git_failure_is_exit_code_2(repo, capsys):
    assert gate.main(["--repo", str(repo), "--base", "main", "--head", "no-such-branch"]) == 2
    assert "git failed" in capsys.readouterr().out
