"""Matplotlib figures for the Streamlit demo.

Each function builds and returns a new matplotlib Figure. Nothing here changes global state:
figures are made with `Figure(...)` (not pyplot), and the style is applied only while drawing.
The app shows a figure with st.pyplot(fig) or turns it into an image with cards.fig_to_data_uri(fig).

No function decides a label. Threshold values always come in through the `thresholds` dict.
"""

import math

import matplotlib

matplotlib.use("Agg")
import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.ticker import MultipleLocator

from app_ui.theme import CARD_BG, DASHED, LABEL_COLOURS, MUTED_TEXT, PRIMARY, REF_GREY, SPOT_BLUE

MINUS = "−"  # a true minus sign, wider and easier to read than "-"

# Style used while drawing every figure in this file (same as theme.mpl_style, but local).
STYLE = {
    "font.size": 14,
    "axes.labelsize": 14,
    "xtick.labelsize": 14,
    "ytick.labelsize": 14,
    "legend.fontsize": 14,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": False,
    "axes.edgecolor": MUTED_TEXT,
    "axes.labelcolor": PRIMARY,
    "xtick.color": MUTED_TEXT,
    "ytick.color": MUTED_TEXT,
    "font.family": "sans-serif",
}

# Smaller tick text for the little figures inside cards (spec allows 12-14 there).
MINI_TICK = 14


def _is_missing(x):
    """True when a number is missing: None or NaN."""
    return x is None or (isinstance(x, float) and math.isnan(x))


def format_shift_eV(shift_eV, mark_right=True):
    """Turn a shift in eV into display text.

    Left (negative) shifts get a true minus sign: -0.112 -> "−0.11 eV".
    Right (positive) shifts get a plus sign and, if mark_right, a note: "+0.05 eV (moved right)".
    A shift that rounds to zero reads "0.00 eV". A missing shift reads "not measured".
    """
    if _is_missing(shift_eV):
        return "not measured"
    if round(abs(shift_eV), 2) == 0:
        return "0.00 eV"
    if shift_eV < 0:
        return f"{MINUS}{abs(shift_eV):.2f} eV"
    text = f"+{shift_eV:.2f} eV"
    return text + " (moved right)" if mark_right else text


def spot_plot(V, spot, reference):
    """Screen 1 plot: this spot (blue) on top of the clean reference (grey), evidence only.

    Follows spec 1.3: view 3.0 to 6.5 V (data is not cut), ticks at 4, 5, 6 with minor ticks
    every 0.5, no y tick labels, legend upper right without frame, no annotations.
    """
    with matplotlib.rc_context(STYLE):
        fig = Figure(figsize=(11, 3.8), dpi=110)
        ax = fig.add_subplot(1, 1, 1)
        ax.plot(V, reference, color=REF_GREY, linewidth=2, label="Reference")
        ax.plot(V, spot, color=SPOT_BLUE, linewidth=2, label="This spot")
        ax.set_xlim(3.0, 6.5)
        ax.xaxis.set_major_locator(MultipleLocator(1.0))
        ax.xaxis.set_minor_locator(MultipleLocator(0.5))
        ax.set_xticks([4.0, 5.0, 6.0])
        ax.set_xticklabels(["4.0", "5.0", "6.0"])
        ax.set_yticks([])
        ax.set_xlabel("Needle voltage (V)")
        ax.set_ylabel("Signal")
        ax.legend(loc="upper right", frameon=False)
        fig.tight_layout()
    return fig


def _mini_axes(fig):
    """Make one small axes with light styling for figures inside cards."""
    ax = fig.add_subplot(1, 1, 1)
    ax.set_facecolor("none")
    ax.tick_params(labelsize=MINI_TICK, length=3)
    ax.spines["left"].set_visible(False)
    ax.set_yticks([])
    return ax


