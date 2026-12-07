"""Tests for the Sample agent. Practice cases only."""
import copy
from types import SimpleNamespace

import numpy as np
import pytest

from agents.common import load_config
from agents.sample.sample import sample_agent

E = np.round(np.arange(388.0, 408.0001, 0.1), 1)      # same energy grid as the real cases


def fake_case(intensity, energies=E):
    """A tiny stand-in for Case: only the two XPS arrays the Sample agent reads."""
    return SimpleNamespace(xps_E=np.asarray(energies, dtype=float), xps_I=np.asarray(intensity, dtype=float))


def spectrum(bump_center=None, bump_height=1.0, noise=0.05, seed=0):
    """Make a sloped straight background, plus an optional Gaussian bump, plus random noise."""
    rng = np.random.default_rng(seed)
    y = 2.0 + 0.03 * (E - 388.0) + rng.normal(0, noise, E.size)
    if bump_center is not None:
        y += bump_height * np.exp(-0.5 * ((E - bump_center) / 0.6) ** 2)
    return y


@pytest.fixture
def config():
    """A copy of the config with the sample settings fixed, so later tuning cannot break these tests."""
    c = copy.deepcopy(load_config())
    c["sample"].update(xps_n1s_eV=398.4, peak_over_noise_sigma=3, signal_half_width_eV=1.5,
                       background_inner_offset_eV=4.0, background_outer_offset_eV=7.5)
    return c


# --- made-up spectra --------------------------------------------------------------------
def test_bump_at_n1s_is_present(config):
    assert sample_agent(fake_case(spectrum(bump_center=398.4)), config)["nitrogen_present"] is True


def test_no_bump_is_not_present(config):
    assert sample_agent(fake_case(spectrum()), config)["nitrogen_present"] is False


def test_bump_far_away_is_not_present(config):
    # 388.3 eV is on the grid but well left of every window (the left background starts at 390.9).
    assert sample_agent(fake_case(spectrum(bump_center=388.3)), config)["nitrogen_present"] is False


# --- unusable data ----------------------------------------------------------------------
def test_nan_gives_none(config):
    y = spectrum(bump_center=398.4)
    y[50] = np.nan
    verdict = sample_agent(fake_case(y), config)
    assert verdict["nitrogen_present"] is None
    assert "NaN" in verdict["reason"]


def test_infinity_gives_none(config):
    y = spectrum(bump_center=398.4)
    y[10] = np.inf
    assert sample_agent(fake_case(y), config)["nitrogen_present"] is None


def test_data_not_covering_windows_gives_none(config):
    keep = E >= 395.0                         # lost the left background window
    verdict = sample_agent(fake_case(spectrum(bump_center=398.4)[keep], E[keep]), config)
    assert verdict["nitrogen_present"] is None
    assert "cover" in verdict["reason"]


def test_mismatched_lengths_give_none(config):
    verdict = sample_agent(fake_case(spectrum(bump_center=398.4)[:-5]), config)
    assert verdict["nitrogen_present"] is None


def test_window_edges_are_included(config):
    # Data that stop exactly at 390.9 and 405.9 eV still cover the windows.
    keep = (E >= 390.9 - 1e-9) & (E <= 405.9 + 1e-9)
    verdict = sample_agent(fake_case(spectrum(bump_center=398.4)[keep], E[keep]), config)
    assert verdict["nitrogen_present"] is True


# --- verdict shape ----------------------------------------------------------------------
def test_verdict_keys_and_plain_types(config):
    expected = {"agent", "nitrogen_present", "peak_height", "noise_sigma", "score", "threshold_sigma", "reason"}
    good = sample_agent(fake_case(spectrum(bump_center=398.4)), config)
    assert set(good) == expected
    assert good["agent"] == "sample"
    assert type(good["nitrogen_present"]) is bool
    for key in ("peak_height", "noise_sigma", "score", "threshold_sigma"):
        assert type(good[key]) is float
    assert type(good["reason"]) is str and good["reason"].startswith("Sample contains nitrogen")

    bad = sample_agent(fake_case(spectrum()[:-1]), config)
    assert set(bad) == expected
    assert bad["nitrogen_present"] is None and type(bad["threshold_sigma"]) is float
    assert type(bad["reason"]) is str and bad["reason"]


def test_config_none_uses_project_config():
    assert sample_agent(fake_case(spectrum(bump_center=398.4)))["agent"] == "sample"


def test_changing_multiplier_changes_answer(config):
    case = fake_case(spectrum(bump_center=398.4))
    score = sample_agent(case, config)["score"]
    config["sample"]["peak_over_noise_sigma"] = score + 1
    assert sample_agent(case, config)["nitrogen_present"] is False
    config["sample"]["peak_over_noise_sigma"] = score - 1
    assert sample_agent(case, config)["nitrogen_present"] is True


# --- done-when on practice cases ---------------------------------------------------------
def test_done_when_practice_cases(practice_cases, config):
    doped = practice_cases("clean_doped")
    missing = practice_cases("doped_missing_xps")
    assert len(doped) == 80 and len(missing) == 30
    assert all(sample_agent(c, config)["nitrogen_present"] is True for c in doped)
    assert all(sample_agent(c, config)["nitrogen_present"] is False for c in missing)
