"""Tests for tests/compare_configs.py and configs/config_no_strong.yaml."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import compare_configs as cc  # noqa: E402


def read(path):
    with open(ROOT / path) as f:
        return yaml.safe_load(f)


def test_no_strong_config_is_frozen_config_minus_the_strong_rule():
    frozen, side = read("configs/config.yaml"), read("configs/config_no_strong.yaml")
    assert "strong_left_shift_eV" in frozen["spectroscopy"]
    assert "strong_left_shift_eV" not in side["spectroscopy"]
    frozen["spectroscopy"].pop("strong_left_shift_eV")
    assert frozen == side


def toy_rows():
    return [  # one right Distinct, one wrong Distinct (boundary), one right Inconclusive
        {"case_type": "clean_doped", "first_label": "Distinct", "predicted": "Distinct",
         "expected_label": "Distinct", "expected_label_after_followup": "Distinct"},
        {"case_type": "boundary", "first_label": "Distinct", "predicted": "Distinct",
         "expected_label": "Inconclusive", "expected_label_after_followup": "Inconclusive"},
        {"case_type": "boundary", "first_label": "Inconclusive", "predicted": "Inconclusive",
         "expected_label": "Inconclusive", "expected_label_after_followup": "Inconclusive"},
    ]


def test_wrong_distinct_counts_only_distinct_calls_that_disagree_with_the_key():
    assert cc.wrong_distinct(toy_rows(), "predicted", "expected_label_after_followup") == 1


def test_summarise_scores_both_calls_overall_and_per_type():
    s = cc.summarise(toy_rows())
    assert s["one"]["ALL"] == (2, 3) and s["after"]["boundary"] == (1, 2)
    assert s["wrong_distinct_one"] == 1 and s["wrong_distinct_after"] == 1


def test_cell_formats_right_over_total_with_percent():
    assert cc.cell((29, 60)) == "29/60 (48.3%)"


def test_markdown_has_one_summary_row_per_system_and_set():
    s = cc.summarise(toy_rows())
    md = cc.markdown({("v1 frozen", "boundary"): s, ("v2", "boundary"): s})
    assert "| v1 frozen | boundary | 2/3 (66.7%) |" in md and "| v2 | boundary |" in md


def test_load_set_and_run_system_on_three_real_boundary_cases():
    config = read("configs/config.yaml")
    rows = cc.run_system("v1", config, cc.load_set("boundary")[:3])
    assert len(rows) == 3 and all(r["case_type"] == "boundary" for r in rows)
