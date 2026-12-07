"""Tests for the demo's HTML pieces (app_ui/cards.py): card text, banner colours, copy rules.

Uses a hand-made result dict, so no agent or data file is needed.
"""
import re

import numpy as np
import pytest

from app_ui import cards
from app_ui.theme import LABEL_COLOURS

TH = dict(min_snr=5.0, min_snr_after_remeasure=4.7, consistent_below_eV=0.04, distinct_at_least_eV=0.06,
          strong_left_shift_eV=0.08, n1s_eV=398.4, remeasure_budget=2, line_scan_points=13,
          line_scan_step_nm=0.25)
MINUS = "−"


def make_result(shift=-0.11, width=0.88, snr=14.2, passed=True, n_present=True, used=False,
                label="Distinct", rule="distinct"):
    """Build a fake result dict in the adapter's format, with Gaussian curves."""
    V = np.round(np.arange(2.60, 6.9001, 0.01), 2)
    ref = np.exp(-0.5 * ((V - 5.4) / 0.12) ** 2)
    spot = np.exp(-0.5 * ((V - 5.4 - (shift or 0)) / 0.11) ** 2)
    E = np.linspace(390, 410, 200)
    pos = np.arange(13) * 0.25
    scan = np.linspace(-0.05, 0.02, 13)
    scan[2] = np.nan
    return {
        "split": "exam", "case_id": "exam_0031", "case_type": "patch_edge_right",
        "V": V, "spot": spot, "reference": ref, "xps_E": E, "xps_I": 1 + np.exp(-0.5 * ((E - 398.4) / 0.8) ** 2),
        "quality": {"snr": snr, "min_snr": 5.0, "passed": passed, "reason": "Fine."},
        "spectroscopy": {"shift_eV": shift, "width_ratio": width, "fit_ok": shift is not None, "odd_shape": False,
                         "ref_peak_V": 5.4 if shift is not None else None,
                         "spot_peak_V": 5.4 + shift if shift is not None else None, "reason": "Fine."},
        "sample": {"n_present": n_present, "score": 6.0, "reason": "Fine."},
        "measurement": {
            "used": used, "action": "line_scan" if used else "none",
            "remeasures": [{"shift_eV": -0.05}, {"shift_eV": -0.06}] if used else [],
            "averaged": {"snr": 4.9, "shift_eV": -0.055} if used else None,
            "line_scan": {"position_nm": pos, "shift_eV": scan} if used else None,
            "reason": "Fine.",
        },
        "orchestrator": {"label": label, "rule": rule, "reason": "Peak moved left, got narrower, and the sample "
                         "contains nitrogen.", "first_label": label, "first_rule": rule, "confidence": 0.8,
                         "reasons": []},
    }


def visible_text(html):
    """Strip tags and inline images, leaving only the words a person would read."""
    html = re.sub(r'src="data:[^"]*"', "", html)
    return re.sub(r"<[^>]+>", " ", html)


def all_html():
    """Every HTML piece the module can make, for the copy-rule checks."""
    good = make_result()
    bad = make_result(shift=0.05, snr=3.0, passed=False, n_present=False, used=True,
                      label="Inconclusive", rule="quality_fail")
    none = make_result(shift=None, width=None, snr=None, passed=False, n_present=None)
    out = []
    for r in (good, bad, none):
        out += [cards.quality_card(r, TH), cards.spectroscopy_card(r, TH), cards.sample_card(r, TH),
                cards.measurement_card(r, TH, dim=True)]
    out += [cards.verdict_banner(None, ""), cards.verdict_banner("Consistent", "Shift under 0.04 eV."),
            cards.result_line("Distinct", "Distinct"), cards.result_line("Consistent", "Distinct"),
            cards.header_html("Agents at work", ["Patch edge · exam_0031", "Screen 2 of 2"]),
            cards.progress_html(0.4)]
    return out


def test_quality_pass_and_fail():
    html = cards.quality_card(make_result(), TH)
    assert "SNR 14.2" in html and "Pass, above the bar at 5" in html
    assert LABEL_COLOURS["Consistent"]["fill"] in html
    html = cards.quality_card(make_result(snr=3.0, passed=False), TH)
    assert "Fail, below the bar at 5" in html and LABEL_COLOURS["Fail"]["fill"] in html
    assert "width:15.0%" in html                    # 3 / 20
    assert "left:calc(25.0% - 1px)" in html         # tick at 5 / 20
    assert "width:100.0%" in cards.quality_card(make_result(snr=40.0), TH)  # clamped


