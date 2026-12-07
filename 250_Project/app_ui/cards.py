"""HTML pieces for screen 2: agent cards, verdict banner, result line, header and progress bar.

Each function returns one HTML string. The app shows it with st.markdown(html, unsafe_allow_html=True).
Small figures are put inside a card as an inline PNG image (see fig_to_data_uri), so every card is one
piece of HTML and the four cards can share the same height.

HTML is built without leading spaces or blank lines on purpose: Streamlit reads st.markdown text as
Markdown first, and an indented line would turn into a code block.
No function here decides a label; the numbers and labels come from the result dict.
"""

import base64
import html
import io
import math

from app_ui import plots
from app_ui.theme import LABEL_COLOURS, TRACK_GREY

SNR_SCALE_MAX = 20.0  # the Quality bar is full at this SNR (display scale only, spec 2.2)

# Simple line icons (inline SVG), drawn in the current text colour.
_SVG_START = ('<svg class="card-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
              'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">')
ICONS = {
    "activity": _SVG_START + '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    "chart": _SVG_START + '<path d="M3 3v18h18"/><polyline points="7 15 11 10 14 13 20 6"/></svg>',
    "flask": _SVG_START + '<path d="M9 3h6"/><path d="M10 3v6L4.6 18.5A1.7 1.7 0 0 0 6.1 21h11.8a1.7 1.7 0 0 0 '
                          '1.5-2.5L14 9V3"/><path d="M7.5 15h9"/></svg>',
    "ruler": _SVG_START + '<path d="M21.3 15.3a2.4 2.4 0 0 1 0 3.4l-2.6 2.6a2.4 2.4 0 0 1-3.4 0L2.7 8.7a2.4 '
                          '2.4 0 0 1 0-3.4l2.6-2.6a2.4 2.4 0 0 1 3.4 0Z"/><path d="m14.5 12.5 2-2"/>'
                          '<path d="m11.5 9.5 2-2"/><path d="m8.5 6.5 2-2"/><path d="m17.5 15.5 2-2"/></svg>',
}


def _esc(text):
    """Make text safe to put inside HTML (turns < > & into codes)."""
    return html.escape(str(text), quote=True)


def _missing(x):
    """True when a number is missing: None or NaN."""
    return x is None or (isinstance(x, float) and math.isnan(x))


def fig_to_data_uri(fig):
    """Turn a matplotlib figure into a PNG data URI for an <img> tag, then free the figure.

    Returns a string like "data:image/png;base64,....".
    """
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=fig.dpi, transparent=True)
    fig.clear()
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def _img(fig, alt):
    """An <img> tag holding the figure as an inline PNG."""
    return f'<img class="card-figure" src="{fig_to_data_uri(fig)}" alt="{_esc(alt)}"/>'


def _card(title, icon, body, dim=False, dashed=False):
    """Wrap card content in the shared card frame: icon + agent name, then the body.

    dim=True fades the card (40 % opacity) until it is revealed; dashed=True gives the white
    "not used" style.
    """
    classes = "agent-card" + (" dashed" if dashed else "") + (" dim" if dim else "")
    head = f'<div class="card-head">{ICONS[icon]}<span class="card-title">{_esc(title)}</span></div>'
    return f'<div class="{classes}">{head}{body}</div>'


def _line(text, kind=""):
    """One line of card text. kind is "", "muted", "good" or "bad" (sets the colour)."""
    cls = "card-line" + (f" {kind}" if kind else "")
    return f'<div class="{cls}">{_esc(text)}</div>'


