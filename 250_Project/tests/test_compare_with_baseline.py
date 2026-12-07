"""Tests for the baseline comparison: hand-made numbers only."""
from tests.compare_with_baseline import mcnemar_p, paired_counts


def test_paired_counts_sorts_every_case_into_one_cell():
    ours = {"a": True, "b": True, "c": False, "d": False}
    base = {"a": True, "b": False, "c": True, "d": False}
    assert paired_counts(ours, base) == {"both_right": 1, "only_ours": 1, "only_baseline": 1, "both_wrong": 1}


def test_mcnemar_lopsided_split_is_real_and_even_split_is_not():
    assert mcnemar_p(19, 0) < 0.001          # we fix 19, break 0: clearly better
    assert mcnemar_p(5, 5) == 1.0            # equal trade: no difference
    assert mcnemar_p(3, 1) > 0.05            # too few disagreements to tell
    assert mcnemar_p(0, 0) == 1.0
