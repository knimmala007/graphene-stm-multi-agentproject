"""Score the Orchestrator on the 300 PRACTICE cases. This is the scorer: the only file that reads the answers.

Run from the project root:
    python tests/run_practice.py               # one measurement, scored against expected_label
    python tests/run_practice.py --followups   # with the Measurement agent, scored against the after-follow-up label

Prints overall accuracy, accuracy per case type, a confusion table and the worst-mistake count, next to the
baseline's numbers. Writes every prediction to results/practice_predictions.csv (or ..._followups.csv).
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.common import Case, load_config  # noqa: E402
from agents.orchestrator.orchestrator import orchestrator_agent  # noqa: E402

LABELS = ["Consistent", "Distinct", "Inconclusive"]


def load_practice_cases():
    """Return every practice Case, sorted by case id."""
    folder = ROOT / "data" / "synthetic_dataset" / "cases" / "practice"
    return [Case(p) for p in sorted(folder.glob("*.json"))]


def baseline_scores(answer_column, baseline_column):
    """Baseline's practice accuracy overall and per case type, from data/validation/baseline_predictions.csv."""
    total, right = Counter(), Counter()
    with open(ROOT / "data" / "validation" / "baseline_predictions.csv") as f:
        for row in csv.DictReader(f):
            if row["split"] != "practice":
                continue
            for group in ("ALL", row["case_type"]):
                total[group] += 1
                right[group] += row[answer_column] == row[baseline_column]
    return {g: right[g] / total[g] for g in total}


def score(rows):
    """Accuracy overall and per case type, plus a confusion table {(true, predicted): count}."""
    total, right, confusion = Counter(), Counter(), Counter()
    for r in rows:
        for group in ("ALL", r["case_type"]):
            total[group] += 1
            right[group] += r["expected"] == r["predicted"]
        confusion[(r["expected"], r["predicted"])] += 1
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


def main():
    """Run the Orchestrator on every practice case, print the report and save the predictions CSV."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--followups", action="store_true", help="let the Measurement agent spend the budget")
    args = ap.parse_args()

    measurement = None
    if args.followups:
        from agents.measurement.measurement import measurement_agent
        measurement = measurement_agent
    answer = "expected_label_after_followup" if args.followups else "expected_label"

    config = load_config()
    rows = []
    for c in load_practice_cases():
        out = orchestrator_agent(c, config, use_followups=args.followups, measurement=measurement)
        q, s, smp = out["verdicts"]["quality"], out["verdicts"]["spectroscopy"], out["verdicts"]["sample"]
        f = out["followup"] or {}
        rows.append({
            "case_id": c.case_id, "case_type": c.key["case_type"], "expected": c.key[answer],
            "predicted": out["label"], "rule": out["rule"], "confidence": out["confidence"],
            "first_label": out["first_label"], "first_confidence": out["first_confidence"],
            "first_rule": out["first_rule"], "followup_action": f.get("action", ""),
            "snr": q["snr"], "shift_eV": s["shift_eV"], "width_ratio": s["width_ratio"],
            "odd_shape": s["odd_shape"], "nitrogen_present": smp["nitrogen_present"],
        })

    acc, confusion = score(rows)
    if args.followups:
        baseline = baseline_scores("expected_after_followup", "baseline_after_followup")
    else:
        baseline = baseline_scores("expected_label", "baseline_single")
    print_report(acc, confusion, baseline, "With follow-ups" if args.followups else "One measurement")

    misses = [r for r in rows if r["expected"] != r["predicted"]]
    print(f"\nMisses ({len(misses)}):")
    for r in misses:
        print(f"  {r['case_id']} {r['case_type']:<20} {r['expected']:>12} -> {r['predicted']:<12} ({r['rule']})")

    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / ("practice_predictions_followups.csv" if args.followups else "practice_predictions.csv")
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
