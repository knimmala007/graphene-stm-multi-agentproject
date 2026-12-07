"""Multi agent comparison in STM sites: a two-screen Streamlit demo (Session 4, spec in notes/ui_specs.md).

Run from the project root:
    streamlit run app.py

How data flows:
    Screen 1  manifest.csv -> list of spot ids -> load_curves() -> spot-versus-reference plot (evidence only)
    Screen 2  "Run agents" -> adapter.run_spot() runs the FROZEN agents live on a fresh Case
              -> result dict -> cards, ruler and verdict banner (display only, no decisions here)
              "Reveal answer" -> adapter.reveal_key() is the only place the answer key is read

This file only arranges the page and remembers what the person picked (st.session_state).
It never decides a label and never holds a threshold: those come from the agents and configs/config.yaml.
"""
import random
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402

from app_ui import adapter, cards, plots, theme  # noqa: E402

TITLE = "Multi agent comparison in STM sites"
SET_LABELS = {"exam": "Exam spots", "practice": "Practice spots"}
TYPE_OPTIONS = ["all"] + list(adapter.CASE_TYPES)

# Reveal sequence (spec 2.6): pause in seconds before each step, and the progress bar after it.
STEP_PAUSES = [0.3, 0.8, 0.8, 0.8, 0.8]   # quality, spectroscopy, sample, measurement, ruler
STEP_PROGRESS = [0.2, 0.4, 0.6, 0.8, 1.0]
BANNER_PAUSE = 1.1                         # ruler at 3.5 s, banner at 4.6 s
RULER_FRAMES = 6                           # frames for the marker sliding from 0 to the shift


