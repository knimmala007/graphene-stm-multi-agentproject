"""Tests for the Measurement agent. Made-up spectra and practice cases only."""
import copy
from pathlib import Path

import numpy as np
import pytest

from agents.common import ROOT, Case, load_config
from agents.measurement.measurement import (ACTIONS, average_spectra, measurement_agent, shift_statistics)
from agents.orchestrator.orchestrator import orchestrator_agent
from generate_dataset import BudgetError


@pytest.fixture
def config():
    """A copy of the config with the CLAUDE.md thresholds fixed, so Step 6 tuning cannot break these tests."""
    c = copy.deepcopy(load_config())
    c["quality"]["min_snr"] = 5.0
    c["spectroscopy"].update(consistent_if_shift_below_eV=0.04, distinct_if_left_shift_at_least_eV=0.06,
                             narrow_peak_width_ratio_below=0.95, strong_left_shift_eV=0.08)
    return c


class CountingCase:
    """Wraps a real Case and counts how often the budget is touched."""

    def __init__(self, case):
        self._case = case
        self.remeasure_calls = 0
        self.scan_calls = 0

    def __getattr__(self, name):
        return getattr(self._case, name)

    def remeasure(self):
        self.remeasure_calls += 1
        return self._case.remeasure()

    def line_scan(self):
        self.scan_calls += 1
        return self._case.line_scan()


# --- small helpers ---------------------------------------------------------------------------------
def test_averaging_three_noisy_copies_shrinks_noise_by_sqrt3():
    rng = np.random.default_rng(0)
    noise = rng.normal(0, 1.0, (3, 20000))
    assert np.std(average_spectra(noise)) == pytest.approx(1 / np.sqrt(3), rel=0.03)


def test_shift_statistics():
    mean, spread, error = shift_statistics([-0.04, -0.05, -0.06])
    assert mean == pytest.approx(-0.05)
    assert spread == pytest.approx(0.01)
    assert error == pytest.approx(0.01 / np.sqrt(3))
    assert shift_statistics([None, -0.05]) == (-0.05, None, None)
    assert shift_statistics([]) == (None, None, None)


# --- which budget each trigger spends ------------------------------------------------------------
def test_triggers_map_to_actions():
    assert ACTIONS == {"quality_fail": "remeasure", "grey_zone": "remeasure",
                       "not_narrow": "remeasure", "right_shift": "line_scan"}


def test_noisy_case_spends_two_remeasures_and_no_scan(practice_cases, config):
    c = CountingCase(practice_cases("noisy_spectrum")[0])
    out = measurement_agent(c, "quality_fail", config)
    assert out["action"] == "remeasure" and out["remeasures_used"] == 2
    assert (c.remeasure_calls, c.scan_calls) == (2, 0)
    assert len(out["single_shifts_eV"]) == 3
    with pytest.raises(BudgetError):
        c.remeasure()                         # the budget really is spent


def test_patch_edge_spends_only_the_line_scan(practice_cases, config):
    c = CountingCase(practice_cases("patch_edge_right")[0])
    out = measurement_agent(c, "right_shift", config)
    assert out["action"] == "line_scan" and len(out["scan_shifts"]) == 13
    assert (c.remeasure_calls, c.scan_calls) == (0, 1)
    assert out["shift_range_eV"] > 0.04       # the answer depends on where you measure


def test_no_nitrogen_and_fit_fail_spend_nothing(practice_cases, config):
    for trigger in ("no_nitrogen", "fit_fail", "odd_shape", "consistent"):
        c = CountingCase(practice_cases("doped_missing_xps")[0])
        out = measurement_agent(c, trigger, config)
        assert out["action"] == "none"
        assert (c.remeasure_calls, c.scan_calls) == (0, 0)


def test_budget_already_used_means_no_action(practice_cases, config):
    c = practice_cases("grey_zone_shift")[0]
    c.remeasure(), c.remeasure()
    assert measurement_agent(c, "grey_zone", config)["action"] == "none"


# --- end to end on practice cases (through the Orchestrator) ------------------------------------------
def run(case, config):
    """Run the Orchestrator with follow-ups on a FRESH copy of the case (the shared fixture's budget may be spent)."""
    fresh = Case(ROOT / "data" / "synthetic_dataset" / "cases" / "practice" / f"{case.case_id}.json")
    return orchestrator_agent(fresh, config, use_followups=True, measurement=measurement_agent)


def test_all_patch_edges_become_consistent_after_line_scan(practice_cases, config):
    for c in practice_cases("patch_edge_right"):
        assert run(c, config)["label"] == "Consistent", c.case_id


def test_grey_zone_stays_inconclusive_after_repeats(practice_cases, config):
    """Too big to ignore, too small to trust: repeats tighten the estimate, but must not flip the label."""
    for c in practice_cases("grey_zone_shift"):
        out = run(c, config)
        assert out["label"] == "Inconclusive", c.case_id
        if out["first_rule"] == "grey_zone":
            assert out["followup"]["shift_error_eV"] is not None


def test_noisy_follow_up_beats_baseline_and_never_calls_pristine_distinct(practice_cases, config):
    right = 0
    for c in practice_cases("noisy_spectrum"):
        out = run(c, config)
        right += out["label"] == c.key["expected_label_after_followup"]      # tests may read the answers
        if c.key["underlying_truth"] == "Consistent":
            assert out["label"] != "Distinct", c.case_id
    assert right >= 15                         # baseline after follow-up: 15/30


def test_measurement_never_reads_the_answer_key():
    source = (Path(__file__).resolve().parents[1] / "agents" / "measurement" / "measurement.py").read_text()
    for word in ("key", "expected_label", "manifest", "exam"):
        assert word not in source, word


# --- Step 6: separate SNR bar for the averaged spectrum ----------------------------------------------
def test_averaged_quality_config_uses_its_own_bar(config):
    from agents.measurement.measurement import averaged_quality_config
    config["measurement"]["min_snr_after_remeasure"] = 4.7
    new = averaged_quality_config(config)
    assert new["quality"]["min_snr"] == 4.7
    assert config["quality"]["min_snr"] == 5.0                 # the first call's bar is untouched
    del config["measurement"]["min_snr_after_remeasure"]
    assert averaged_quality_config(config)["quality"]["min_snr"] == 5.0


def test_remeasure_verdict_records_the_bar_it_used(practice_cases, config):
    config["measurement"]["min_snr_after_remeasure"] = 4.7
    c = Case(ROOT / "data" / "synthetic_dataset" / "cases" / "practice" / f"{practice_cases('noisy_spectrum')[0].case_id}.json")
    out = measurement_agent(c, "quality_fail", config)
    assert out["quality"]["min_snr"] == 4.7
