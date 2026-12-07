"""Tests for the ablation scorer: hand-made numbers only, no cases are loaded."""
import copy

import pytest

from agents.common import load_config
from tests.ablation import (LEAVE_OUT, LEVELS, VARIANTS, ablation_table, add_levels, check_sanity, leave_out_markdown,
                            leave_out_rows, limit_budget, markdown_table, quality_gated_label, shift_only_label,
                            shift_width_label, variant_config)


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


def same_variants(rows):
    """Variant runs that agree with the frozen run (every variant name -> the same rows)."""
    return {name: [dict(r) for r in rows] for name in VARIANTS}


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
    base = [toy_row(shift=-0.10, ratio=0.90, first_rule="quality_fail", first_label="Inconclusive",
                    predicted="Distinct")]
    rows = add_levels(base, config, same_variants(base))
    r = rows[0]
    assert (r["level1"], r["level2"], r["level2q"], r["level3"], r["level4"]) == \
        ("Distinct", "Distinct", "Inconclusive", "Inconclusive", "Distinct")


def test_add_levels_reads_split_levels_from_the_variant_runs(config):
    base = [toy_row(shift=-0.10, ratio=1.0, first_rule="distinct_strong", first_label="Distinct",
                    predicted="Distinct", expected="Distinct")]
    variants = same_variants(base)
    variants["no_strong"][0]["first_label"] = "Inconclusive"       # without the rule: not narrow -> Inconclusive
    variants["remeasure_only"][0]["predicted"] = "Consistent"
    variants["line_scan_only"][0]["predicted"] = "Inconclusive"
    r = add_levels(base, config, variants)[0]
    assert (r["level3a"], r["level3"], r["level4r"], r["level4s"], r["level4"]) == \
        ("Inconclusive", "Distinct", "Consistent", "Inconclusive", "Distinct")


def test_ablation_table_scores_each_level_against_its_key(config):
    base = [
        toy_row("P1", "clean_pristine"),
        # first call Inconclusive (right for one measurement); follow-up says Consistent (right after follow-up)
        toy_row("P2", "patch_edge_right", shift=0.05, first_rule="right_shift", first_label="Inconclusive",
                predicted="Consistent", expected="Inconclusive", after="Consistent"),
    ]
    rows = add_levels(base, config, same_variants(base))
    table = ablation_table(rows)
    assert len(table) == len(LEVELS)
    by_title = {title: acc for title, acc, _ in table}
    assert by_title["3b. + strong-left-shift rule (full first call)"]["ALL"] == (2, 2)
    assert by_title["4. + full follow-up"]["ALL"] == (2, 2)
    assert by_title["3b vs after-follow-up key (no follow-up)"]["ALL"] == (1, 2)
    assert all(worst == 0 for _, _, worst in table)


def test_worst_cell_counts_consistent_called_distinct(config):
    base = [toy_row(shift=-0.10, ratio=0.90, first_label="Distinct", predicted="Distinct")]
    assert ablation_table(add_levels(base, config, same_variants(base)))[0][2] == 1


def test_markdown_table_has_one_line_per_level(config):
    base = [toy_row()]
    text = markdown_table(ablation_table(add_levels(base, config, same_variants(base))))
    lines = text.splitlines()
    assert len(lines) == 2 + len(LEVELS)
    assert "clean_pristine" in lines[0] and "1/1 (100.0%)" in lines[2]


def test_check_sanity_catches_wrong_totals(tmp_path, config):
    base = [toy_row()]
    rows = add_levels(base, config, same_variants(base))
    with pytest.raises(AssertionError):
        check_sanity("practice", rows, tmp_path)     # 1 right answer, not 300


def test_variant_config_changes_a_copy_and_none_removes(config):
    new = variant_config(config, {"spectroscopy.strong_left_shift_eV": None, "quality.min_snr": -1.0})
    assert "strong_left_shift_eV" not in new["spectroscopy"] and new["quality"]["min_snr"] == -1.0
    assert config["spectroscopy"]["strong_left_shift_eV"] == 0.08 and config["quality"]["min_snr"] == 5.0


class ToyCase:
    """Just the two budget counters of a Case."""
    remeasures_left, scans_left = 2, 1


def test_limit_budget_hides_only_the_chosen_follow_up():
    c = limit_budget(ToyCase(), keep_remeasures=False, keep_line_scan=True)
    assert (c.remeasures_left, c.scans_left) == (0, 1)
    c = limit_budget(ToyCase(), keep_remeasures=True, keep_line_scan=False)
    assert (c.remeasures_left, c.scans_left) == (2, 0)


def test_every_leave_out_row_names_a_known_variant():
    assert all(v is None or v in VARIANTS for _, v, _ in LEAVE_OUT)


def test_leave_out_rows_scores_one_measurement_and_after_follow_up():
    # one patch-edge spot: first call Inconclusive (right), follow-up Consistent (right after follow-up)
    base = [toy_row("P1", "patch_edge_right", shift=0.05, first_rule="right_shift", first_label="Inconclusive",
                    predicted="Consistent", expected="Inconclusive", after="Consistent")]
    variants = same_variants(base)
    variants["no_sample"][0]["first_label"] = "Distinct"          # a variant that gets the first call wrong
    table = {title: (single["ALL"], after["ALL"]) for title, single, after, _, _ in leave_out_rows(base, variants)}
    assert table["Full system (level 4)"] == ((1, 1), (1, 1))
    assert table["- Measurement agent"] == ((1, 1), (0, 1))         # no follow-up: first label vs after key
    assert table["- Sample agent (XPS)"] == ((0, 1), (1, 1))
    text = leave_out_markdown(leave_out_rows(base, variants))
    assert "| - Measurement agent | 1/1 | +0 | 0/1 | -1 |" in text
