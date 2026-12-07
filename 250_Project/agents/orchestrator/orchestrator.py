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
    "distinct_strong": ("Distinct",  "Peak moved far left (a big shift) and the sample contains nitrogen."),
    "right_shift":  ("Inconclusive", "The peak moved RIGHT, which nitrogen does not do (maybe an island edge)."),
    "grey_zone":    ("Inconclusive", "The peak moved left, but too little to be sure (grey zone)."),
    "no_nitrogen":  ("Inconclusive", "The peak moved left, but XPS found no nitrogen in the sample."),
    "not_narrow":   ("Inconclusive", "The peak moved left and nitrogen is present, but the peak is not narrower."),
    # The two below are only reached after a follow-up.
    "still_uncertain": ("Inconclusive", "Even after repeats, the shift's error bar still crosses a decision line."),
    "line_scan_match": ("Consistent",   "One end of the line scan matches the reference: pristine graphene "
                                        "next to an island edge."),
}

# Which agents' evidence matters for each rule (used to weigh them into a confidence score).
RELEVANT = {
    "quality_fail": ("quality",), "fit_fail": ("quality",), "odd_shape": ("quality",),
    "consistent": ("quality", "spectroscopy"), "right_shift": ("quality", "spectroscopy"),
    "grey_zone": ("quality", "spectroscopy"), "still_uncertain": ("quality", "spectroscopy"),
    "line_scan_match": ("spectroscopy",),
    "distinct": ("quality", "spectroscopy", "sample"), "distinct_strong": ("quality", "spectroscopy", "sample"),
    "no_nitrogen": ("quality", "spectroscopy", "sample"),
    "not_narrow": ("quality", "spectroscopy", "sample"),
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
      distinct_strong                      - nitrogen True and shift at or beyond -strong_left_shift_eV (width ignored)
      not_narrow                           - moved left far enough, nitrogen True, width ratio not below the bar
    """
    s = config["spectroscopy"]
    consistent_below = s["consistent_if_shift_below_eV"]       # 0.04
    distinct_at_least = s["distinct_if_left_shift_at_least_eV"]  # 0.06
    narrow_below = s["narrow_peak_width_ratio_below"]          # 0.95
    strong = s.get("strong_left_shift_eV")                     # missing from the config = rule switched off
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
    # 4. A big left shift with nitrogen is enough on its own: width is unreliable (averaging widens peaks).
    elif strong is not None and shift <= -strong:
        name = "distinct_strong"
    elif ratio >= narrow_below:
        name = "not_narrow"
    else:
        name = "distinct"
    return RULES[name][0], name


def clip01(x):
    """Squeeze a number into the range 0 to 1."""
    return max(0.0, min(1.0, float(x)))


def error_bar(followup, config):
    """Half-width of the shift's error bar after re-measuring: the standard error of the readings, but never
    smaller than the tool's resolution (min_shift_error_eV, half the 0.01 V grid step)."""
    floor = config["measurement"]["min_shift_error_eV"]
    error = followup.get("shift_error_eV")
    return config["measurement"]["error_bar_z"] * max(error or 0.0, floor)


def error_bar_clears_line(rule, shift, bar, config):
    """True when the whole error bar (shift +/- bar) sits on the same side of the line that decided `rule`.

    Consistent needs |shift| + bar below consistent_if_shift_below_eV.
    Distinct needs shift + bar at or below -distinct_if_left_shift_at_least_eV.
    Inconclusive rules need no check: they already say "not sure".
    """
    s = config["spectroscopy"]
    if rule == "consistent":
        return abs(shift) + bar < s["consistent_if_shift_below_eV"]
    if rule in ("distinct", "distinct_strong"):
        return shift + bar <= -s["distinct_if_left_shift_at_least_eV"]
    return True


def ends_match_reference(scan_shifts, tolerance):
    """True when either END of the line scan has a shift smaller than tolerance (in size).

    The idea: near an island edge the peak is pushed right, but walking away from the edge it comes back
    to where the reference has it. A missing end shift (None) does not count as a match.
    """
    ends = [x for x in (scan_shifts[0], scan_shifts[-1]) if x is not None] if scan_shifts else []
    return any(abs(x) < tolerance for x in ends)


def judge_followup(followup, sample, config):
    """Turn the Measurement agent's new evidence into (label, rule_name), or None if it brought nothing.

    remeasure: the same rules again, on the Quality and Spectroscopy verdicts of the averaged spectrum. A
               Consistent or Distinct call stands only if the shift's whole error bar clears the line
               (repeats tighten the estimate; if the bar still crosses the line, stay Inconclusive).
    line_scan: Consistent when an end of the scan matches the reference, otherwise it stays right_shift.
    """
    action = followup.get("action")
    if action == "remeasure":
        label, rule = apply_rules(followup["quality"], followup["spectroscopy"], sample, config)
        shift = followup["spectroscopy"].get("shift_eV")
        if label != "Inconclusive" and not error_bar_clears_line(rule, shift, error_bar(followup, config), config):
            return RULES["still_uncertain"][0], "still_uncertain"
        return label, rule
    if action == "line_scan":
        tolerance = config["spectroscopy"]["consistent_if_shift_below_eV"]
        if ends_match_reference(followup["scan_shifts"], tolerance):
            return RULES["line_scan_match"][0], "line_scan_match"
        return RULES["right_shift"][0], "right_shift"
    return None


def nearest_shift_line(shift, config):
    """Distance (eV) from the shift to the closest line that would change the answer: -0.06, -0.04 or +0.04."""
    s = config["spectroscopy"]
    lines = (-s["distinct_if_left_shift_at_least_eV"], -s["consistent_if_shift_below_eV"],
             s["consistent_if_shift_below_eV"])
    return min(abs(shift - x) for x in lines)


def agent_strengths(rule, quality, spectro, sample, config, shift_error=None, scan_shifts=None):
    """How firmly each agent's evidence supports the label, from 0 (on a decision line) to 1 (far from it).

    quality:      how far the SNR is from min_snr, as a fraction of min_snr.
    spectroscopy: how far the shift is from the nearest decision line, in units of its uncertainty
                  (uncertainty_eV for one reading, the tighter error bar after re-measures). For rules that
                  use the width, also how far the width ratio is from its line; the weaker of the two counts.
    sample:       how far the nitrogen score is from its threshold, as a fraction of the threshold.
    """
    s, o = config["spectroscopy"], config["orchestrator"]
    uncertainty = shift_error if shift_error else s["uncertainty_eV"]
    out = {}
    snr = quality.get("snr")
    min_snr = quality.get("min_snr") or config["quality"]["min_snr"]   # the bar this verdict was judged against
    out["quality"] = clip01(abs(snr - min_snr) / min_snr) if snr is not None else 0.0

    shift, ratio = spectro.get("shift_eV"), spectro.get("width_ratio")
    if rule == "line_scan_match" and scan_shifts:
        best_end = min(abs(x) for x in (scan_shifts[0], scan_shifts[-1]) if x is not None)
        out["spectroscopy"] = clip01((s["consistent_if_shift_below_eV"] - best_end) / s["uncertainty_eV"])
    elif shift is None:
        out["spectroscopy"] = 0.0
    else:
        strength = clip01(nearest_shift_line(shift, config) / uncertainty)
        if rule in ("distinct", "not_narrow") and ratio is not None:
            width = clip01(abs(ratio - s["narrow_peak_width_ratio_below"]) / o["width_ratio_uncertainty"])
            strength = min(strength, width)
        out["spectroscopy"] = strength

    score, threshold = sample.get("score"), config["sample"]["peak_over_noise_sigma"]
    out["sample"] = clip01(abs(score - threshold) / threshold) if score is not None else 0.0
    return out


def confidence_score(rule, strengths, config):
    """Weigh the agents that matter for this rule into one number from 0 to 1.

    Weights come from config (orchestrator.confidence_weights) and are rescaled over the relevant agents only,
    so for instance XPS does not count when the peak did not move.
    """
    weights = config["orchestrator"]["confidence_weights"]
    names = RELEVANT[rule]
    total = sum(weights[n] for n in names)
    return round(sum(weights[n] * strengths[n] for n in names) / total, 3)


def agent_votes(quality, spectro, sample, config):
    """One plain line per agent saying what its evidence points to."""
    s = config["spectroscopy"]
    if quality.get("passed"):
        q = f"trusted (SNR {quality['snr']:.1f})"
    else:
        q = "not trusted" + (f" (SNR {quality['snr']:.1f})" if quality.get("snr") is not None else "")
    shift = spectro.get("shift_eV")
    if shift is None:
        sp = "no peak measured"
    elif abs(shift) < s["consistent_if_shift_below_eV"]:
        sp = f"pristine-like (shift {shift:+.3f} eV)"
    elif shift > 0:
        sp = f"moved right (shift {shift:+.3f} eV)"
    elif shift > -s["distinct_if_left_shift_at_least_eV"]:
        sp = f"grey zone (shift {shift:+.3f} eV)"
    else:
        sp = f"nitrogen-like (shift {shift:+.3f} eV, width ratio {spectro['width_ratio']:.2f})"
    n = {True: "nitrogen present", False: "no nitrogen", None: "unknown"}[sample.get("nitrogen_present")]
    return {"quality": q, "spectroscopy": sp, "sample": n}


def orchestrator_agent(case, config=None, use_followups=False, measurement=None):
    """Run Quality, Spectroscopy and Sample on one case, weigh their evidence, and return the label.

    Returns the label, the rule that decided it, each agent's vote, a confidence score (0-1) with each agent's
    part, and a reasons list. use_followups=True plus a measurement function (Step 4's measurement_agent) lets an
    Inconclusive first label be revisited. measurement(case, trigger, config) returns a dict with 'action'
    ('remeasure', 'line_scan' or 'none') and the evidence for that action.
    """
    config = config or load_config()
    verdicts = {
        "quality": quality_agent(case, config),
        "spectroscopy": spectroscopy_agent(case, config),
        "sample": sample_agent(case, config),
    }
    q, sp, smp = verdicts["quality"], verdicts["spectroscopy"], verdicts["sample"]
    first_label, first_rule = apply_rules(q, sp, smp, config)
    first_strengths = agent_strengths(first_rule, q, sp, smp, config)
    first_confidence = confidence_score(first_rule, first_strengths, config)
    votes = agent_votes(q, sp, smp, config)
    reasons = [f"{name}: {votes[name]}. {v['reason']}" for name, v in verdicts.items()]
    reasons.append(f"First call: {first_label} (confidence {first_confidence:.2f}). {RULES[first_rule][1]}")
    label, rule, strengths, confidence, followup = first_label, first_rule, first_strengths, first_confidence, None

    if first_label == "Inconclusive" and use_followups and measurement is not None:
        followup = measurement(case, first_rule, config)
        reasons.append("measurement: " + followup.get("reason", ""))
        judged = judge_followup(followup, smp, config)
        if judged is not None:
            label, rule = judged
            if followup["action"] == "remeasure":
                strengths = agent_strengths(rule, followup["quality"], followup["spectroscopy"], smp, config,
                                            shift_error=error_bar(followup, config))
            else:
                strengths = agent_strengths(rule, q, sp, smp, config, scan_shifts=followup["scan_shifts"])
            confidence = confidence_score(rule, strengths, config)
            reasons.append(f"After follow-up: {label} (confidence {confidence:.2f}). {RULES[rule][1]}")

    return {
        "agent": "orchestrator",
        "label": label,
        "rule": rule,
        "confidence": confidence,
        "confidence_parts": {n: round(strengths[n], 3) for n in RELEVANT[rule]},
        "votes": votes,
        "first_label": first_label,
        "first_rule": first_rule,
        "first_confidence": first_confidence,
        "verdicts": verdicts,
        "followup": followup,
        "reasons": reasons,
        "reason": f"{label} (confidence {confidence:.2f}): {RULES[rule][1]}",
    }