def spectro_mini(V, spot, reference, ref_peak_V, spot_peak_V):
    """Small card figure: the two curves zoomed on the second resonance (the peak the agent measured).

    The window is ref_peak_V plus or minus 0.5 V; without a reference peak it falls back to 4.6-6.3 V.
    Thin vertical marks show where each peak was found (when known).
    """
    V = np.asarray(V, dtype=float)
    spot = np.asarray(spot, dtype=float)
    reference = np.asarray(reference, dtype=float)
    if _is_missing(ref_peak_V):
        lo, hi = 4.6, 6.3
    else:
        lo, hi = ref_peak_V - 0.5, ref_peak_V + 0.5
    inside = (V >= lo) & (V <= hi)

    with matplotlib.rc_context(STYLE):
        fig = Figure(figsize=(4.4, 1.55), dpi=150)
        fig.patch.set_alpha(0)
        ax = _mini_axes(fig)
        ax.plot(V[inside], reference[inside], color=REF_GREY, linewidth=1.8)
        ax.plot(V[inside], spot[inside], color=SPOT_BLUE, linewidth=1.8)
        if not _is_missing(ref_peak_V):
            ax.axvline(ref_peak_V, color=REF_GREY, linewidth=1, linestyle=":", alpha=0.9)
        if not _is_missing(spot_peak_V):
            ax.axvline(spot_peak_V, color=SPOT_BLUE, linewidth=1, linestyle=":", alpha=0.9)
        ax.set_xlim(lo, hi)
        ax.xaxis.set_major_locator(MultipleLocator(0.5))
        ax.set_xlabel("Needle voltage (V)", fontsize=MINI_TICK)
        fig.tight_layout(pad=0.3)
    return fig


def xps_mini(xps_E, xps_I, n1s_eV):
    """Small card figure: the XPS curve (blue) with a dashed line at the N 1s position.

    The label next to the line is built from n1s_eV, for example "398.4 eV".
    """
    with matplotlib.rc_context(STYLE):
        fig = Figure(figsize=(4.4, 1.55), dpi=150)
        fig.patch.set_alpha(0)
        ax = _mini_axes(fig)
        if xps_E is not None and xps_I is not None and len(xps_E) > 0:
            ax.plot(xps_E, xps_I, color=SPOT_BLUE, linewidth=1.8)
        ax.axvline(n1s_eV, color=PRIMARY, linewidth=1.2, linestyle="--")
        # label just right of the dashed line (offset in points, so it works for any energy range)
        ax.annotate(f"{n1s_eV:g} eV", xy=(n1s_eV, 0.97), xycoords=ax.get_xaxis_transform(),
                    xytext=(5, 0), textcoords="offset points",
                    ha="left", va="top", fontsize=MINI_TICK, color=PRIMARY,
                bbox=dict(facecolor=CARD_BG, edgecolor="none", alpha=0.85, pad=1.5))
        ax.set_xlabel("Binding energy (eV)", fontsize=MINI_TICK)
        fig.tight_layout(pad=0.3)
    return fig


def line_scan_mini(position_nm, shift_eV, thresholds):
    """Small card figure: shift against position along the line scan.

    Light dashed lines mark plus and minus consistent_below_eV. Missing points (NaN) leave gaps.
    """
    pos = np.asarray(position_nm, dtype=float)
    shifts = np.asarray(shift_eV, dtype=float)
    band = float(thresholds["consistent_below_eV"])

    with matplotlib.rc_context(STYLE):
        fig = Figure(figsize=(4.4, 1.5), dpi=150)
        fig.patch.set_alpha(0)
        ax = fig.add_subplot(1, 1, 1)
        ax.set_facecolor("none")
        ax.tick_params(labelsize=MINI_TICK, length=3)
        for y in (band, -band):
            ax.axhline(y, color=DASHED, linewidth=1, linestyle="--")
        ax.axhline(0, color=REF_GREY, linewidth=0.8)
        ax.plot(pos, shifts, color=SPOT_BLUE, linewidth=1.6, marker="o", markersize=3.5)
        finite = shifts[np.isfinite(shifts)]
        top = max(band * 1.6, float(np.max(np.abs(finite))) * 1.15 if finite.size else 0.0)
        ax.set_ylim(-top, top)
        ax.set_xlabel("Position (nm)", fontsize=MINI_TICK)
        ax.set_ylabel("Shift (eV)", fontsize=MINI_TICK)
        fig.tight_layout(pad=0.3)
    return fig


