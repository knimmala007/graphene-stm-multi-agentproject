"""Tests for the Step 6 tuning tool. Hand-made numbers, plus the real practice folder (never the exam)."""
from collections import Counter
from pathlib import Path

from agents.common import load_config
from tests.tune_practice import (bootstrap_range, keep_change, make_folds, practice_paths, set_value)


def fake_types():
    """The real practice mix: 55, 40, 80, 35, 30, 30, 30 cases per type."""
    counts = {"clean_pristine": 55, "tip_offset_pristine": 40, "clean_doped": 80, "grey_zone_shift": 35,
              "noisy_spectrum": 30, "patch_edge_right": 30, "doped_missing_xps": 30}
    types, n = {}, 0
    for t, k in counts.items():
        for _ in range(k):
            n += 1
            types[f"P{n:04d}"] = t
    return types


def test_folds_are_60_each_with_the_same_type_mix():
    types = fake_types()
    folds = make_folds(types)
    assert [len(f) for f in folds] == [60] * 5
    assert set().union(*folds) == set(types)                      # every case in exactly one fold
    assert sum(len(f) for f in folds) == 300
    mixes = [Counter(types[i] for i in f) for f in folds]
    assert all(m == mixes[0] for m in mixes)
    assert mixes[0]["clean_doped"] == 16 and mixes[0]["clean_pristine"] == 11


def test_same_seed_same_folds_and_other_seed_differs():
    types = fake_types()
    assert make_folds(types, seed=250) == make_folds(types, seed=250)
    assert make_folds(types, seed=250) != make_folds(types, seed=1)


def test_only_practice_cases_are_used():
    paths = practice_paths()
    assert len(paths) == 300
    assert all(p.parent.name == "practice" for p in paths)
    source = (Path(__file__).parent / "tune_practice.py").read_text()
    assert "/ \"exam\"" not in source and "'exam'" not in source


def test_set_value_changes_only_one_value_and_leaves_the_original():
    config = load_config()
    new = set_value(config, "spectroscopy.strong_left_shift_eV", 0.123)
    assert new["spectroscopy"]["strong_left_shift_eV"] == 0.123
    assert config["spectroscopy"].get("strong_left_shift_eV") != 0.123          # original untouched
    assert new["quality"] == config["quality"]


def report(before_s, after_s, before_f, after_f, folds_s, folds_f, worst=0, new_wrong=()):
    """A hand-made compare() report."""
    part = lambda b, a, fl: {"before": b, "after": a, "folds_before": fl[0], "folds_after": fl[1],
                             "worst_cell": worst, "new_wrong_consistent": list(new_wrong), "changed": []}
    return {"single": part(before_s, after_s, folds_s), "followup": part(before_f, after_f, folds_f)}


SAME = ([60] * 5, [60] * 5)


def test_keep_change_accepts_a_clean_gain():
    r = report(292, 300, 281, 281, ([58] * 5, [60] * 5), SAME)
    assert keep_change(r)[0] is True


def test_keep_change_rejects_a_trade_off_and_no_gain():
    assert keep_change(report(292, 295, 281, 280, ([58] * 5, [59] * 5), SAME))[0] is False
    assert keep_change(report(292, 292, 281, 281, SAME, SAME))[0] is False


def test_keep_change_rejects_a_gain_from_only_three_folds():
    r = report(290, 292, 281, 281, ([58, 58, 58, 58, 58], [60, 60, 60, 57, 57]), SAME)
    keep, reasons = keep_change(r)
    assert keep is False and "Rule 2" in reasons[0]


def test_keep_change_rejects_worst_cell_and_new_wrong_consistent():
    gain = ([58] * 5, [60] * 5)
    assert keep_change(report(290, 300, 281, 281, gain, SAME, worst=1))[0] is False
    assert keep_change(report(290, 300, 281, 281, gain, SAME, new_wrong=["P0015"]))[0] is False


def test_bootstrap_range_brackets_the_accuracy():
    flags = [True] * 280 + [False] * 20
    lo, hi = bootstrap_range(flags)
    assert lo < 280 / 300 < hi
    assert 0.0 <= lo and hi <= 1.0
