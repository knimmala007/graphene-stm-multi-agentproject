"""Step 6 tuning tool: test a config change on the 300 PRACTICE cases with a stratified 5-fold check.

Run from the project root:
    python tests/tune_practice.py                                    # current config: scores + bootstrap range
    python tests/tune_practice.py --set spectroscopy.strong_left_shift_eV=0.08
    python tests/tune_practice.py --sweep measurement.min_snr_after_remeasure=4.5,4.6,4.7,4.8,4.9,5.0

The change is applied in memory only: config.yaml is never edited by this tool.
A change is KEPT only if (rules 1-3 of the Session 3 plan, checked by keep_change):
  1. practice accuracy goes up for one score and the other score does not go down,
  2. it helps or ties in at least 4 of the 5 folds for the score it improves,
  3. no true Consistent is called Distinct and no NEW wrong-Consistent call appears.
Rules 4-6 (plateau middle, physical reason, at most 3 changes) are the owner's judgement, helped by --sweep.
Like run_practice.py, this is a scorer: it may read the answers, the agents never do.
"""
import argparse
import copy
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.common import Case, load_config  # noqa: E402
from agents.measurement.measurement import measurement_agent  # noqa: E402
from agents.orchestrator.orchestrator import orchestrator_agent  # noqa: E402

PRACTICE = ROOT / "data" / "synthetic_dataset" / "cases" / "practice"
SEED = 250


def practice_paths():
    """Every practice case file, sorted by case id. Only the practice folder is ever opened."""
    return sorted(PRACTICE.glob("*.json"))


def make_folds(case_types, k=5, seed=SEED):
    """Split case ids into k folds with the same mix of case types in each.

    case_types is {case_id: case_type}. Within each type the ids are shuffled with a fixed seed and dealt
    out like cards, so the same seed always gives the same folds. Returns a list of k sets of case ids.
    """
    rng = np.random.default_rng(seed)
    folds = [set() for _ in range(k)]
    by_type = defaultdict(list)
    for cid in sorted(case_types):
        by_type[case_types[cid]].append(cid)
    for ctype in sorted(by_type):
        ids = by_type[ctype]
        rng.shuffle(ids)
        for i, cid in enumerate(ids):
            folds[i % k].add(cid)
    return folds


def set_value(config, dotted, value):
    """Return a deep copy of config with one value changed, e.g. 'spectroscopy.strong_left_shift_eV' = 0.08."""
    new = copy.deepcopy(config)
    node = new
    *path, last = dotted.split(".")
    for part in path:
        node = node.setdefault(part, {})
    node[last] = value
    return new


def predict(config, paths=None):
    """Run the Orchestrator with follow-ups on a fresh copy of every case.

    One run gives both scores: first_label is the one-measurement call, label is the after-follow-up call.
    Returns {case_id: {type, single, followup, expected_single, expected_followup}}.
    """
    rows = {}
    for path in paths or practice_paths():
        c = Case(path)
        out = orchestrator_agent(c, config, use_followups=True, measurement=measurement_agent)
        rows[c.case_id] = {
            "type": c.key["case_type"],
            "single": out["first_label"], "followup": out["label"],
            "expected_single": c.key["expected_label"],
            "expected_followup": c.key["expected_label_after_followup"],
        }
    return rows


def correct(rows, score, ids=None):
    """How many cases in ids (default: all) are right for score 'single' or 'followup'."""
    ids = rows.keys() if ids is None else ids
    return sum(rows[i][score] == rows[i]["expected_" + score] for i in ids)


def worst_cell(rows, score):
    """Count of true Consistent cases called Distinct: the worst mistake."""
    return sum(r["expected_" + score] == "Consistent" and r[score] == "Distinct" for r in rows.values())


def wrong_consistent(rows, score):
    """Case ids called Consistent whose expected label is something else."""
    return {i for i, r in rows.items() if r[score] == "Consistent" and r["expected_" + score] != "Consistent"}