def quality_card(result, thresholds, dim=False):
    """Quality card: big SNR number, a bar against the minimum SNR, and a pass or fail line.

    Uses the FIRST-call quality (result["quality"]). The bar is full at SNR 20; the black tick sits
    at min_snr. The number in "above the bar at 5" comes from the result's min_snr.
    """
    q = result.get("quality") or {}
    snr = q.get("snr")
    min_snr = q.get("min_snr", thresholds.get("min_snr"))
    passed = bool(q.get("passed"))
    colours = LABEL_COLOURS["Consistent"] if passed else LABEL_COLOURS["Fail"]

    if _missing(snr):
        big = '<div class="big-number muted">SNR not measured</div>'
        fill_pct = 0.0
    else:
        big = f'<div class="big-number">SNR {snr:.1f}</div>'
        fill_pct = min(max(snr, 0.0) / SNR_SCALE_MAX, 1.0) * 100
    tick_pct = min(max(float(min_snr), 0.0) / SNR_SCALE_MAX, 1.0) * 100

    bar = (f'<div class="snr-track" style="background:{TRACK_GREY}">'
           f'<div class="snr-fill" style="width:{fill_pct:.1f}%;background:{colours["fill"]}"></div>'
           f'<div class="snr-tick" style="left:calc({tick_pct:.1f}% - 1px)"></div></div>')
    if passed:
        verdict = _line(f"Pass, above the bar at {min_snr:g}", "good")
    else:
        verdict = _line(f"Fail, below the bar at {min_snr:g}", "bad")
    scale = _line(f"Bar is full at SNR {SNR_SCALE_MAX:g}. The black tick is the minimum.", "muted")
    return _card("Quality", "activity", big + bar + verdict + averaged_quality_line(result, thresholds) + scale,
                 dim=dim)


def averaged_quality_line(result, thresholds):
    """After re-measures, one line on the averaged spectrum's SNR (it is judged against its own, lower bar).

    Empty when no re-measure was spent. Without it, a red first-call "Fail" next to a Distinct verdict
    would look like a contradiction.
    """
    avg = (result.get("measurement") or {}).get("averaged")
    if not avg or _missing(avg.get("snr")):
        return ""
    bar = avg.get("min_snr")
    if _missing(bar):
        bar = thresholds.get("min_snr_after_remeasure", thresholds.get("min_snr"))
    side = "above" if avg.get("passed") else "below"
    return _line(f"After re-measures: SNR {avg['snr']:.1f}, {side} the bar at {bar:g}", "good" if avg.get("passed") else "bad")


def shift_text(shift_eV, width_ratio):
    """The Spectroscopy sentence, for example "Shift −0.11 eV, width 0.88".

    Right shifts read "Shift +0.05 eV (moved right)". A missing shift reads "Shift not measured".
    The width part is left out when the width ratio is missing.
    """
    if _missing(shift_eV):
        return "Shift not measured"
    text = "Shift " + plots.format_shift_eV(shift_eV, mark_right=True)
    if not _missing(width_ratio):
        text += f", width {width_ratio:.2f}"
    return text


def spectroscopy_card(result, thresholds, dim=False):
    """Spectroscopy card: small zoom on the measured peak, then the shift and width ratio."""
    sp = result.get("spectroscopy") or {}
    body = ""
    if result.get("V") is not None:
        fig = plots.spectro_mini(result["V"], result["spot"], result["reference"],
                                 sp.get("ref_peak_V"), sp.get("spot_peak_V"))
        body += _img(fig, "Zoom on the measured peak: reference grey, this spot blue")
    shift = sp.get("shift_eV")
    big_class = "big-number muted" if _missing(shift) else "big-number"
    body += f'<div class="{big_class}">{_esc(shift_text(shift, sp.get("width_ratio")))}</div>'
    body += _line("Grey is the reference, blue is this spot. Dotted lines mark each peak.", "muted")
    return _card("Spectroscopy", "chart", body, dim=dim)


def sample_card(result, thresholds, dim=False):
    """Sample card: the XPS curve with a dashed line at the N 1s position, then whether nitrogen was found."""
    n1s = float(thresholds["n1s_eV"])
    body = ""
    if result.get("xps_E") is not None and result.get("xps_I") is not None:
        body += _img(plots.xps_mini(result["xps_E"], result["xps_I"], n1s),
                     f"XPS curve with a dashed line at {n1s:g} eV")
    present = (result.get("sample") or {}).get("n_present")
    if present is True:
        body += f'<div class="big-number" style="color:{LABEL_COLOURS["Consistent"]["text"]}">' \
                f'Nitrogen present in sample</div>'
    elif present is False:
        body += '<div class="big-number muted">Nitrogen not found in sample</div>'
    else:
        body += '<div class="big-number muted">XPS could not be read</div>'
    body += _line(f"Looks for the N 1s peak at {n1s:g} eV above the background.", "muted")
    return _card("Sample (XPS)", "flask", body, dim=dim)


