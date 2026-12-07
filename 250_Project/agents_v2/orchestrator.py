"""v2 Orchestrator: runs the v1 Orchestrator with the v2 Measurement agent, then applies change 3.

change 3 (hypothesis, switch v2.broad_left_shift_ratio_at_least):
    v1's strong-left-shift rule calls a spot Distinct when the peak moved far left and the sample contains
    nitrogen, whatever the width. But a nitrogen site makes the resonance NARROWER. A peak that moved left
    and got clearly BROADER more likely holds two overlapping peaks (for example a spot on the edge of a doped
    patch, half pristine and half doped). Change 3 turns such a Distinct call into Inconclusive (rule broad_left).
"""
from agents.orchestrator.orchestrator import agent_strengths, confidence_score, orchestrator_agent
from agents_v2.measurement import measurement_agent_v2, v2_settings

BROAD_LEFT_REASON = ("The peak moved far left and nitrogen is present, but the peak got clearly BROADER: "
                     "maybe two overlapping peaks (a patch edge), not one nitrogen site.")


def is_broad_left(rule, width_ratio, bar):
    """True when change 3 should overrule a call: the rule is distinct_strong, the bar is set (not None)
    and the width ratio is at least the bar."""
    return bar is not None and rule == "distinct_strong" and width_ratio is not None and width_ratio >= bar


def apply_broad_left(out, config):
    """Change 3 on a finished v1-style result (changed in place and returned).

    The first call and the final call are checked separately, each with the width ratio it was decided on
    (the averaged spectrum's after a re-measure). An overruled call becomes Inconclusive, rule broad_left,
    with a confidence worked out like v1's not_narrow rule (also "moved left, nitrogen, wrong width").
    """
    bar = v2_settings(config).get("broad_left_shift_ratio_at_least")
    if bar is None:
        return out
    v = out["verdicts"]
    first_ratio = v["spectroscopy"]["width_ratio"]
    if is_broad_left(out["first_rule"], first_ratio, bar):
        out["first_label"], out["first_rule"] = "Inconclusive", "broad_left"
    followup = out["followup"] or {}
    spectro = followup["spectroscopy"] if followup.get("action") == "remeasure" else v["spectroscopy"]
    quality = followup["quality"] if followup.get("action") == "remeasure" else v["quality"]
    if is_broad_left(out["rule"], spectro["width_ratio"], bar):
        strengths = agent_strengths("not_narrow", quality, spectro, v["sample"], config)
        out["label"], out["rule"] = "Inconclusive", "broad_left"
        out["confidence"] = confidence_score("not_narrow", strengths, config)
        out["confidence_parts"] = {n: round(strengths[n], 3) for n in ("quality", "spectroscopy", "sample")}
        out["reasons"].append(f"v2 change 3: Inconclusive. {BROAD_LEFT_REASON}")
        out["reason"] = f"Inconclusive (confidence {out['confidence']:.2f}): {BROAD_LEFT_REASON}"
    return out


def orchestrator_agent_v2(case, config, use_followups=True):
    """Run the v1 Orchestrator (with the v2 Measurement agent when follow-ups are on), then change 3."""
    out = orchestrator_agent(case, config, use_followups=use_followups,
                             measurement=measurement_agent_v2 if use_followups else None)
    out["version"] = "v2"
    return apply_broad_left(out, config)