def bootstrap_range(flags, n=2000, seed=SEED):
    """95% range of the accuracy, by re-drawing the cases with replacement n times. flags = list of True/False."""
    flags = np.asarray(flags, dtype=float)
    rng = np.random.default_rng(seed)
    draws = rng.choice(flags, size=(n, len(flags)), replace=True).mean(axis=1)
    return float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def compare(before, after, folds):
    """Everything keep_change needs: overall and per-fold scores before/after, worst cell, new wrong-Consistent."""
    report = {}
    for score in ("single", "followup"):
        report[score] = {
            "before": correct(before, score), "after": correct(after, score),
            "folds_before": [correct(before, score, f) for f in folds],
            "folds_after": [correct(after, score, f) for f in folds],
            "worst_cell": worst_cell(after, score),
            "new_wrong_consistent": sorted(wrong_consistent(after, score) - wrong_consistent(before, score)),
            "changed": sorted(i for i in after if after[i][score] != before[i][score]),
        }
    return report


def keep_change(report, min_folds=4):
    """Apply keep rules 1-3 to a compare() report. Returns (keep True/False, list of plain-English reasons)."""
    reasons, s, f = [], report["single"], report["followup"]
    gain_s, gain_f = s["after"] - s["before"], f["after"] - f["before"]
    if not (max(gain_s, gain_f) > 0 and min(gain_s, gain_f) >= 0):
        reasons.append(f"Rule 1 fails: one-measurement {gain_s:+d}, follow-up {gain_f:+d}.")
    for name, part, gain in (("one-measurement", s, gain_s), ("follow-up", f, gain_f)):
        if gain > 0:
            ok = sum(a >= b for a, b in zip(part["folds_after"], part["folds_before"]))
            if ok < min_folds:
                reasons.append(f"Rule 2 fails: {name} helps or ties in only {ok} of {len(part['folds_after'])} folds.")
    for name, part in (("one-measurement", s), ("follow-up", f)):
        if part["worst_cell"] > 0:
            reasons.append(f"Rule 3 fails: {part['worst_cell']} true Consistent called Distinct ({name}).")
        if part["new_wrong_consistent"]:
            reasons.append(f"Rule 3 fails: new wrong Consistent ({name}): {', '.join(part['new_wrong_consistent'])}.")
    return not reasons, reasons or ["Rules 1-3 pass."]


def print_report(report):
    """Print a compare() report as a small table."""
    for score in ("single", "followup"):
        p = report[score]
        print(f"{score:<9} {p['before']:>3} -> {p['after']:>3}   folds {p['folds_before']} -> {p['folds_after']}"
              f"   worst cell {p['worst_cell']}   new wrong Consistent {p['new_wrong_consistent'] or 'none'}")
        if p["changed"]:
            print(f"          changed: {', '.join(p['changed'])}")


def parse_value(text):
    """Turn '0.08' into 0.08 and leave other text alone."""
    try:
        return float(text)
    except ValueError:
        return text


def main():
    """Score the current config, then a --set change (keep or reject) or a --sweep of one threshold."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", default=[], help="section.name=value (repeatable)")
    ap.add_argument("--sweep", help="section.name=v1,v2,... (one threshold, several values)")
    args = ap.parse_args()

    base_config = load_config()
    before = predict(base_config)
    folds = make_folds({i: r["type"] for i, r in before.items()})
    n = len(before)
    for score in ("single", "followup"):
        flags = [r[score] == r["expected_" + score] for r in before.values()]
        lo, hi = bootstrap_range(flags)
        print(f"Current {score:<9} {correct(before, score)}/{n} = {correct(before, score) / n:.1%}  "
              f"(95% range {lo:.1%}-{hi:.1%})  worst cell {worst_cell(before, score)}")

    if args.set:
        config = base_config
        for item in args.set:
            name, value = item.split("=", 1)
            config = set_value(config, name, parse_value(value))
        report = compare(before, predict(config), folds)
        print(f"\nChange: {', '.join(args.set)}")
        print_report(report)
        keep, reasons = keep_change(report)
        print(("KEEP" if keep else "REJECT") + ": " + " ".join(reasons))

    if args.sweep:
        name, values = args.sweep.split("=", 1)
        print(f"\nSweep {name}")
        for v in values.split(","):
            report = compare(before, predict(set_value(base_config, name, parse_value(v))), folds)
            keep, _ = keep_change(report)
            s, f = report["single"], report["followup"]
            print(f"  {v:>8}: single {s['after']:>3}  followup {f['after']:>3}  worst {s['worst_cell'] + f['worst_cell']}"
                  f"  new wrong-C {len(s['new_wrong_consistent']) + len(f['new_wrong_consistent'])}"
                  f"  {'KEEP' if keep else 'reject'}")


if __name__ == "__main__":
    main()