def test_spectroscopy_minus_sign_and_right_shift():
    html = cards.spectroscopy_card(make_result(), TH)
    assert f"Shift {MINUS}0.11 eV, width 0.88" in html
    assert "data:image/png;base64," in html
    assert cards.shift_text(0.05, 1.02) == "Shift +0.05 eV (moved right), width 1.02"
    assert cards.shift_text(None, None) == "Shift not measured"
    assert "Shift not measured" in cards.spectroscopy_card(make_result(shift=None, width=None), TH)


def test_sample_states():
    assert "Nitrogen present in sample" in cards.sample_card(make_result(), TH)
    assert "Nitrogen not found in sample" in cards.sample_card(make_result(n_present=False), TH)
    assert "XPS could not be read" in cards.sample_card(make_result(n_present=None), TH)


def test_measurement_not_needed_vs_used():
    html = cards.measurement_card(make_result(), TH)
    assert "Not needed" in html and "dashed" in html
    assert "0 of 2 re-measures used. Runs only if Inconclusive." in html
    html = cards.measurement_card(make_result(used=True), TH)
    assert "Follow-up used" in html and "dashed" not in html
    assert f"Re-measure 1 of 2: shift {MINUS}0.05 eV" in html
    assert f"Re-measure 2 of 2: shift {MINUS}0.06 eV" in html
    assert "Line scan: 13 points, 0.25 nm apart" in html
    assert "data:image/png;base64," in html


def test_dim_class():
    assert 'class="agent-card dim"' in cards.quality_card(make_result(), TH, dim=True)
    assert "dim" not in cards.quality_card(make_result(), TH, dim=False).split(">")[0]


@pytest.mark.parametrize("label", ["Consistent", "Distinct", "Inconclusive"])
def test_banner_colours(label):
    html = cards.verdict_banner(label, "Some reason.")
    c = LABEL_COLOURS[label]
    assert c["bg"] in html and c["text"] in html and c["fill"] in html
    assert f">{label}<" in html and "Some reason." in html


def test_banner_waiting_and_quality_fail_reason():
    html = cards.verdict_banner(None, "ignored")
    assert "Waiting for agents" in html and "—" in html and LABEL_COLOURS["Waiting"]["bg"] in html
    orch = make_result(label="Inconclusive", rule="quality_fail")["orchestrator"]
    assert cards.banner_reason(orch) == "Signal-to-noise is below the bar."
    assert cards.banner_reason(make_result()["orchestrator"]).startswith("Peak moved left")


def test_result_line_badges():
    ok = cards.result_line("Distinct", "Distinct")
    assert "Key says" in ok and "Distinct" in ok and ">Correct<" in ok
    assert LABEL_COLOURS["Consistent"]["bg"] in ok
    bad = cards.result_line("Consistent", "Distinct")
    assert ">Not correct<" in bad and LABEL_COLOURS["Fail"]["bg"] in bad


def test_header_and_progress():
    html = cards.header_html("Agents at work", ["Patch edge · exam_0031", "Screen 2 of 2"])
    assert "Agents at work" in html and "Screen 2 of 2" in html and "app-title" in html
    assert "width:40%" in cards.progress_html(0.4)
    assert "width:100%" in cards.progress_html(2.0)


def test_copy_rules():
    for html in all_html():
        text = visible_text(html).lower()
        assert "!" not in text
        assert "please" not in text and "successfully" not in text and "wrong" not in text


def test_no_indented_lines_for_markdown():
    """Streamlit reads HTML as Markdown first; an indented line would become a code block."""
    for html in all_html():
        assert "\n" not in html


def test_averaged_quality_line_only_after_remeasures():
    """The Quality card explains the averaged SNR after re-measures, and says nothing when none were spent."""
    from app_ui.adapter import load_thresholds, run_spot
    from app_ui.cards import averaged_quality_line, quality_card
    th = load_thresholds()
    used = run_spot("exam", "E0010")          # fails quality first, decided after re-measures
    assert used["measurement"]["averaged"] is not None
    line = averaged_quality_line(used, th)
    assert "After re-measures: SNR" in line and f"{th['min_snr_after_remeasure']:g}" in line
    assert "After re-measures" in quality_card(used, th)
    assert averaged_quality_line(run_spot("exam", "E0001"), th) == ""