def measurement_card(result, thresholds, dim=False):
    """Measurement card: dashed "Not needed" when no follow-up ran, or "Follow-up used" with each step.

    Used state lists each re-measure spent ("Re-measure 1 of 2: shift −0.05 eV"), the averaged
    spectrum if there is one, and the line scan with its small chart.
    """
    m = result.get("measurement") or {}
    budget = int(thresholds["remeasure_budget"])
    if not m.get("used"):
        body = ('<div class="big-number muted">Not needed</div>'
                + _line(f"0 of {budget} re-measures used. Runs only if Inconclusive.", "muted"))
        return _card("Measurement", "ruler", body, dim=dim, dashed=True)

    body = '<div class="big-number">Follow-up used</div>'
    remeasures = m.get("remeasures") or []
    for i, r in enumerate(remeasures, start=1):
        body += _line(f"Re-measure {i} of {budget}: shift {plots.format_shift_eV(r.get('shift_eV'), mark_right=False)}")
    averaged = m.get("averaged")
    if averaged:
        snr = averaged.get("snr")
        snr_text = "not measured" if _missing(snr) else f"{snr:.1f}"
        body += _line(f"Averaged spectrum: SNR {snr_text}, shift "
                      f"{plots.format_shift_eV(averaged.get('shift_eV'), mark_right=False)}", "muted")
    scan = m.get("line_scan")
    if scan:
        n_points = len(scan.get("position_nm", [])) or int(thresholds["line_scan_points"])
        body += _line(f"Line scan: {n_points} points, {float(thresholds['line_scan_step_nm']):g} nm apart")
        body += _img(plots.line_scan_mini(scan["position_nm"], scan["shift_eV"], thresholds),
                     "Line scan: shift against position")
    return _card("Measurement", "ruler", body, dim=dim)


def banner_reason(orchestrator):
    """The sentence for the verdict banner.

    A quality fail names its cause ("Signal-to-noise is below the bar."); otherwise the
    Orchestrator's own reason is shown as given.
    """
    if orchestrator.get("rule") == "quality_fail":
        return "Signal-to-noise is below the bar."
    return orchestrator.get("reason", "")


def verdict_banner(label, reason):
    """The rounded verdict banner: reason on the left (14 px), label on the right (28 px).

    label=None shows the grey waiting state: "Waiting for agents" with the label "—".
    Otherwise the colours follow the label (Consistent green, Distinct blue, Inconclusive amber).
    """
    if label is None:
        colours, label_text, reason = LABEL_COLOURS["Waiting"], "—", "Waiting for agents"
    else:
        colours, label_text = LABEL_COLOURS.get(label, LABEL_COLOURS["Waiting"]), label
    style = f'background:{colours["bg"]};color:{colours["text"]};border-left-color:{colours["fill"]}'
    return (f'<div class="verdict-banner" style="{style}">'
            f'<span class="verdict-reason">{_esc(reason)}</span>'
            f'<span class="verdict-label">{_esc(label_text)}</span></div>')


def _badge(text, colour_name):
    """A small rounded pill in one of the label colour sets."""
    c = LABEL_COLOURS[colour_name]
    return (f'<span class="badge" style="background:{c["bg"]};color:{c["text"]};'
            f'border:1px solid {c["fill"]}">{_esc(text)}</span>')


def result_line(key_label, predicted_label):
    """After "Reveal answer": "Key says Distinct" plus a green "Correct" or red "Not correct" badge."""
    if key_label == predicted_label:
        badge = _badge("Correct", "Consistent")
    else:
        badge = _badge("Not correct", "Fail")
    return f'<div class="result-line"><span>Key says <b>{_esc(key_label)}</b></span>{badge}</div>'


def header_html(title, right_caption):
    """The header row: 28 px title on the left, grey caption on the right.

    right_caption may be a list of strings; they are joined with a thin separator.
    """
    if isinstance(right_caption, (list, tuple)):
        caption = '<span class="sep">|</span>'.join(_esc(c) for c in right_caption)
    else:
        caption = _esc(right_caption)
    return (f'<div class="app-header"><span class="app-title">{_esc(title)}</span>'
            f'<span class="app-caption">{caption}</span></div>')


def progress_html(fraction):
    """A thin full-width accent-blue progress bar; fraction 0 to 1 sets how full it is."""
    pct = min(max(float(fraction), 0.0), 1.0) * 100
    return f'<div class="progress-track"><div class="progress-fill" style="width:{pct:.0f}%"></div></div>'
