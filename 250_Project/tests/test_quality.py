"""Tests for the Quality agent. Practice cases only."""
import copy
import statistics

import numpy as np
import pytest

from agents.common import load_config
from agents.quality.quality import decide, longest_flat_run, quality_agent

V = np.round(np.arange(2.60, 6.9001, 0.01), 2)


class FakeCase:
    """A tiny stand-in for Case: only what the Quality agent reads."""

    def __init__(self, spot):
        self.V = V
        self.spot = np.asarray(spot, dtype=float)


@pytest.fixture
def config():
    """A copy of the config with min_snr fixed at 5, so Step 6 tuning cannot break these tests."""
    c = copy.deepcopy(load_config())
    c["quality"]["min_snr"] = 5.0
    c["quality"]["max_flat_run_points"] = 10
    return c


# --- the owner's decide() ---------------------------------------------------------------
def test_decide_above_below_and_at_threshold():
    assert decide(8.0, 5.0)[0] is True
    assert decide(3.0, 5.0)[0] is False
    assert decide(5.0, 5.0)[0] is True          # exactly at the threshold passes, like the baseline
    assert isinstance(decide(8.0, 5.0)[1], str)


# --- made-up spectra --------------------------------------------------------------------
def test_clean_peak_passes_and_pure_noise_fails(config):
    rng = np.random.default_rng(0)
    peak = 3.0 * np.exp(-((V - 5.5) / 0.05) ** 2)
    assert quality_agent(FakeCase(peak + rng.normal(0, 0.05, V.size)), config)["passed"] is True
    assert quality_agent(FakeCase(rng.normal(0, 0.5, V.size)), config)["passed"] is False


@pytest.mark.parametrize("bad", [np.full(V.size, np.nan), np.r_[np.zeros(V.size - 1), np.inf],
                                 [], [1.0, 2.0], np.zeros((2, V.size))])
def test_bad_input_fails_without_crashing(config, bad):
    verdict = quality_agent(FakeCase(np.zeros(V.size)), config, spectrum=bad)
    assert verdict["passed"] is False and verdict["snr"] is None


def test_spectrum_argument_is_used(config):
    noisy = np.random.default_rng(1).normal(0, 0.5, V.size)
    clean = 3.0 * np.exp(-((V - 5.5) / 0.05) ** 2) + 0.01 * np.sin(V * 50)
    assert quality_agent(FakeCase(noisy), config, spectrum=clean)["passed"] is True


def test_min_snr_comes_from_config(config):
    case = FakeCase(3.0 * np.exp(-((V - 5.5) / 0.05) ** 2) + np.random.default_rng(2).normal(0, 0.05, V.size))
    config["quality"]["min_snr"] = 1e9
    assert quality_agent(case, config)["passed"] is False


def test_verdict_keys_and_plain_types(config, practice_cases):
    verdict = quality_agent(practice_cases("clean_pristine")[0], config)
    assert set(verdict) == {"agent", "passed", "snr", "noise_sigma", "peak_height", "flat_run_points",
                            "min_snr", "reason"}
    assert type(verdict["passed"]) is bool and type(verdict["snr"]) is float
    assert type(verdict["flat_run_points"]) is int


# --- dead stretches (flat runs) -------------------------------------------------------------
def test_longest_flat_run():
    assert longest_flat_run(np.array([1.0, 2.0, 3.0])) == 1
    assert longest_flat_run(np.array([1.0, 2.0, 2.0, 2.0, 3.0, 3.0])) == 3


def test_dead_stretch_fails_even_though_snr_looks_high(config, practice_cases):
    case = practice_cases("clean_pristine")[0]
    dead = np.where((case.V > 5.0) & (case.V < 6.0), 0.0, case.spot)
    verdict = quality_agent(case, config, spectrum=dead)
    assert verdict["passed"] is False and "dead stretch" in verdict["reason"]


def test_no_practice_curve_has_a_dead_stretch(config, practice_cases):
    for case_type in ("clean_pristine", "clean_doped", "noisy_spectrum"):
        for case in practice_cases(case_type):
            assert quality_agent(case, config)["flat_run_points"] < config["quality"]["max_flat_run_points"]


# --- done-when, on practice cases ---------------------------------------------------------
def test_done_when_noisy_below_median_clean(config, practice_cases):
    clean_snr = [quality_agent(c, config)["snr"] for c in practice_cases("clean_pristine")]
    noisy = practice_cases("noisy_spectrum")
    middle = statistics.median(clean_snr)
    assert all(quality_agent(c, config)["snr"] < middle for c in noisy)


def test_noisy_fail_and_clean_pass(config, practice_cases):
    assert all(quality_agent(c, config)["passed"] is False for c in practice_cases("noisy_spectrum"))
    assert all(quality_agent(c, config)["passed"] is True for c in practice_cases("clean_pristine"))


def test_no_budget_spent(config, practice_cases):
    case = practice_cases("clean_pristine")[0]
    quality_agent(case, config)
    assert case.remeasures_left == 2 and case.scans_left == 1