# ----------------------------------------------------------------------------- state and callbacks
def init_state():
    """Fill st.session_state with the spec's defaults the first time the page opens."""
    defaults = {
        "screen": "pick",
        "split": adapter.default_split(),
        "case_type": "all",
        "case_id": None,
        "result": None,
        "revealed": False,
        "play_token": 0,
        "played_token": 0,   # last play_token whose animation already ran
        "reset": False,      # True after "Reset": cards dimmed, banner waiting
        "run_error": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


@st.cache_data
def spot_ids(split, case_type):
    """Spot ids of one set that match the case type (cached: the manifest never changes while the app runs)."""
    return adapter.list_spots(split, case_type)


@st.cache_data
def thresholds():
    """Thresholds from configs/config.yaml, read once."""
    return adapter.load_thresholds()


@st.cache_data
def cached_exam_scores(file_stamp):
    """Exam scores, cached per version of the exam file (file_stamp changes when the file appears or changes)."""
    return adapter.exam_scores()


def exam_scores():
    """Exam scores from results/exam_predictions.csv, or None if the exam has not been run."""
    path = adapter.ROOT / "results" / "exam_predictions.csv"
    return cached_exam_scores(path.stat().st_mtime if path.exists() else None)


def on_split_change():
    """The spot set changed: store it and go back to the first spot of the new list."""
    label = st.session_state.w_split
    if label is None:            # clicking the selected segment again clears it; keep the old set
        st.session_state.w_split = SET_LABELS[st.session_state.split]
        return
    st.session_state.split = next(k for k, v in SET_LABELS.items() if v == label)
    st.session_state.case_id = None
    st.session_state.run_error = None


def on_type_change():
    """The case type changed: store it and go back to the first matching spot."""
    st.session_state.case_type = st.session_state.w_type
    st.session_state.case_id = None
    st.session_state.run_error = None


def on_spot_change():
    """The person picked a spot from the dropdown."""
    st.session_state.case_id = st.session_state.w_spot
    st.session_state.run_error = None


def on_random():
    """Pick one random spot from the current filtered list (set and type stay the same)."""
    ids = spot_ids(st.session_state.split, st.session_state.case_type)
    if ids:
        st.session_state.case_id = random.choice(ids)
        st.session_state.run_error = None


def run_agents():
    """Run the agents on the chosen spot, keep the result, and ask screen 2 to play the reveal."""
    st.session_state.run_error = None
    try:
        st.session_state.result = adapter.run_spot(st.session_state.split, st.session_state.case_id)
    except (FileNotFoundError, ValueError, KeyError) as err:   # failed run: result None sends us to screen 1, which shows the error
        st.session_state.result = None
        st.session_state.run_error = f"This spot's data could not be loaded ({st.session_state.case_id}). {err}"
        return
    st.session_state.revealed = False
    st.session_state.reset = False
    st.session_state.play_token += 1
    st.session_state.screen = "agents"


def on_run_from_pick():
    """'Run agents' on screen 1: warn instead of running if no spot matches the filter."""
    if not spot_ids(st.session_state.split, st.session_state.case_type):
        st.session_state.run_error = "No spots of this type in this set."
        return
    run_agents()


def on_reset():
    """Dim the cards, empty the ruler and progress bar, set the banner back to waiting, hide the answer."""
    st.session_state.reset = True
    st.session_state.revealed = False


def on_back():
    """Go back to screen 1, keeping the chosen set, type and spot."""
    st.session_state.screen = "pick"
    st.session_state.run_error = None


def on_reveal():
    """Show the answer key for this spot."""
    st.session_state.revealed = True


# ----------------------------------------------------------------------------- screen 1
def show_figure(fig, slot=None):
    """Draw a matplotlib figure in the page (or in a placeholder) and free its memory."""
    (slot or st).pyplot(fig, width="stretch")
    plt.close(fig)


def screen_pick():
    """Screen 1 of 2: choose a spot and look at its curve next to the reference. No verdict here."""
    st.markdown(cards.header_html(TITLE, "Screen 1 of 2"), unsafe_allow_html=True)

    ids = spot_ids(st.session_state.split, st.session_state.case_type)
    if st.session_state.case_id not in ids:
        st.session_state.case_id = ids[0] if ids else None

    c1, c2, c3, c4 = st.columns([1.3, 1.2, 1.0, 0.8], vertical_alignment="bottom")
    with c1:
        st.session_state.w_split = SET_LABELS[st.session_state.split]
        st.segmented_control("Spot set", list(SET_LABELS.values()), key="w_split", on_change=on_split_change,
                             label_visibility="collapsed",
                             help="Exam spots: spots the agents were not tuned on.")
    with c2:
        st.session_state.w_type = st.session_state.case_type
        st.selectbox("Case type", TYPE_OPTIONS, key="w_type", on_change=on_type_change,
                     format_func=lambda t: "All types" if t == "all" else adapter.CASE_TYPES[t])
    with c3:
        if ids:
            st.session_state.w_spot = st.session_state.case_id
        st.selectbox("Spot", ids, key="w_spot", on_change=on_spot_change, disabled=not ids)
    with c4:
        st.button("Random spot", icon=":material/casino:", on_click=on_random, disabled=not ids,
                  width="stretch")

    st.button("Run agents", type="primary", icon=":material/play_arrow:", on_click=on_run_from_pick)
    if st.session_state.run_error:
        st.warning(st.session_state.run_error)

    if not ids:
        st.info("No spots of this type in this set.")
        return
    curves = adapter.load_curves(st.session_state.split, st.session_state.case_id)
    if curves is None:
        st.error(f"This spot's data could not be loaded. {st.session_state.case_id}")
    else:
        show_figure(plots.spot_plot(curves["V"], curves["spot"], curves["reference"]))

    left, right = st.columns([3, 1])
    left.caption("Blue is this spot. Grey is the clean reference taken with the same tip.")
    position = ids.index(st.session_state.case_id) + 1
    right.markdown(f"<div class='caption-right'>Spot {position} of {len(ids)}</div>", unsafe_allow_html=True)


# ----------------------------------------------------------------------------- screen 2
def draw_cards(slots, result, th, shown):
    """Draw the four agent cards; the first `shown` of them at full opacity, the rest dimmed."""
    makers = [cards.quality_card, cards.spectroscopy_card, cards.sample_card, cards.measurement_card]
    for i, (slot, make) in enumerate(zip(slots, makers)):
        slot.markdown(make(result, th, dim=i >= shown), unsafe_allow_html=True)


def draw_ruler(slot, result, th, progress, lit):
    """Draw the shift ruler; progress (0-1) moves the marker from 0 to the spot's shift."""
    fig = plots.shift_ruler(result["spectroscopy"]["shift_eV"], th, progress=progress, lit=lit)
    show_figure(fig, slot)


def draw_banner(slot, result):
    """Draw the verdict banner (None result means 'Waiting for agents')."""
    if result is None:
        slot.markdown(cards.verdict_banner(None, "Waiting for agents"), unsafe_allow_html=True)
        return
    orch = result["orchestrator"]
    slot.markdown(cards.verdict_banner(orch["label"], cards.banner_reason(orch)), unsafe_allow_html=True)


def play_reveal(slots, result, th):
    """Spec 2.6: reveal the cards one by one, slide the ruler marker, then show the verdict (about 5 s)."""
    for step in range(4):
        time.sleep(STEP_PAUSES[step])
        draw_cards(slots["cards"], result, th, shown=step + 1)
        slots["progress"].markdown(cards.progress_html(STEP_PROGRESS[step]), unsafe_allow_html=True)
    time.sleep(STEP_PAUSES[4])
    slots["progress"].markdown(cards.progress_html(1.0), unsafe_allow_html=True)
    for frame in range(1, RULER_FRAMES + 1):
        draw_ruler(slots["ruler"], result, th, progress=frame / RULER_FRAMES, lit=True)
        time.sleep(0.05)
    time.sleep(BANNER_PAUSE - 0.05 * RULER_FRAMES)
    draw_banner(slots["banner"], result)


def screen_agents():
    """Screen 2 of 2: the agents at work, the verdict, the answer key on request, and the exam scores."""
    result, th = st.session_state.result, thresholds()
    type_label = adapter.CASE_TYPES.get(result["case_type"], result["case_type"])
    st.markdown(cards.header_html("Agents at work", [f"{type_label} · {result['case_id']}", "Screen 2 of 2"]),
                unsafe_allow_html=True)

    slots = {"progress": st.empty()}
    top = st.columns(2)
    bottom = st.columns(2)
    slots["cards"] = [top[0].empty(), top[1].empty(), bottom[0].empty(), bottom[1].empty()]
    slots["ruler"] = st.empty()

    b1, b2, b3, banner_col = st.columns([1, 0.8, 1, 3.2], vertical_alignment="center")
    b1.button("Run agents", type="primary", icon=":material/play_arrow:", on_click=run_agents,
              width="stretch")
    b2.button("Reset", icon=":material/refresh:", on_click=on_reset, width="stretch")
    b3.button("Back to spot", icon=":material/arrow_back:", on_click=on_back, width="stretch")
    slots["banner"] = banner_col.empty()

    animate = st.session_state.play_token != st.session_state.played_token and not st.session_state.reset
    if st.session_state.reset or animate:
        # Waiting state: everything dimmed, ruler unlit, banner waiting.
        draw_cards(slots["cards"], result, th, shown=0)
        slots["progress"].markdown(cards.progress_html(0.0), unsafe_allow_html=True)
        draw_ruler(slots["ruler"], result, th, progress=0.0, lit=False)
        draw_banner(slots["banner"], None)
    if animate:
        st.session_state.played_token = st.session_state.play_token
        if st.session_state.skip_animation:
            animate = False
        else:
            play_reveal(slots, result, th)
    if not st.session_state.reset and not animate:
        draw_cards(slots["cards"], result, th, shown=4)
        slots["progress"].markdown(cards.progress_html(1.0), unsafe_allow_html=True)
        draw_ruler(slots["ruler"], result, th, progress=1.0, lit=True)
        draw_banner(slots["banner"], result)

    reveal_row()
    exam_expander()


def reveal_row():
    """'Reveal answer' button and, once pressed, the key and a Correct / Not correct badge (spec 2.7)."""
    result = st.session_state.result
    col_button, col_line = st.columns([1, 4], vertical_alignment="center")
    col_button.button("Reveal answer", icon=":material/visibility:", on_click=on_reveal,
                      disabled=st.session_state.reset, width="stretch")
    if st.session_state.revealed and not st.session_state.reset:
        # The answer key is read here and nowhere else.
        key = adapter.reveal_key(result["split"], result["case_id"], result["measurement"]["used"])
        col_line.markdown(cards.result_line(key["key"], result["orchestrator"]["label"]), unsafe_allow_html=True)


def exam_expander():
    """'Exam scores' expander (spec 2.8). Shows real numbers from results/ or says the exam has not run."""
    with st.expander("Exam scores", expanded=False):
        scores = exam_scores()
        if scores is None:
            st.write("Run the exam first.")
            return
        m1, m2, m3 = st.columns(3)
        base = scores["baseline_one_measurement"]
        m1.metric("Baseline (one measurement)", f"{base:.1%}" if base is not None else "Not available")
        # Main number = one measurement, scored the same way as the baseline tile; after follow-up as a caption.
        m2.metric("Your agents, exam (one measurement)", f"{scores['one_measurement']:.1%}")
        m2.caption(f"After follow-up: {scores['after_followup']:.1%}")
        m3.metric("Worst error: Consistent called Distinct", scores["worst_cell"])
        table = scores["per_type"].copy()
        for col in ("One measurement", "After follow-up"):
            table[col] = table[col].map(lambda x: "—" if x is None else f"{x:.1%}")
        st.markdown("**Accuracy per case type**")
        st.dataframe(table, hide_index=True, width="stretch")
        st.markdown("**Confusion table after follow-up** (rows: true answer, columns: called label)")
        st.dataframe(scores["confusion"], width="stretch")


# ----------------------------------------------------------------------------- page
def main():
    """Set up the page, then show whichever screen the session is on."""
    st.set_page_config(layout="wide", page_title=TITLE)
    theme.inject_css()
    theme.mpl_style()
    init_state()
    st.sidebar.checkbox("Skip animation", key="skip_animation")

    if st.session_state.screen == "agents" and st.session_state.result is not None:
        screen_agents()
    else:
        st.session_state.screen = "pick"
        screen_pick()


main()
