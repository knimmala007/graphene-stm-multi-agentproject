"""Score the Orchestrator on the 300 PRACTICE cases. This is the scorer: the only file that reads the answers.

Run from the project root:
    python tests/run_practice.py               # one measurement, scored against expected_label
    python tests/run_practice.py --followups   # with the Measurement agent, scored against the after-follow-up label

Prints overall accuracy, accuracy per case type, a confusion table and the worst-mistake count, next to the
baseline's numbers. Writes every prediction to results/practice_predictions.csv (or ..._followups.csv).

The pieces (load_cases, predict, score, print_report, baseline_scores) take a split name, so
tests/run_exam.py reuses them for the exam instead of copying them.
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.common import Case, load_config  # noqa: E402
from agents.orchestrator.orchestrator import orchestrator_agent  # noqa: E402

LABELS = ["Consistent", "Distinct", "Inconclusive"]
SPLITS = ("practice", "exam")


def load_cases(split):
    """Return every Case of one split ("practice" or "exam"), sorted by case id.

    Any other split name raises ValueError, so a typo can never open the wrong folder.
    """
    if split not in SPLITS:
        raise ValueError(f"split must be 'practice' or 'exam', not {split!r}")
    folder = ROOT / "data" / "synthetic_dataset" / "cases" / split
    return [Case(p) for p in sorted(folder.glob("*.json"))]


def baseline_scores(split, answer_column, baseline_column):
    """Baseline's accuracy overall and per case type for one split, from data/validation/baseline_predictions.csv."""
    total, right = Counter(), Counter()
    with open(ROOT / "data" / "validation" / "baseline_predictions.csv") as f:
        for row in csv.DictReader(f):
            if row["split"] != split:
                continue
            for group in ("ALL", row["case_type"]):
                total[group] += 1
                right[group] += row[answer_column] == row[baseline_column]
    return {g: right[g] / total[g] for g in total}


def predict(cases, config, followups):
    """Run the Orchestrator once on each case and return one row (a dict) per case.

    With followups=True the Measurement agent may spend the budget. Each row has both answers
    (expected_label and expected_label_after_followup); "expected" is the one that matches this run.
    This is scorer code: it reads c.key, the agents never do.
    """
    measurement = None
    if followups:
        from agents.measurement.measurement import measurement_agent
        measurement = measurement_agent
    answer = "expected_label_after_followup" if followups else "expected_label"

    rows = []
    for c in cases:
        out = orchestrator_agent(c, config, use_followups=followups, measurement=measurement)
        q, s, smp = out["verdicts"]["quality"], out["verdicts"]["spectroscopy"], out["verdicts"]["sample"]
        f = out["followup"] or {}
        rows.append({
            "case_id": c.case_id, "case_type": c.key["case_type"], "expected": c.key[answer],
            "predicted": out["label"], "rule": out["rule"], "confidence": out["confidence"],
            "first_label": out["first_label"], "first_confidence": out["first_confidence"],
            "first_rule": out["first_rule"], "followup_action": f.get("action", ""),
            "snr": q["snr"], "shift_eV": s["shift_eV"], "width_ratio": s["width_ratio"],
            "odd_shape": s["odd_shape"], "nitrogen_present": smp["nitrogen_present"],
            "expected_label": c.key["expected_label"],
            "expected_label_after_followup": c.key["expected_label_after_followup"],
        })
    return rows


def score(rows, expected_key="expected", predicted_key="predicted"):
    """Accuracy overall and per case type, plus a confusion table {(true, predicted): count}.

    expected_key / predicted_key say which columns to compare, so one set of rows can be scored twice
    (e.g. first_label vs expected_label, and label vs expected_label_after_followup).
    """
    total, right, confusion = Counter(), Counter(), Counter()
    for r in rows:
        for group in ("ALL", r["case_type"]):
            total[group] += 1
            right[group] += r[expected_key] == r[predicted_key]
        confusion[(r[expected_key], r[predicted_key])] += 1
    return {g: (right[g], total[g]) for g in total}, confusion


def print_report(acc, confusion, baseline, title):
    """Print accuracy (ours vs baseline), the 3x3 confusion table and the worst-cell count."""
    n_right, n = acc["ALL"]
    print(f"\n{title}\nOverall: {n_right}/{n} = {n_right / n:.1%}   (baseline {baseline['ALL']:.1%})\n")
    print(f"{'case type':<22}{'ours':>12}{'baseline':>10}")
    for group in sorted(g for g in acc if g != "ALL"):
        r, t = acc[group]
        print(f"{group:<22}{f'{r}/{t}':>8} {r / t:>4.0%}{baseline[group]:>9.0%}")
    print(f"\nConfusion (rows = true, columns = predicted)\n{'':<14}" + "".join(f"{x:>14}" for x in LABELS))
    for t in LABELS:
        print(f"{t:<14}" + "".join(f"{confusion[(t, p)]:>14}" for p in LABELS))
    print(f"\nWorst cell (true Consistent called Distinct): {confusion[('Consistent', 'Distinct')]}")


def write_rows(rows, path):
    """Save the prediction rows to a CSV file (one row per case, one column per key)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    """Run the Orchestrator on every practice case, print the report and save the predictions CSV."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--followups", action="store_true", help="let the Measurement agent spend the budget")
    args = ap.parse_args()

    rows = predict(load_cases("practice"), load_config(), args.followups)

    acc, confusion = score(rows)
    if args.followups:
        baseline = baseline_scores("practice", "expected_after_followup", "baseline_after_followup")
    else:
        baseline = baseline_scores("practice", "expected_label", "baseline_single")
    print_report(acc, confusion, baseline, "With follow-ups" if args.followups else "One measurement")

    misses = [r for r in rows if r["expected"] != r["predicted"]]
    print(f"\nMisses ({len(misses)}):")
    for r in misses:
        print(f"  {r['case_id']} {r['case_type']:<20} {r['expected']:>12} -> {r['predicted']:<12} ({r['rule']})")

    path = ROOT / "results" / ("practice_predictions_followups.csv" if args.followups else "practice_predictions.csv")
    write_rows(rows, path)
    print(f"\nSaved {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
