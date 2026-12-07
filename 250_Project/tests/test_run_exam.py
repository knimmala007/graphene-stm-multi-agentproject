"""Tests for the exam runner and the shared scorer pieces. These tests NEVER open exam data."""
import json
import sys

import pytest

from agents.common import ROOT, load_config

sys.path.insert(0, str(ROOT / "tests"))
from run_exam import FREEZE_MESSAGE, PREDICTIONS, check_ready, make_summary, write_summary  # noqa: E402
from run_practice import LABELS, load_cases, predict  # noqa: E402

ROW_KEYS = {"case_id", "case_type", "expected", "predicted", "rule", "confidence", "first_label",
            "first_confidence", "expected_label", "expected_label_after_followup"}


def fake_git(dirty="", subject=FREEZE_MESSAGE):
    """Make a fake git runner: 'status' prints `dirty`, 'log --format=%s' prints `subject`."""
    def runner(args):
        if args[0] == "status":
            return dirty
        if "--format=%s" in args:
            return subject
        return "abc123"
    return runner


def test_load_cases_rejects_unknown_split():
    with pytest.raises(ValueError):
        load_cases("Exam ")


def test_predict_on_five_practice_cases_gives_five_rows():
    rows = predict(load_cases("practice")[:5], load_config(), followups=True)
    assert len(rows) == 5
    for r in rows:
        assert ROW_KEYS <= set(r)
        assert r["predicted"] in LABELS and r["first_label"] in LABELS


def test_practice_run_still_has_300_rows():
    rows = predict(load_cases("practice"), load_config(), followups=False)
    assert len(rows) == 300


def test_check_ready_flags_existing_predictions(tmp_path):
    (tmp_path / PREDICTIONS).write_text("already run")
    problems = check_ready(tmp_path, fake_git())
    assert len(problems) == 1 and "already exists" in problems[0]


def test_check_ready_flags_dirty_tree(tmp_path):
    problems = check_ready(tmp_path, fake_git(dirty=" M configs/config.yaml"))
    assert len(problems) == 1 and "uncommitted" in problems[0]


def test_check_ready_flags_wrong_freeze_subject(tmp_path):
    problems = check_ready(tmp_path, fake_git(subject="Step 6: tweak width"))
    assert len(problems) == 1 and "freeze" in problems[0]


def test_check_ready_passes_when_clean(tmp_path):
    assert check_ready(tmp_path, fake_git()) == []


def test_summary_json_round_trips(tmp_path):
    rows = [
        {"case_type": "a", "first_label": "Consistent", "expected_label": "Consistent",
         "predicted": "Consistent", "expected_label_after_followup": "Consistent"},
        {"case_type": "b", "first_label": "Distinct", "expected_label": "Consistent",
         "predicted": "Inconclusive", "expected_label_after_followup": "Inconclusive"},
    ]
    baseline = {"ALL": 0.5, "a": 1.0, "b": 0.0}
    summary = make_summary(rows, {"one_measurement": baseline, "after_followup": baseline}, "abc123")
    text = write_summary(summary, tmp_path)

    assert json.loads((tmp_path / "exam_summary.json").read_text()) == summary
    single = summary["scores"]["one_measurement"]
    assert single["accuracy"]["ALL"] == {"right": 1, "total": 2, "fraction": 0.5}
    assert single["worst_cell_consistent_called_distinct"] == 1
    assert summary["scores"]["after_followup"]["accuracy"]["ALL"]["right"] == 2
    assert "Overall: 1/2" in text and (tmp_path / "exam_summary.txt").read_text() == text
