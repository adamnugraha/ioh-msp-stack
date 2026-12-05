"""Tests of scripts/review_comment.py. Run from the repository root: python -m pytest -q scripts/tests"""
import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "review_comment.py"
spec = importlib.util.spec_from_file_location("review_comment", SCRIPT)
comment = importlib.util.module_from_spec(spec)
sys.modules["review_comment"] = comment
spec.loader.exec_module(comment)


def review(findings=(), checks=(), verdict="FINDINGS", summary="Sends the chosen devices to the playbook."):
    return {"verdict": verdict, "summary": summary, "findings": list(findings), "checks": list(checks)}


def finding(severity, where="glue/msp_glue/console/actions.py:40", problem="Runs on every device.",
            fix="Limit the run to the chosen devices."):
    return {"where": where, "severity": severity, "problem": problem, "fix": fix}


def check(result, cid="G-1", criterion="Bounce runs on the chosen device", detail="test_bounce passed"):
    return {"id": cid, "criterion": criterion, "result": result, "detail": detail}


def test_no_result_blocks_and_says_so():
    for raw in (None, "", "not json", "[]", '{"verdict": "PASS"}', '{"findings": {}, "checks": []}'):
        text, blocking = comment.render(comment.load(raw))
        assert blocking == 1
        assert "no result" in text and text.startswith(comment.MARKER)


def test_a_clean_review_passes():
    text, blocking = comment.render(review(checks=[check("PASS")], verdict="PASS"), head="abcdef1234",
                                    plans="plans/2026-12-05-x.md")
    assert blocking == 0
    assert "### Review round 1: passed" in text
    assert "Reviewed `abcdef1` against `plans/2026-12-05-x.md`" in text
    assert "This check fails" not in text


def test_findings_are_ranked_and_only_critical_and_high_block():
    data = review([finding("low"), finding("high"), finding("medium"), finding("critical"), finding("high")])
    text, blocking = comment.render(data)
    assert blocking == 3
    assert "### Review round 1: 1 critical, 2 high, 1 medium, 1 low" in text
    order = [line.split("**")[1] for line in text.splitlines() if line[:1].isdigit() and ". **" in line]
    assert order == ["critical", "high", "high", "medium", "low"]


def test_medium_and_low_do_not_block():
    _, blocking = comment.render(review([finding("medium"), finding("low")]))
    assert blocking == 0


def test_an_unknown_severity_goes_last_and_does_not_block():
    text, blocking = comment.render(review([finding("weird"), finding("low")]))
    assert blocking == 0
    assert text.index("**low**") < text.index("**weird**")


def test_cannot_verify_is_listed_for_the_owner():
    data = review(checks=[check("PASS"), check("CANNOT VERIFY", cid="R-1", criterion="Works on a real Cisco switch",
                                                detail="Needs the lab: run Bounce interface on sw-01")])
    text, blocking = comment.render(data)
    assert blocking == 0
    assert "no findings, 1 for you to check" in text
    assert "**Needs you**" in text and "R-1 Works on a real Cisco switch" in text


def test_text_cannot_break_the_table():
    data = review([finding("high", problem="a | b\nc")], [check("FAIL", detail="x | y\n\nz")])
    text, _ = comment.render(data)
    assert "a \\| b c" in text
    assert "| G-1 | Bounce runs on the chosen device | FAIL: x \\| y z |" in text


def test_round_three_hands_the_rest_to_the_owner():
    data = review([finding("high")])
    assert "owner's call" not in comment.render(data, round_no=2)[0]
    assert "This is round 3" in comment.render(data, round_no=3)[0]
    assert "owner's call" not in comment.render(review([finding("low")]), round_no=3)[0]


def test_items_that_are_not_objects_are_skipped():
    data = review(["text", finding("high"), 3], ["text", check("PASS")])
    text, blocking = comment.render(data)
    assert blocking == 1 and "1 high" in text


def test_main_writes_the_comment_and_the_outputs(tmp_path, monkeypatch, capsys):
    out, gh_output, summary = tmp_path / "comment.md", tmp_path / "output", tmp_path / "summary"
    monkeypatch.setenv("REVIEW", json.dumps(review([finding("critical")])))
    monkeypatch.setenv("GITHUB_OUTPUT", str(gh_output))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert comment.main(["--out", str(out), "--round", "2", "--head", "0123456789"]) == 0
    assert "### Review round 2: 1 critical" in out.read_text()
    assert gh_output.read_text() == "blocking=1\n"
    assert summary.read_text() == out.read_text()
    assert "blocking=1" in capsys.readouterr().out


def test_main_without_a_review_blocks(tmp_path, monkeypatch):
    monkeypatch.delenv("REVIEW", raising=False)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    comment.main(["--out", str(tmp_path / "comment.md")])
    assert (tmp_path / "output").read_text() == "blocking=1\n"
