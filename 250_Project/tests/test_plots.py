"""Tests for the demo's matplotlib figures (app_ui/plots.py) and theme (app_ui/theme.py).

Uses hand-made Gaussian curves, so no agent or data file is needed.
"""

import numpy as np
import pytest
from matplotlib.figure import Figure

from app_ui import plots, theme

TH = dict(min_snr=5.0, min_snr_after_remeasure=4.7, consistent_below_eV=0.04, distinct_at_least_eV=0.06,
          strong_left_shift_eV=0.08, n1s_eV=398.4, remeasure_budget=2, line_scan_points=13,
          line_scan_step_nm=0.25)
V = np.round(np.arange(2.60, 6.9001, 0.01), 2)


def gauss(x, centre, width, height=1.0):
    """A bell-shaped peak, used to fake a spectrum."""
    return height * np.exp(-0.5 * ((x - centre) / width) ** 2)


REF = gauss(V, 4.1, 0.15) + gauss(V, 5.4, 0.12, 0.8)
SPOT = gauss(V, 4.0, 0.15) + gauss(V, 5.29, 0.11, 0.85)


def test_spot_plot_shows_evidence_only():
    fig = plots.spot_plot(V, SPOT, REF)
    assert isinstance(fig, Figure)
    ax = fig.axes[0]
    assert ax.get_xlim() == (3.0, 6.5)
    assert len(ax.texts) == 0 and len(fig.texts) == 0  # no annotations
    assert ax.get_yticks().size == 0            # no y tick labels
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["Reference", "This spot"]
    assert ax.get_legend().get_frame_on() is False
    lines = ax.get_lines()
    assert lines[0].get_color() == theme.REF_GREY and lines[1].get_color() == theme.SPOT_BLUE
    assert not ax.spines["top"].get_visible() and not ax.spines["right"].get_visible()
    assert ax.xaxis.label.get_size() >= 14 and ax.get_xlabel() == "Needle voltage (V)"
    assert len(lines[0].get_xdata()) == len(V)  # data is not cut, only the view


def test_spectro_mini_window_and_fallback():
    fig = plots.spectro_mini(V, SPOT, REF, 5.4, 5.29)
    assert fig.axes[0].get_xlim() == pytest.approx((4.9, 5.9))
    fig = plots.spectro_mini(V, SPOT, REF, None, None)
    assert fig.axes[0].get_xlim() == pytest.approx((4.6, 6.3))


def test_xps_mini_label_from_value():
    E = np.linspace(390, 410, 200)
    fig = plots.xps_mini(E, 1 + gauss(E, 398.4, 0.8), 398.4)
    assert "398.4 eV" in [t.get_text() for t in fig.axes[0].texts]
    assert fig.axes[0].get_xlabel() == "Binding energy (eV)"
    plots.xps_mini(None, None, 398.4)           # missing XPS does not crash


def test_line_scan_mini_handles_nan():
    pos = np.arange(13) * 0.25
    shifts = np.linspace(-0.05, 0.05, 13)
    shifts[4] = np.nan
    fig = plots.line_scan_mini(pos, shifts, TH)
    ax = fig.axes[0]
    assert ax.get_xlabel() == "Position (nm)" and ax.get_ylabel() == "Shift (eV)"
    plots.line_scan_mini(pos, np.full(13, np.nan), TH)  # all missing still draws


@pytest.mark.parametrize("shift, x, label", [
    (-0.11, 0.11, "−0.11 eV"),
    (0.05, 0.0, "+0.05 eV (moved right)"),
    (-0.23, 0.20, "› −0.23 eV"),
    (None, None, "Shift not measured"),
    (float("nan"), None, "Shift not measured"),
])
def test_ruler_marker(shift, x, label):
    got_x, got_label = plots.ruler_marker(shift, TH)
    assert got_label == label
    if x is None:
        assert got_x is None
    else:
        assert got_x == pytest.approx(x)


def test_format_shift_eV():
    assert plots.format_shift_eV(-0.112) == "−0.11 eV"
    assert plots.format_shift_eV(0.05, mark_right=False) == "+0.05 eV"
    assert plots.format_shift_eV(-0.001) == "0.00 eV"
    assert plots.format_shift_eV(None) == "not measured"


def _zone_extents(fig):
    """Read (start, end) of each zone rectangle from the ruler figure, keyed by zone name."""
    out = {}
    for patch in fig.axes[0].patches:
        gid = patch.get_gid()
        if gid and gid.startswith("zone_"):
            out[gid[5:]] = (patch.get_x(), patch.get_x() + patch.get_width())
    return out


def test_shift_ruler_zones_follow_thresholds():
    changed = dict(TH, consistent_below_eV=0.03, distinct_at_least_eV=0.07)
    zones = _zone_extents(plots.shift_ruler(-0.11, changed))
    assert zones["Consistent"] == pytest.approx((0.0, 0.03))
    assert zones["Inconclusive"] == pytest.approx((0.03, 0.07))
    assert zones["Distinct"] == pytest.approx((0.07, 0.20))
    texts = [t.get_text() for t in plots.shift_ruler(-0.11, changed).axes[0].texts]
    assert {"0", "0.03", "0.07 eV", "Consistent", "Grey", "Distinct zone"} <= set(texts)


def test_shift_ruler_marker_progress_and_unlit():
    fig = plots.shift_ruler(-0.10, TH, progress=0.5)
    xs = [line.get_xdata()[0] for line in fig.axes[0].get_lines() if line.get_marker() == "v"]
    assert xs == [pytest.approx(0.05)]
    assert "−0.10 eV" in [t.get_text() for t in fig.axes[0].texts]
    dim = plots.shift_ruler(-0.10, TH, lit=False)
    assert not [line for line in dim.axes[0].get_lines() if line.get_marker() == "v"]
    assert all(t.get_fontsize() >= 14 for t in fig.axes[0].texts)
    plots.shift_ruler(None, TH)                 # missing shift does not crash


def test_theme_style_and_css():
    settings = theme.mpl_style()
    assert settings["font.size"] == 14 and settings["axes.grid"] is False
    assert ".agent-card" in theme.CSS and ".dim" in theme.CSS and "opacity: 0.4" in theme.CSS
    assert "1100px" in theme.CSS
    for name in ("Consistent", "Inconclusive", "Distinct", "Fail", "Waiting"):
        assert set(theme.LABEL_COLOURS[name]) == {"fill", "bg", "text"}
    assert theme.LABEL_COLOURS["Distinct"]["fill"] == "#378ADD"
