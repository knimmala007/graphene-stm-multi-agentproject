"""Tests for the Orchestrator. Hand-made verdict dicts for the rules, practice cases for the end-to-end checks."""
import copy
from pathlib import Path

import pytest

from agents.common import load_config
from agents.orchestrator.orchestrator import (RULES, apply_rules, ends_match_reference, judge_followup,
                                              orchestrator_agent)


@pytest.fixture
def config():
    """A copy of the config with the CLAUDE.md thresholds fixed, so Step 6 tuning cannot break these tests."""
    c = copy.deepcopy(load_config())
    c["spectroscopy"].update(consistent_if_shift_below_eV=0.04, distinct_if_left_shift_at_least_eV=0.06,
                             narrow_peak_width_ratio_below=0.95)
    return c


def verdicts(passed=True, fit_ok=True, odd=False, shift=0.0, ratio=1.0, nitrogen=True):
    """Make the three verdict dicts the rules read, with sensible defaults (a clean pristine spot)."""
    return ({"passed": passed},
            {"fit_ok": fit_ok, "odd_shape": odd, "shift_eV": shift if fit_ok else None,
             "width_ratio": ratio if fit_ok else None},
            {"nitrogen_present": nitrogen})


def rule(config, **kw):
    """Shortcut: the rule name apply_rules picks for these verdicts."""
    return apply_rules(*verdicts(**kw), config)[1]


# --- the gates that say "cannot trust this measurement" -------------------------------------
def test_quality_fail_wins_even_with_zero_shift(config):
    assert apply_rules(*verdicts(passed=False, shift=0.0), config) == ("Inconclusive", "quality_fail")


def test_fit_fail_and_odd_shape_are_inconclusive(config):
    assert rule(config, fit_ok=False) == "fit_fail"
    assert rule(config, odd=True, shift=0.0) == "odd_shape"


# --- the shift rules, at their edges -------------------------------------------------------
def test_consistent_edge(config):
    assert rule(config, shift=0.039) == "consistent"
    assert rule(config, shift=-0.039) == "consistent"
    assert rule(config, shift=-0.04) != "consistent"          # 0.04 itself is NOT below 0.04


def test_distinct_needs_all_three_and_boundary_counts(config):
    assert apply_rules(*verdicts(shift=-0.06, ratio=0.94, nitrogen=True), config) == ("Distinct", "distinct")
    assert rule(config, shift=-0.10, ratio=0.95, nitrogen=True) == "not_narrow"   # exactly 0.95 is not narrower
    assert rule(config, shift=-0.10, ratio=0.80, nitrogen=False) == "no_nitrogen"
    assert rule(config, shift=-0.10, ratio=0.80, nitrogen=None) == "no_nitrogen"  # unknown never gives Distinct


def test_no_nitrogen_is_named_before_not_narrow(config):
    """not_narrow must mean 'nitrogen is there': the Measurement agent re-measures only those."""
    assert rule(config, shift=-0.10, ratio=1.0, nitrogen=False) == "no_nitrogen"


def test_right_shift_and_grey_zone(config):
    assert rule(config, shift=+0.10) == "right_shift"
    assert rule(config, shift=+0.04) == "right_shift"
    assert rule(config, shift=-0.05, ratio=0.80) == "grey_zone"


def test_every_rule_gives_its_listed_label(config):
    cases = [dict(passed=False), dict(fit_ok=False), dict(odd=True), dict(shift=0.0),
             dict(shift=-0.1, ratio=0.8), dict(shift=0.1), dict(shift=-0.05),
             dict(shift=-0.1, ratio=0.8, nitrogen=False), dict(shift=-0.1, ratio=1.0)]
    names = set()
    for kw in cases:
        label, name = apply_rules(*verdicts(**kw), config)
        assert label == RULES[name][0]
        names.add(name)
    assert names == set(RULES)          # every rule is reachable


def test_thresholds_come_from_the_config(config):
    assert rule(config, shift=-0.05) == "grey_zone"
    config["spectroscopy"]["consistent_if_shift_below_eV"] = 0.06
    assert rule(config, shift=-0.05) == "consistent"


# --- follow-up evidence ------------------------------------------------------------------------
def test_ends_match_reference():
    assert ends_match_reference([0.01] + [0.2] * 12, 0.04) is True
    assert ends_match_reference([0.2] * 12 + [-0.03], 0.04) is True
    assert ends_match_reference([0.2] * 6 + [0.0] + [0.2] * 6, 0.04) is False   # only the ends count
    assert ends_match_reference([None] + [0.2] * 12, 0.04) is False
    assert ends_match_reference([], 0.04) is False


def test_judge_followup(config):
    sample = {"nitrogen_present": True}
    q, s, _ = verdicts(shift=0.01)
    assert judge_followup({"action": "remeasure", "quality": q, "spectroscopy": s}, sample, config)[0] == "Consistent"
    assert judge_followup({"action": "line_scan", "scan_shifts": [0.0] + [0.2] * 12}, sample, config)[0] == "Consistent"
    assert judge_followup({"action": "line_scan", "scan_shifts": [0.2] * 13}, sample, config)[0] == "Inconclusive"
    assert judge_followup({"action": "none"}, sample, config) is None


# --- real practice cases --------------------------------------------------------------------------
def test_clean_pristine_cases_are_consistent(practice_cases, config):
    for c in practice_cases("clean_pristine"):
        out = orchestrator_agent(c, config)
        assert out["label"] == "Consistent", c.case_id
        assert isinstance(out["reasons"], list) and out["reasons"]


def test_no_true_consistent_called_distinct(practice_cases, config):
    """The worst mistake: calling pristine graphene 'Distinct'."""
    for t in ("clean_pristine", "tip_offset_pristine", "patch_edge_right", "grey_zone_shift"):
        for c in practice_cases(t):
            assert orchestrator_agent(c, config)["label"] != "Distinct", c.case_id


def test_measurement_not_called_when_first_label_is_decided(practice_cases, config):
    calls = []

    def fake_measurement(case, trigger, cfg):
        calls.append(trigger)
        return {"action": "none", "reason": "fake"}

    for c in practice_cases("clean_pristine")[:5]:
        out = orchestrator_agent(c, config, use_followups=True, measurement=fake_measurement)
        assert out["followup"] is None
    assert calls == []
    c = practice_cases("noisy_spectrum")[0]
    out = orchestrator_agent(c, config, use_followups=True, measurement=fake_measurement)
    assert calls == ["quality_fail"] and out["label"] == "Inconclusive"


def test_orchestrator_never_reads_the_answer_key():
    source = (Path(__file__).resolve().parents[1] / "agents" / "orchestrator" / "orchestrator.py").read_text()
    for word in ("key", "expected_label", "manifest", "exam"):
        assert word not in source, word
