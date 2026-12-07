"""Tests for the Spectroscopy agent. Practice cases only."""
import copy
import statistics

import numpy as np
import pytest

from agents.common import load_config
from agents.spectroscopy.spectroscopy import spectroscopy_agent

V = np.round(np.arange(2.60, 6.9001, 0.01), 2)

VERDICT_KEYS = {"agent", "fit_ok", "ref_peak_eV", "spot_peak_eV", "shift_eV",
                "ref_width_eV", "spot_width_eV", "width_ratio", "extra_peaks", "odd_shape", "reason"}
NUMBER_KEYS = VERDICT_KEYS - {"agent", "fit_ok", "reason", "extra_peaks", "odd_shape"}


class FakeCase:
    """A tiny stand-in for Case: only what the Spectroscopy agent reads (no key, no case_id)."""

    def __init__(self, spot, reference, voltages=V):
        self.V = voltages
        self.spot = np.asarray(spot, dtype=float)
        self.reference = np.asarray(reference, dtype=float)


def peak(centre, width, height):
    """A made-up Gaussian peak on the test voltage axis."""
    return height * np.exp(-0.5 * ((V - centre) / width) ** 2)


def three_peaks(second_centre=5.10, second_width=0.10):
    """A made-up curve: first peak at 3.8 V, second near 5.1 V, and a TALLER third peak at 5.9 V."""
    return peak(3.8, 0.10, 1.0) + peak(second_centre, second_width, 1.0) + peak(5.9, 0.10, 2.0)


@pytest.fixture
def config():
    """A copy of the config with the spectroscopy settings fixed at the plan's values,
    so Step 6 tuning cannot break these tests."""
    c = copy.deepcopy(load_config())
    c["spectroscopy"].update({
        "smoothing_sigma_points": 2,
        "second_peak_window_V": [4.6, 6.3],
        "peak_min_prominence_fraction": 0.15,
        "spot_search_half_range_V": 0.30,
        "fit_half_window_V": 0.35,
        "odd_shape_prominence_fraction": 0.2,
    })
    return c


# --- made-up curves ---------------------------------------------------------------------
def test_known_shift_is_recovered(config):
    reference = three_peaks(5.10)
    spot = three_peaks(5.00)
    verdict = spectroscopy_agent(FakeCase(spot, reference), config)
    assert verdict["fit_ok"] is True
    assert abs(verdict["shift_eV"] - (-0.10)) < 0.005


def test_identical_curves_give_zero_shift_and_ratio_one(config):
    curve = three_peaks()
    verdict = spectroscopy_agent(FakeCase(curve, curve), config)
    assert verdict["fit_ok"] is True
    assert verdict["shift_eV"] == pytest.approx(0.0, abs=1e-9)
    assert verdict["width_ratio"] == pytest.approx(1.0, abs=1e-9)


def test_narrower_peak_gives_ratio_below_0_95(config):
    reference = three_peaks(second_width=0.10)
    spot = three_peaks(second_width=0.07)
    verdict = spectroscopy_agent(FakeCase(spot, reference), config)
    assert verdict["fit_ok"] is True
    assert verdict["width_ratio"] < 0.95


def test_second_peak_chosen_even_when_third_is_taller(config):
    curve = three_peaks()
    verdict = spectroscopy_agent(FakeCase(curve, curve), config)
    assert verdict["ref_peak_eV"] == pytest.approx(5.10, abs=0.01)


# --- inputs that must give fit_ok False ---------------------------------------------------
def test_flat_reference_fails(config):
    verdict = spectroscopy_agent(FakeCase(three_peaks(), np.ones_like(V)), config)
    assert verdict["fit_ok"] is False
    assert "reference" in verdict["reason"]


def test_nan_fails(config):
    spot = three_peaks()
    spot[100] = np.nan
    verdict = spectroscopy_agent(FakeCase(spot, three_peaks()), config)
    assert verdict["fit_ok"] is False


def test_infinity_in_reference_fails(config):
    reference = three_peaks()
    reference[50] = np.inf
    verdict = spectroscopy_agent(FakeCase(three_peaks(), reference), config)
    assert verdict["fit_ok"] is False


def test_wrong_shape_fails(config):
    verdict = spectroscopy_agent(FakeCase(three_peaks()[:-5], three_peaks()), config)
    assert verdict["fit_ok"] is False


def test_spot_peak_at_search_edge_fails(config):
    # The spot's only peak is at 5.6 V, outside 5.1 +/- 0.3, so its highest point in range is the edge.
    spot = peak(5.6, 0.10, 1.0)
    verdict = spectroscopy_agent(FakeCase(spot, three_peaks()), config)
    assert verdict["fit_ok"] is False
    assert "edge" in verdict["reason"]


# --- interface ---------------------------------------------------------------------------
def test_spectrum_argument_is_used(config):
    reference = three_peaks(5.10)
    case = FakeCase(reference, reference)                  # the case's own spot has no shift
    verdict = spectroscopy_agent(case, config, spectrum=three_peaks(5.00))
    assert verdict["shift_eV"] == pytest.approx(-0.10, abs=0.005)


def test_verdict_keys_and_plain_types(config):
    good = spectroscopy_agent(FakeCase(three_peaks(), three_peaks()), config)
    bad = spectroscopy_agent(FakeCase(three_peaks(), np.ones_like(V)), config)
    for verdict in (good, bad):
        assert set(verdict) == VERDICT_KEYS
        assert verdict["agent"] == "spectroscopy"
        assert type(verdict["fit_ok"]) is bool
        assert type(verdict["reason"]) is str
    for name in NUMBER_KEYS:
        assert type(good[name]) is float
        assert bad[name] is None
    assert type(good["extra_peaks"]) is int and type(good["odd_shape"]) is bool
    assert bad["extra_peaks"] is None and bad["odd_shape"] is None


# --- odd shapes ------------------------------------------------------------------------------
def test_single_peak_is_normal_shape(config):
    verdict = spectroscopy_agent(FakeCase(three_peaks(), three_peaks()), config)
    assert verdict["odd_shape"] is False and verdict["extra_peaks"] == 0


def test_two_merged_peaks_are_odd_shape(config):
    # The spot's second resonance is split into two bumps 0.18 V apart (like a boundary row).
    spot = peak(3.8, 0.10, 1.0) + peak(5.06, 0.04, 1.0) + peak(5.24, 0.04, 0.8) + peak(5.9, 0.10, 2.0)
    verdict = spectroscopy_agent(FakeCase(spot, three_peaks()), config)
    assert verdict["odd_shape"] is True and verdict["extra_peaks"] >= 1
    assert "odd shape" in verdict["reason"]


def test_clean_practice_cases_are_never_odd(practice_cases, config):
    for case_type in ("clean_pristine", "tip_offset_pristine", "clean_doped"):
        for case in practice_cases(case_type):
            assert spectroscopy_agent(case, config)["odd_shape"] is False


def test_works_without_config_argument():
    verdict = spectroscopy_agent(FakeCase(three_peaks(), three_peaks()))
    assert verdict["fit_ok"] is True


# --- done-when (practice cases) -----------------------------------------------------------
def test_done_when_practice_targets(practice_cases, config):
    pristine = [spectroscopy_agent(c, config) for c in practice_cases("clean_pristine")]
    doped = [spectroscopy_agent(c, config) for c in practice_cases("clean_doped")]
    assert pristine and doped
    assert all(v["fit_ok"] for v in pristine)
    assert all(v["fit_ok"] for v in doped)
    assert statistics.median(abs(v["shift_eV"]) for v in pristine) < 0.02
    assert all(v["shift_eV"] < 0 for v in doped)
