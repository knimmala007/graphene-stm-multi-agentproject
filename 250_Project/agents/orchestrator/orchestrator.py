"""Orchestrator: collects the agents' verdicts, applies the rules in config.yaml, and gives the label.

It is the ONLY place that decides Consistent / Distinct / Inconclusive. The other agents only measure.
If the first label is Inconclusive and follow-ups are switched on, it asks the Measurement agent for new
evidence and applies the same rules again. It never looks at the answers stored in a case.
"""
from agents.common import load_config
from agents.quality.quality import quality_agent
from agents.sample.sample import sample_agent
from agents.spectroscopy.spectroscopy import spectroscopy_agent

# Which label each rule gives, and a plain-English sentence for the reasons list.
RULES = {
    "quality_fail": ("Inconclusive", "The spectrum failed the quality check, so its peaks cannot be trusted."),
    "fit_fail":     ("Inconclusive", "The second resonance could not be measured in the spot or reference."),
    "odd_shape":    ("Inconclusive", "The peak has extra bumps (merged peaks), so its width means nothing."),
    "consistent":   ("Consistent",   "The peak did not move: looks like pristine graphene."),
    "distinct":     ("Distinct",     "Peak moved left, got narrower, and the sample contains nitrogen."),
    "right_shift":  ("Inconclusive", "The peak moved RIGHT, which nitrogen does not do (maybe an island edge)."),
    "grey_zone":    ("Inconclusive", "The peak moved left, but too little to be sure (grey zone)."),
    "no_nitrogen":  ("Inconclusive", "The peak moved left, but XPS found no nitrogen in the sample."),
    "not_narrow":   ("Inconclusive", "The peak moved left and nitrogen is present, but the peak is not narrower."),
}


def apply_rules(quality, spectro, sample, config):
    """Turn the three verdict dicts into (label, rule_name), using the thresholds in config.

    Works on plain dicts, so tests can feed it hand-made numbers. rule_name is one of the names in RULES.
    The Measurement agent uses rule_name to choose its action, so the names must match exactly:
      quality_fail / fit_fail / odd_shape  - the measurement itself cannot be trusted
      consistent                           - |shift| below consistent_if_shift_below_eV
      distinct                             - all three Distinct conditions hold
      right_shift                          - shift is at or above +consistent_if_shift_below_eV
      grey_zone                            - moved left, but less than distinct_if_left_shift_at_least_eV
      no_nitrogen                          - moved left far enough, but nitrogen_present is not True
      not_narrow                           - moved left far enough, nitrogen True, width ratio not below the bar
    """
    s = config["spectroscopy"]
    consistent_below = s["consistent_if_shift_below_eV"]       # 0.04
    distinct_at_least = s["distinct_if_left_shift_at_least_eV"]  # 0.06
    narrow_below = s["narrow_peak_width_ratio_below"]          # 0.95
    shift = spectro.get("shift_eV")
    ratio = spectro.get("width_ratio")
    nitrogen = sample.get("nitrogen_present")

    # 1. Can the measurement be trusted at all? Quality comes FIRST: a noisy curve can look unshifted by luck.
    if quality.get("passed") is not True:
        name = "quality_fail"
    elif spectro.get("fit_ok") is not True:
        name = "fit_fail"
    elif spectro.get("odd_shape"):
        name = "odd_shape"
    # 2. Where did the peak go?
    elif abs(shift) < consistent_below:
        name = "consistent"
    elif shift >= consistent_below:
        name = "right_shift"
    elif shift > -distinct_at_least:
        name = "grey_zone"
    # 3. Far enough left. Nitrogen is checked before width, so not_narrow always means "nitrogen is there".
    elif nitrogen is not True:
        name = "no_nitrogen"
    elif ratio >= narrow_below:
        name = "not_narrow"
    else:
        name = "distinct"
    return RULES[name][0], name


def ends_match_reference(scan_shifts, tolerance):
    """True when either END of the line scan has a shift smaller than tolerance (in size).

    The idea: near an island edge the peak is pushed right, but walking away from the edge it comes back
    to where the reference has it. A missing end shift (None) does not count as a match.
    """
    ends = [x for x in (scan_shifts[0], scan_shifts[-1]) if x is not None] if scan_shifts else []
    return any(abs(x) < tolerance for x in ends)


def judge_followup(followup, sample, config):
    """Turn the Measurement agent's new evidence into (label, rule_name), or None if it brought nothing.

    remeasure: the same rules again, on the Quality and Spectroscopy verdicts of the averaged spectrum.
    line_scan: Consistent when an end of the scan matches the reference, otherwise it stays right_shift.
    """
    action = followup.get("action")
    if action == "remeasure":
        return apply_rules(followup["quality"], followup["spectroscopy"], sample, config)
    if action == "line_scan":
        tolerance = config["spectroscopy"]["consistent_if_shift_below_eV"]
        if ends_match_reference(followup["scan_shifts"], tolerance):
            return "Consistent", "line_scan_match"
        return "Inconclusive", "right_shift"
    return None


def orchestrator_agent(case, config=None, use_followups=False, measurement=None):
    """Run Quality, Spectroscopy and Sample on one case, apply the rules, and return the label.

    use_followups=True and a measurement function (Step 4's measurement_agent) let an Inconclusive first
    label be revisited with new evidence. measurement(case, trigger, config) must return a dict with
    'action' ('remeasure', 'line_scan' or 'none') and the evidence for that action.
    """
    config = config or load_config()
    verdicts = {
        "quality": quality_agent(case, config),
        "spectroscopy": spectroscopy_agent(case, config),
        "sample": sample_agent(case, config),
    }
    first_label, first_rule = apply_rules(verdicts["quality"], verdicts["spectroscopy"], verdicts["sample"], config)
    reasons = [v["reason"] for v in verdicts.values()] + [RULES[first_rule][1]]
    label, rule, followup = first_label, first_rule, None

    if first_label == "Inconclusive" and use_followups and measurement is not None:
        followup = measurement(case, first_rule, config)
        reasons.append(followup.get("reason", ""))
        judged = judge_followup(followup, verdicts["sample"], config)
        if judged is not None:
            label, rule = judged
            reasons.append(f"After follow-up: {label} ({rule}).")

    return {
        "agent": "orchestrator",
        "label": label,
        "rule": rule,
        "first_label": first_label,
        "first_rule": first_rule,
        "verdicts": verdicts,
        "followup": followup,
        "reasons": reasons,
        "reason": RULES[rule][1] if rule in RULES else "A line-scan end matches the reference: pristine graphene.",
    }