def ruler_marker(shift_eV, thresholds, max_eV=0.20):
    """Work out where the ruler marker goes and what its label says (spec 2.3).

    Returns (x_position, label_text), where x is the LEFT shift in eV on a 0..max_eV ruler:
    - missing shift -> (None, "Shift not measured")
    - right (positive) shift -> pinned at 0, label "+0.05 eV (moved right)"
    - left shift above max_eV -> pinned at max_eV, label "› −0.23 eV"
    - otherwise -> at the left shift, label "−0.11 eV"
    thresholds is accepted so all ruler functions share one signature; it is not needed here.
    """
    if _is_missing(shift_eV):
        return None, "Shift not measured"
    if shift_eV > 0:
        return 0.0, format_shift_eV(shift_eV, mark_right=True)
    left = -float(shift_eV)
    if left > max_eV:
        return float(max_eV), "› " + format_shift_eV(shift_eV)
    return left, format_shift_eV(shift_eV)


def _zones(thresholds, max_eV):
    """List the three ruler zones as (name, start, end, label text) from the thresholds."""
    c = float(thresholds["consistent_below_eV"])
    d = float(thresholds["distinct_at_least_eV"])
    return [
        ("Consistent", 0.0, c, "Consistent"),
        ("Inconclusive", c, d, "Grey"),
        ("Distinct", d, max_eV, "Distinct zone"),
    ]


def shift_ruler(shift_eV, thresholds, progress=1.0, lit=True, max_eV=0.20):
    """Full-width ruler of the left shift (0 to max_eV) with coloured zones and a marker.

    Zone edges come from thresholds (consistent_below_eV, distinct_at_least_eV).
    progress (0 to 1) places the marker part of the way there, so the app can animate a slide.
    lit=False draws the zones greyed out with no marker (before the reveal, or after Reset).
    Each zone rectangle has gid "zone_<Label>" so tests can find it.
    """
    progress = min(max(float(progress), 0.0), 1.0)
    bar_bottom, bar_top = 0.0, 0.75

    with matplotlib.rc_context(STYLE):
        fig = Figure(figsize=(11, 1.25), dpi=110)
        ax = fig.add_axes([0.02, 0.02, 0.96, 0.96])
        ax.set_axis_off()
        ax.set_xlim(-0.006, max_eV + 0.006)
        ax.set_ylim(-0.75, 1.75)

        for name, start, end, text in _zones(thresholds, max_eV):
            colours = LABEL_COLOURS[name] if lit else LABEL_COLOURS["Waiting"]
            bg = colours["bg"] if lit else CARD_BG
            ax.add_patch(Rectangle((start, bar_bottom), end - start, bar_top - bar_bottom,
                                   facecolor=bg, edgecolor="white", linewidth=1.5,
                                   gid=f"zone_{name}"))
            # a thin strong stripe along the bottom of each zone
            ax.add_patch(Rectangle((start, bar_bottom), end - start, 0.1,
                                   facecolor=colours["fill"] if lit else DASHED,
                                   edgecolor="white", linewidth=1.5))
            ax.text((start + end) / 2, (bar_bottom + 0.1 + bar_top) / 2, text,
                    ha="center", va="center", fontsize=14,
                    color=colours["text"] if lit else MUTED_TEXT,
                    fontweight="normal")

        # tick labels under the bar: "0", "0.04", "0.06 eV"
        c = float(thresholds["consistent_below_eV"])
        d = float(thresholds["distinct_at_least_eV"])
        for x, text in ((0.0, "0"), (c, f"{c:g}"), (d, f"{d:g} eV")):
            ax.plot([x, x], [bar_bottom - 0.08, bar_bottom], color=MUTED_TEXT, linewidth=1)
            ax.text(x, bar_bottom - 0.14, text, ha="center", va="top", fontsize=14, color=MUTED_TEXT)

        if lit:
            x, label = ruler_marker(shift_eV, thresholds, max_eV)
            if x is None:
                ax.text(0.0, bar_top + 0.2, label, ha="left", va="bottom", fontsize=14, color=MUTED_TEXT)
            else:
                xm = progress * x
                ax.plot([xm, xm], [bar_bottom - 0.05, bar_top + 0.05], color=PRIMARY, linewidth=2.5,
                        solid_capstyle="round")
                ax.plot([xm], [bar_top + 0.2], marker="v", markersize=11, color=PRIMARY)
                # keep the label inside the figure near the ends
                ha = "left" if xm < 0.02 else ("right" if xm > max_eV - 0.02 else "center")
                ax.text(xm, bar_top + 0.42, label, ha=ha, va="bottom", fontsize=14,
                        color=PRIMARY, fontweight="bold")
    return fig
