"""Tests for agents_v2 and tests/tune_v2.py. Toy inputs where possible; a few PRACTICE cases (never exam or boundary)."""
import copy

import numpy as np
import pytest

from agents.common import ROOT, Case, load_config
from agents.measurement.measurement import measurement_agent
from agents.orchestrator.orchestrator import orchestrator_agent
from agents_v2 import load_config_v2, run_case
from agents_v2.measurement import (averaged_quality_config_v2, check_average, measurement_agent_v2, middle_points,
                                   v2_settings)
from agents_v2.orchestrator import apply_broad_left, is_broad_left
from tests.tune_v2 import by_map_table, lomo_view_b, parse_v2_value, per_type, per_type_compare, predict_v2

PRACTICE = ROOT / "data" / "synthetic_dataset" / "cases" / "practice"
ALL_OFF = {"averaged_snr_smoothing_points": None, "line_scan_after_quality_fail": False,
           "line_scan_middle_half_points": 2, "broad_left_shift_ratio_at_least": None}


def practice_case(case_id):
    """A fresh practice case (fresh = its follow-up budget is unused)."""
    return Case(PRACTICE / f"{case_id}.json")


@pytest.fixture
def v2_off():
    """config_v2 with every v2 change switched off and v1's averaged-SNR bar: this should behave exactly like v1."""
    c = load_config_v2()
    c["v2"] = dict(ALL_OFF)
    c["measurement"]["min_snr_after_remeasure"] = load_config()["measurement"]["min_snr_after_remeasure"]
    return c


# --- the config ---------------------------------------------------------------------------------
def test_config_v2_is_a_copy_of_v1_apart_from_the_v2_changes(v2_off):
    off = copy.deepcopy(v2_off)
    off.pop("v2")
    assert off == load_config()
    assert open(ROOT / "configs" / "config_v2.yaml").readline().startswith("# v2: tuned on practice only")


def test_v2_settings_missing_section_means_all_off():
    assert v2_settings(load_config()) == {}
    assert v2_settings({"v2": {"a": 1}}) == {"a": 1}


# --- measurement (changes 1 and 2) ----------------------------------------------------------------
def test_averaged_quality_config_v2_sets_bar_and_smoothing(v2_off):
    v2_off["measurement"]["min_snr_after_remeasure"] = 5.0
    same = averaged_quality_config_v2(v2_off)                 # smoothing switched off: v1's 2 points stay
    assert same["quality"]["min_snr"] == 5.0 and same["quality"]["smoothing_sigma_points"] == 2
    v2_off["v2"]["averaged_snr_smoothing_points"] = 1
    new = averaged_quality_config_v2(v2_off)
    assert new["quality"]["smoothing_sigma_points"] == 1
    assert v2_off["quality"]["smoothing_sigma_points"] == 2   # the original is not changed


def test_middle_points():
    assert middle_points(list(range(13)), 2) == [4, 5, 6, 7, 8]
    assert middle_points(list(range(13)), 0) == [6]
    assert middle_points(list(range(5)), 9) == [0, 1, 2, 3, 4]


def test_check_average_of_identical_copies_has_no_spread(v2_off):
    case = practice_case("P0001")
    out = check_average(case, [case.spot] * 3, v2_off)
    assert out["action"] == "remeasure" and out["shift_error_eV"] == pytest.approx(0.0)
    assert out["spectroscopy"]["shift_eV"] == pytest.approx(out["single_shifts_eV"][0])


def test_measurement_v2_switched_off_equals_v1(v2_off):
    for cid, trigger in (("P0017", "quality_fail"), ("P0001", "right_shift"), ("P0003", "grey_zone")):
        new, old = measurement_agent_v2(practice_case(cid), trigger, v2_off), measurement_agent(practice_case(cid),
                                                                                               trigger, v2_off)
        assert new["action"] == old["action"] and new["reason"] == old["reason"]


def test_change_2_adds_the_middle_line_scan_points_only_when_quality_still_fails(v2_off):
    v2_off["v2"]["line_scan_after_quality_fail"] = True
    out = measurement_agent_v2(practice_case("P0017"), "quality_fail", v2_off)   # noisy, averaged SNR too low
    assert out["line_scan_used"] == 1 and out["scan_points_averaged"] == 5 and len(out["single_shifts_eV"]) == 8
    out = measurement_agent_v2(practice_case("P0003"), "quality_fail", v2_off)   # averaged SNR already passes
    assert out["line_scan_used"] == 0 and len(out["single_shifts_eV"]) == 3
    out = measurement_agent_v2(practice_case("P0001"), "right_shift", v2_off)    # other triggers: v1 unchanged
    assert out["action"] == "line_scan"


