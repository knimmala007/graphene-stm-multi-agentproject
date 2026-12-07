"""Adapter between the Streamlit app and the frozen agents.

The app never calls the agents directly. It calls the functions here, which:
  - list the spots of a split (from the manifest, reading only case_id, split and case_type),
  - load the curves of one spot for the screen-1 plot,
  - run the frozen agents on one spot and turn their verdicts into the simple dict the UI shows,
  - read the answer key, but ONLY in reveal_key (called after "Reveal answer"),
  - read the saved exam scores for the "Exam scores" expander.

Thresholds are never typed in here: they come from configs/config.yaml through agents.common.load_config.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# The project root is one folder above app_ui/. Adding it to sys.path lets us import `agents`.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.common import Case, load_config  # noqa: E402
from agents.measurement.measurement import measurement_agent  # noqa: E402
from agents.orchestrator.orchestrator import RULES, orchestrator_agent  # noqa: E402

# Case type id -> label shown in the app, in the order the dropdown lists them.
CASE_TYPES = {
    "clean_pristine": "Clean pristine",
    "tip_offset_pristine": "Tip offset pristine",
    "clean_doped": "Clean doped",
    "grey_zone_shift": "Grey-zone shift",
    "noisy_spectrum": "Noisy spectrum",
    "patch_edge_right": "Patch edge",
    "doped_missing_xps": "Doped, XPS missing",
}
SPLITS = ("exam", "practice")
LABELS = ["Consistent", "Distinct", "Inconclusive"]

MANIFEST = ROOT / "data" / "synthetic_dataset" / "manifest.csv"
CASES_DIR = ROOT / "data" / "synthetic_dataset" / "cases"
RESULTS_DIR = ROOT / "results"


def check_split(split):
    """Stop with a ValueError if split is not "exam" or "practice", so a typo never opens the wrong folder."""
    if split not in SPLITS:
        raise ValueError(f"split must be 'exam' or 'practice', not {split!r}")


def case_path(split, case_id):
    """Path of one case's JSON file, e.g. data/synthetic_dataset/cases/exam/E0031.json."""
    check_split(split)
    return CASES_DIR / split / f"{case_id}.json"


def load_thresholds(config=None):
    """Return the thresholds the app draws (ruler zones, SNR tick, budgets), read from config.yaml.

    strong_left_shift_eV is None when the config has no such rule.
    """
    config = config or load_config()
    s, m = config["spectroscopy"], config["measurement"]
    return {
        "min_snr": config["quality"]["min_snr"],
        "min_snr_after_remeasure": m.get("min_snr_after_remeasure"),
        "consistent_below_eV": s["consistent_if_shift_below_eV"],
        "distinct_at_least_eV": s["distinct_if_left_shift_at_least_eV"],
        "strong_left_shift_eV": s.get("strong_left_shift_eV"),
        "n1s_eV": config["sample"]["xps_n1s_eV"],
        "remeasure_budget": m["remeasure_budget"],
        "line_scan_points": m["line_scan_points"],
        "line_scan_step_nm": m["line_scan_step_nm"],
    }


def read_manifest():
    """Read the manifest and keep only case_id, split and case_type (never the answer columns)."""
    with open(MANIFEST) as f:
        return [{"case_id": r["case_id"], "split": r["split"], "case_type": r["case_type"]}
                for r in csv.DictReader(f)]


def list_spots(split, case_type="all"):
    """Sorted case ids of one split, optionally only one case type ("all" keeps every type)."""
    check_split(split)
    return sorted(r["case_id"] for r in read_manifest()
                  if r["split"] == split and (case_type == "all" or r["case_type"] == case_type))


def case_type_of(split, case_id):
    """The case type of one spot, looked up in the manifest. Raises KeyError if the spot is not there."""
    check_split(split)
    for r in read_manifest():
        if r["split"] == split and r["case_id"] == case_id:
            return r["case_type"]
    raise KeyError(f"{case_id} is not in the {split} split")


def load_curves(split, case_id):
    """Return {"V", "spot", "reference"} as numpy arrays for the screen-1 plot, or None if the file is
    missing or unreadable. Reads only the inputs part of the JSON, never the answer key."""
    try:
        with open(case_path(split, case_id)) as f:
            inputs = json.load(f)["inputs"]
        return {name: np.array(inputs[name], dtype=float) for name in ("V", "spot", "reference")}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def to_float(x):
    """Turn a number into a plain float, and keep None as None."""
    return None if x is None else float(x)


def measurement_part(followup):
    """Turn the Measurement agent's output (or None) into the UI's measurement dict."""
    if followup is None:
        return {"used": False, "action": "none", "remeasures": [], "averaged": None, "line_scan": None,
                "reason": "Not needed: the first call was already Consistent or Distinct."}
    action = followup.get("action", "none")
    out = {"used": action != "none", "action": action, "remeasures": [], "averaged": None, "line_scan": None,
           "reason": followup.get("reason", "")}
    if action == "remeasure":
        # single_shifts_eV[0] is the original reading; the rest are the re-measures that were spent.
        out["remeasures"] = [{"shift_eV": to_float(x)} for x in followup["single_shifts_eV"][1:]]
        out["averaged"] = {"snr": to_float(followup["quality"].get("snr")),
                           "min_snr": to_float(followup["quality"].get("min_snr")),
                           "passed": bool(followup["quality"].get("passed")),
                           "shift_eV": to_float(followup["spectroscopy"].get("shift_eV"))}
    elif action == "line_scan":
        out["line_scan"] = {
            "position_nm": np.array(followup["scan_positions_nm"], dtype=float),
            "shift_eV": np.array([np.nan if x is None else x for x in followup["scan_shifts"]], dtype=float),
        }
    return out


