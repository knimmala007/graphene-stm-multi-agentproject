"""Tests for the shared helpers."""
import numpy as np

from agents.common import is_usable, load_config


def test_load_config_has_every_section():
    config = load_config()
    assert {"quality", "spectroscopy", "sample", "measurement"} <= set(config)


def test_is_usable():
    assert is_usable([1.0, 2.0, 3.0], 3)
    assert not is_usable([1.0, 2.0], 3)                 # wrong length
    assert not is_usable([[1.0, 2.0, 3.0]], 3)          # not flat
    assert not is_usable([1.0, np.nan, 3.0], 3)
    assert not is_usable([1.0, np.inf, 3.0], 3)


def test_practice_cases_fixture(practice_cases):
    cases = practice_cases("clean_pristine")
    assert cases and all(c.case_id.startswith("P") for c in cases)