def test_change_1_raises_the_averaged_snr_of_a_doped_noisy_spot(v2_off):
    old = measurement_agent_v2(practice_case("P0079"), "quality_fail", v2_off)["quality"]["snr"]
    v2_off["v2"]["averaged_snr_smoothing_points"] = 1
    new = measurement_agent_v2(practice_case("P0079"), "quality_fail", v2_off)["quality"]["snr"]
    assert new > old


# --- orchestrator (change 3) --------------------------------------------------------------------
def test_is_broad_left():
    assert is_broad_left("distinct_strong", 1.3, 1.25)
    assert not is_broad_left("distinct_strong", 1.2, 1.25)
    assert not is_broad_left("distinct", 1.3, 1.25)          # only the strong rule ignores width
    assert not is_broad_left("distinct_strong", 1.3, None)   # switched off
    assert not is_broad_left("distinct_strong", None, 1.25)


def toy_result(ratio, rule="distinct_strong"):
    """A v1-shaped Orchestrator result with only the parts change 3 reads."""
    return {"first_label": "Distinct", "first_rule": rule, "label": "Distinct", "rule": rule, "followup": None,
            "confidence": 1.0, "confidence_parts": {}, "reasons": [], "reason": "",
            "verdicts": {"quality": {"snr": 20.0, "min_snr": 5.0},
                         "spectroscopy": {"shift_eV": -0.12, "width_ratio": ratio},
                         "sample": {"score": 9.0}}}


def test_apply_broad_left_overrules_only_broad_strong_calls(v2_off):
    assert apply_broad_left(toy_result(1.4), v2_off)["label"] == "Distinct"            # switched off
    v2_off["v2"]["broad_left_shift_ratio_at_least"] = 1.25
    out = apply_broad_left(toy_result(1.4), v2_off)
    assert (out["first_label"], out["first_rule"], out["label"], out["rule"]) == \
        ("Inconclusive", "broad_left", "Inconclusive", "broad_left")
    assert 0.0 <= out["confidence"] <= 1.0 and "BROADER" in out["reason"]
    assert apply_broad_left(toy_result(0.9), v2_off)["label"] == "Distinct"


# --- the entry point ------------------------------------------------------------------------------
def test_run_case_all_changes_off_reproduces_v1_labels(v2_off):
    v1 = load_config()
    paths = sorted(PRACTICE.glob("*.json"))[::3]                  # 100 practice cases, every case type
    for p in paths:
        new = run_case(Case(p), v2_off)
        old = orchestrator_agent(Case(p), v1, use_followups=True, measurement=measurement_agent)
        assert (new["first_label"], new["label"], new["rule"]) == (old["first_label"], old["label"], old["rule"]), p.name
        assert new["version"] == "v2"


def test_run_case_default_config_and_no_followups():
    out = run_case(practice_case("P0017"), use_followups=False)
    assert out["followup"] is None and out["label"] == out["first_label"] == "Inconclusive"


# --- tests/tune_v2.py helpers ---------------------------------------------------------------------
def test_parse_v2_value():
    assert parse_v2_value("true") is True and parse_v2_value("False") is False and parse_v2_value("null") is None
    assert parse_v2_value("1.5") == 1.5


def toy_rows(right_followup):
    """Prediction rows like predict_v2's: 4 cases on 2 maps; the first `right_followup` are right after follow-up."""
    rows = {}
    for n, cid in enumerate(["A1", "A2", "B1", "B2"]):
        rows[cid] = {"type": "noisy_spectrum", "single": "Inconclusive", "expected_single": "Inconclusive",
                     "followup": "Distinct" if n < right_followup else "Inconclusive", "expected_followup": "Distinct"}
    return rows


TOY_INFO = {cid: {"split": "practice", "world_map": cid[0], "type": "noisy_spectrum"} for cid in ["A1", "A2", "B1", "B2"]}


def test_per_type_and_per_type_compare():
    assert per_type(toy_rows(1), "followup") == {"noisy_spectrum": (1, 4)}
    assert "| noisy_spectrum | 4 | 4 / 1 | 4 / 3 |" in per_type_compare(toy_rows(1), toy_rows(3))


def test_by_map_table():
    lines = by_map_table(toy_rows(0), toy_rows(4), TOY_INFO)
    assert lines[2] == "| A | 2 | 2 | 2 | 0/2 (0.0%) | 2/2 (100.0%) |"
    assert lines[-1].startswith("| All | 4 |")


def test_lomo_view_b_picks_the_value_that_helps_on_the_other_maps():
    result = lomo_view_b(toy_rows(0), {1: toy_rows(4), 2: toy_rows(0)}, TOY_INFO)
    assert [(m, value) for m, value, _, _ in result] == [("A", 1), ("B", 1)]
    assert result[0][3]["followup"] == 2


def test_predict_v2_rows_have_both_scores(v2_off):
    rows = predict_v2(v2_off, [PRACTICE / "P0001.json"])
    assert set(rows["P0001"]) == {"type", "single", "followup", "expected_single", "expected_followup"}