def run_spot(split, case_id, config=None):
    """Run the frozen agents (with follow-ups) on one spot and return the dict the UI shows.

    A fresh Case is loaded every call, because re-measures use up the case's budget.
    This is the same call tests/run_practice.predict(followups=True) makes, so the label matches the exam file.
    The returned dict holds no answer key; use reveal_key for that.
    """
    path = case_path(split, case_id)
    if not path.exists():
        raise FileNotFoundError(f"No case file for {case_id} in {split}")
    config = config or load_config()
    case = Case(path)
    out = orchestrator_agent(case, config, use_followups=True, measurement=measurement_agent)
    q, sp, smp = (out["verdicts"][n] for n in ("quality", "spectroscopy", "sample"))
    min_snr = q.get("min_snr")
    return {
        "split": split, "case_id": case_id, "case_type": case_type_of(split, case_id),
        "V": case.V, "spot": case.spot, "reference": case.reference, "xps_E": case.xps_E, "xps_I": case.xps_I,
        "quality": {"snr": to_float(q.get("snr")),
                    "min_snr": float(min_snr if min_snr is not None else config["quality"]["min_snr"]),
                    "passed": bool(q.get("passed")), "reason": q.get("reason", "")},
        "spectroscopy": {"shift_eV": to_float(sp.get("shift_eV")), "width_ratio": to_float(sp.get("width_ratio")),
                         "fit_ok": bool(sp.get("fit_ok")), "odd_shape": sp.get("odd_shape"),
                         "ref_peak_V": to_float(sp.get("ref_peak_eV")),
                         "spot_peak_V": to_float(sp.get("spot_peak_eV")), "reason": sp.get("reason", "")},
        "sample": {"n_present": smp.get("nitrogen_present"), "score": to_float(smp.get("score")),
                   "reason": smp.get("reason", "")},
        "measurement": measurement_part(out["followup"]),
        "orchestrator": {"label": out["label"], "rule": out["rule"], "reason": RULES[out["rule"]][1],
                         "first_label": out["first_label"], "first_rule": out["first_rule"],
                         "confidence": float(out["confidence"]), "reasons": list(out["reasons"])},
    }


def reveal_key(split, case_id, measurement_used):
    """Read the answer key for one spot. This is the ONLY function in the app that reads it.

    Like tests/run_exam.py: compare with expected_label_after_followup when the Measurement agent was used,
    otherwise with expected_label.
    """
    key = Case(case_path(split, case_id)).key
    which = "expected_label_after_followup" if measurement_used else "expected_label"
    return {"key": key[which], "which": which, "expected_label": key["expected_label"],
            "expected_label_after_followup": key["expected_label_after_followup"]}


def exam_scores(results_dir=RESULTS_DIR):
    """Read the saved exam result for the "Exam scores" expander, or None if the exam has not been run.

    All numbers come from results/exam_predictions.csv (and the baseline from exam_summary.json if present).
    Accuracies are fractions from 0 to 1.
    """
    results_dir = Path(results_dir)
    path = results_dir / "exam_predictions.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    one = df["first_label"] == df["expected_label"]
    after = df["predicted"] == df["expected_label_after_followup"]

    baseline = None
    summary_path = results_dir / "exam_summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text())
        baseline = summary.get("scores", {}).get("one_measurement", {}).get("baseline", {}).get("ALL")

    per_type = []
    for type_id, shown in CASE_TYPES.items():
        rows = df["case_type"] == type_id
        per_type.append({"Case type": shown, "One measurement": float(one[rows].mean()) if rows.any() else None,
                         "After follow-up": float(after[rows].mean()) if rows.any() else None,
                         "Spots": int(rows.sum())})

    confusion = pd.crosstab(df["expected_label_after_followup"], df["predicted"])
    confusion = confusion.reindex(index=LABELS, columns=LABELS, fill_value=0).astype(int)
    confusion.index.name = "True answer"
    confusion.columns.name = None

    worst = ((df["expected_label_after_followup"] == "Consistent") & (df["predicted"] == "Distinct")).sum()
    return {
        "baseline_one_measurement": None if baseline is None else float(baseline),
        "one_measurement": float(one.mean()),
        "after_followup": float(after.mean()),
        "worst_cell": int(worst),
        "per_type": pd.DataFrame(per_type, columns=["Case type", "One measurement", "After follow-up", "Spots"]),
        "confusion": confusion,
    }


def default_split(results_dir=RESULTS_DIR):
    """"exam" once results/exam_predictions.csv exists, otherwise "practice"."""
    return "exam" if (Path(results_dir) / "exam_predictions.csv").exists() else "practice"
