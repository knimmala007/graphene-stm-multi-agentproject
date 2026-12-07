"""Tests for the ablation scorer: hand-made numbers only, no cases are loaded."""
import copy

import pytest

from agents.common import load_config
from tests.ablation import (LEVELS, ablation_table, add_levels, check_sanity, markdown_table, quality_gated_label,
                            shift_only_label, shift_width_label)


@pytest.fixture
def config():
    """A copy of the config with the CLAUDE.md thresholds fixed, so the tests do not depend on tuning."""
    c = copy.deepcopy(load_config())
    c["spectroscopy"].update(consistent_if_shift_below_eV=0.04, distinct_if_left_shift_at_least_eV=0.06,
                             narrow_peak_width_ratio_below=0.95)
    return c


def toy_row(case_id="P1", case_type="clean_pristine", shift=0.0, ratio=1.0, first_rule="consistent",
            first_label="Consistent", predicted="Consistent", expected="Consistent", after=None):
    """One fake prediction row, shaped like run_practice.predict's rows."""
    return {"case_id": case_id, "case_type": case_type, "shift_eV": shift, "width_ratio": ratio,
            "first_rule": first_rule, "first_label": first_label, "predicted": predicted,
            "expected_label": expected, "expected_label_after_followup": after or expected}


def test_shift_only_rule(config):
    assert shift_only_label(0.01, config) == "Consistent"
    assert shift_only_label(-0.039, config) == "Consistent"
    assert shift_only_label(-0.05, config) == "Inconclusive"     # grey zone
    assert shift_only_label(-0.06, config) == "Distinct"         # exactly on the line counts
    assert shift_only_label(0.05, config) == "Inconclusive"      # right shift
    assert shift_only_label(None, config) == "Inconclusive"      # no fitted peak


def test_width_rule_only_blocks_distinct(config):
    assert shift_width_label(-0.10, 0.90, config) == "Distinct"
    assert shift_width_label(-0.10, 0.95, config) == "Inconclusive"   # not narrower
    assert shift_width_label(-0.10, None, config) == "Inconclusive"
    assert shift_width_label(0.0, 1.20, config) == "Consistent"       # width does not matter here


def test_quality_gate(config):
    assert quality_gated_label(0.0, 1.0, False, config) == "Inconclusive"
    assert quality_gated_label(-0.10, 0.90, True, config) == "Distinct"


def test_add_levels_uses_quality_rule_and_orchestrator_labels(config):
    rows = add_levels([toy_row(shift=-0.10, ratio=0.90, first_rule="quality_fail", first_label="Inconclusive",
                               predicted="Distinct")], config)
    r = rows[0]
    assert (r["level1"], r["level2"], r["level2q"], r["level3"], r["level4"]) == \
        ("Distinct", "Distinct", "Inconclusive", "Inconclusive", "Distinct")


def test_ablation_table_scores_each_level_against_its_key(config):
    rows = add_levels([
        toy_row("P1", "clean_pristine"),
        # first call Inconclusive (right for one measurement); follow-up says Consistent (right after follow-up)
        toy_row("P2", "patch_edge_right", shift=0.05, first_rule="right_shift", first_label="Inconclusive",
                predicted="Consistent", expected="Inconclusive", after="Consistent"),
    ], config)
    table = ablation_table(rows)
    assert len(table) == len(LEVELS)
    by_title = {title: acc for title, acc, _ in table}
    assert by_title["3. + XPS (full first call)"]["ALL"] == (2, 2)
    assert by_title["4. + follow-up"]["ALL"] == (2, 2)
    assert by_title["3 vs after-follow-up key (no follow-up)"]["ALL"] == (1, 2)
    assert all(worst == 0 for _, _, worst in table)


def test_worst_cell_counts_consistent_called_distinct(config):
    rows = add_levels([toy_row(shift=-0.10, ratio=0.90, first_label="Distinct", predicted="Distinct")], config)
    assert ablation_table(rows)[0][2] == 1


def test_markdown_table_has_one_line_per_level(config):
    text = markdown_table(ablation_table(add_levels([toy_row()], config)))
    lines = text.splitlines()
    assert len(lines) == 2 + len(LEVELS)
    assert "clean_pristine" in lines[0] and "1/1 (100.0%)" in lines[2]


def test_check_sanity_catches_wrong_totals(tmp_path, config):
    rows = add_levels([toy_row()], config)
    with pytest.raises(AssertionError):
        check_sanity("practice", rows, tmp_path)     # 1 right answer, not 300
