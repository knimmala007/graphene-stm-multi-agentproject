"""Colours, page CSS and matplotlib style for the Streamlit demo.

Every colour has one meaning on every screen (see notes/ui_specs.md, section 0).
Nothing here decides a label or holds a threshold: it only controls how things look.
"""

import matplotlib

matplotlib.use("Agg")  # draw figures off-screen; Streamlit shows them as images

# ---- Curve colours ----
REF_GREY = "#888780"     # reference curve
SPOT_BLUE = "#378ADD"    # this spot curve (also the accent colour)

# ---- Neutral colours ----
CARD_BG = "#F2F2F2"
HAIRLINE = "#D3D1C7"
DASHED = "#B4B2A9"
PRIMARY = "#191919"
MUTED_TEXT = "#5F5E5A"   # grey text for card titles and helper lines
TRACK_GREY = "#E3E2DC"   # empty part of bars

# ---- Label colours: fill (strong), bg (light background), text (dark) ----
LABEL_COLOURS = {
    "Consistent": {"fill": "#639922", "bg": "#EAF3DE", "text": "#27500A"},
    "Inconclusive": {"fill": "#BA7517", "bg": "#FAEEDA", "text": "#633806"},
    "Distinct": {"fill": "#378ADD", "bg": "#E6F1FB", "text": "#0C447C"},
    "Fail": {"fill": "#E24B4A", "bg": "#FCEBEB", "text": "#791F1F"},
    "Waiting": {"fill": "#B4B2A9", "bg": "#F2F2F2", "text": "#5F5E5A"},
}

# The page CSS. Kept as a plain string so tests can read it.
CSS = """
<style>
/* Page width: about 1100 px, centred */
.block-container {
    max-width: 1100px !important;
    padding-top: 2rem !important;
    padding-bottom: 3rem !important;
    margin: 0 auto;
}

/* Base font: 14 px minimum everywhere */
html, body, [class*="css"], .stMarkdown, .stMarkdown p, .stCaption, [data-testid="stCaptionContainer"],
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p, .stSelectbox, .stRadio,
[data-baseweb="select"], [data-baseweb="select"] *, [data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p, [data-testid="stTable"], [data-testid="stDataFrame"],
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p, .stButton button, .stButton button p,
[data-testid="stCheckbox"] label, [data-testid="stSidebar"] * {
    font-size: 14px !important;
}
[data-testid="stCaptionContainer"], .stCaption { color: #5F5E5A; }
[data-testid="stMetricValue"] { font-size: 28px !important; font-weight: 600; }
[data-testid="stVerticalBlock"] { gap: 16px; }

/* Header row */
.app-header {
    display: flex; justify-content: space-between; align-items: baseline;
    margin-bottom: 8px;
}
.app-title { font-size: 28px; font-weight: 600; color: #191919; line-height: 1.25; }
.app-caption { font-size: 14px; color: #5F5E5A; }
.app-caption .sep { margin: 0 8px; color: #B4B2A9; }

/* Progress bar */
.progress-track {
    width: 100%; height: 6px; background: #E3E2DC; border-radius: 3px; overflow: hidden;
    margin: 4px 0 8px 0;
}
.progress-fill {
    height: 100%; background: #378ADD; border-radius: 3px;
    transition: width 0.6s ease;
}

/* Agent cards */
.agent-card {
    background: #F2F2F2;
    border: 0.5px solid #D3D1C7;
    border-radius: 12px;
    padding: 16px;
    min-height: 360px;
    height: 100%;
    box-sizing: border-box;
    box-shadow: 0 1px 2px rgba(25, 25, 25, 0.04), 0 4px 12px rgba(25, 25, 25, 0.05);
    opacity: 1;
    transition: opacity 0.6s ease, box-shadow 0.6s ease;
    margin-bottom: 16px;
}
.agent-card.dim { opacity: 0.4; box-shadow: none; }
.agent-card.dashed { background: #FFFFFF; border: 1.5px dashed #B4B2A9; box-shadow: none; }
.card-head { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
.card-icon { width: 20px; height: 20px; color: #5F5E5A; flex: none; }
.card-title { font-size: 16px; color: #5F5E5A; font-weight: 500; }
.big-number { font-size: 36px; font-weight: 600; color: #191919; line-height: 1.15; margin: 4px 0 12px 0; }
.big-number.muted { color: #888780; }
.card-line { font-size: 14px; color: #191919; margin: 6px 0; line-height: 1.4; }
.card-line.muted { color: #5F5E5A; }
.card-line.good { color: #27500A; font-weight: 500; }
.card-line.bad { color: #791F1F; font-weight: 500; }
.card-figure { width: 100%; height: auto; display: block; margin: 4px 0 8px 0; }

/* SNR bar */
.snr-track { position: relative; width: 100%; height: 12px; background: #E3E2DC; border-radius: 6px; margin: 16px 0 10px 0; }
.snr-fill { position: absolute; left: 0; top: 0; height: 100%; border-radius: 6px; transition: width 0.6s ease; }
.snr-tick { position: absolute; top: -5px; width: 2px; height: 22px; background: #191919; border-radius: 1px; }

/* Verdict banner */
.verdict-banner {
    display: flex; justify-content: space-between; align-items: center; gap: 16px;
    border-radius: 8px; padding: 14px 20px; border-left: 6px solid;
    transition: background-color 0.6s ease, color 0.6s ease;
}
.verdict-reason { font-size: 14px; line-height: 1.4; }
.verdict-label { font-size: 28px; font-weight: 600; white-space: nowrap; }

/* Badges and result line */
.result-line { display: flex; align-items: center; gap: 12px; font-size: 14px; color: #191919; }
.badge {
    display: inline-block; padding: 3px 12px; border-radius: 999px;
    font-size: 14px; font-weight: 500;
}

/* Buttons: primary dark, the rest outlined */
.stButton button[kind="primary"], [data-testid="stBaseButton-primary"] {
    background: #191919 !important; color: #FFFFFF !important; border: 1px solid #191919 !important;
    border-radius: 8px !important;
}
.stButton button[kind="primary"] p, [data-testid="stBaseButton-primary"] p { color: #FFFFFF !important; }
.stButton button[kind="secondary"], [data-testid="stBaseButton-secondary"] {
    background: #FFFFFF !important; color: #191919 !important; border: 1px solid #D3D1C7 !important;
    border-radius: 8px !important;
}
.stButton button[kind="secondary"]:hover, [data-testid="stBaseButton-secondary"]:hover {
    border-color: #191919 !important;
}
</style>
"""


def inject_css():
    """Add the page CSS to the Streamlit app. Call once near the top of app.py."""
    import streamlit as st

    st.markdown(CSS, unsafe_allow_html=True)


def mpl_style():
    """Set matplotlib defaults for all figures: 14 px text, no top/right lines, no grid.

    Returns the dict of settings that was applied, so tests can check it.
    """
    settings = {
        "font.size": 14,
        "axes.labelsize": 14,
        "xtick.labelsize": 14,
        "ytick.labelsize": 14,
        "legend.fontsize": 14,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,
        "axes.edgecolor": "#5F5E5A",
        "axes.labelcolor": "#191919",
        "xtick.color": "#5F5E5A",
        "ytick.color": "#5F5E5A",
        "font.family": "sans-serif",
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
    }
    matplotlib.rcParams.update(settings)
    return settings
