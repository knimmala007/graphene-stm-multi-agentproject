"""Scorecard: how each agent does, and whether we are REALLY better than the baseline. A scorer (reads answers).

Run from the project root:
    python tests/compare_with_baseline.py

What it does
1. Runs every agent on the 300 PRACTICE cases and checks each one against the answer key:
     Quality       should fail exactly the cases whose true single-measurement SNR is below 5
     Spectroscopy  measured shift within uncertainty_eV (0.02) of the true second-resonance shift
     Sample        nitrogen_present should match whether the case really has an XPS nitrogen peak
     Measurement   of the cases it worked on, how many ended on the right after-follow-up label
     Orchestrator  final label, one measurement and after follow-up
2. Saves the practice summary with both confusion tables (results/practice_summary.txt and .json).
3. Compares us with the baseline CASE BY CASE (McNemar test) on practice, and on the exam using the SAVED
   results/exam_predictions.csv only: the exam is never run again.
4. Saves results/agent_scorecard.txt and results/baseline_comparison.txt.
"""
import csv
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from agents.common import load_config  # noqa: E402
from run_exam import make_summary, summary_text  # noqa: E402
from run_practice import baseline_scores, load_cases, predict  # noqa: E402

RESULTS = ROOT / "results"
SCORES = [("one_measurement", "first_label", "expected_label", "baseline_single"),
          ("after_followup", "predicted", "expected_label_after_followup", "baseline_after_followup")]


def paired_counts(ours, baseline):
    """Count cases by who got them right. ours/baseline are {case_id: True/False} for the same cases.

    Returns {both_right, only_ours, only_baseline, both_wrong}. Only the two 'only' cells tell the systems apart.
    """
    counts = {"both_right": 0, "only_ours": 0, "only_baseline": 0, "both_wrong": 0}
    for cid, mine in ours.items():
        theirs = baseline[cid]
        key = ("both_right" if theirs else "only_ours") if mine else ("only_baseline" if theirs else "both_wrong")
        counts[key] += 1
    return counts


def mcnemar_p(only_ours, only_baseline):
    """Exact McNemar test: if the two systems were equally good, how likely is a split this lopsided?

    Under 'equally good', each disagreement is a coin flip. A small p (below 0.05) means the difference is real.
    """
    n = only_ours + only_baseline
    return 1.0 if n == 0 else float(binomtest(only_ours, n, 0.5).pvalue)


def baseline_rows(split):
    """{case_id: row} from data/validation/baseline_predictions.csv for one split."""
    with open(ROOT / "data" / "validation" / "baseline_predictions.csv") as f:
        return {r["case_id"]: r for r in csv.DictReader(f) if r["split"] == split}


def compare(rows, split):
    """Paired comparison with the baseline for both scores. rows = our prediction rows (dicts)."""
    base = baseline_rows(split)
    out = {}
    for name, ours_col, answer_col, base_col in SCORES:
        ours = {r["case_id"]: r[ours_col] == r[answer_col] for r in rows}
        theirs = {cid: base[cid][base_col] == r[answer_col] for cid, r in ((r["case_id"], r) for r in rows)}
        counts = paired_counts(ours, theirs)
        counts["p_value"] = mcnemar_p(counts["only_ours"], counts["only_baseline"])
        counts["ours"], counts["baseline"] = sum(ours.values()), sum(theirs.values())
        out[name] = counts
    return out


def agent_scorecard(cases, config):
    """Score each agent on its own job against the answer key. Returns {agent: (right, total, note)}."""
    from agents.quality.quality import quality_agent
    from agents.sample.sample import sample_agent
    from agents.spectroscopy.spectroscopy import spectroscopy_agent

    tol = config["spectroscopy"]["uncertainty_eV"]
    q = s = n = s_total = 0
    for c in cases:
        k = c.key
        q += quality_agent(c, config)["passed"] == (k["snr_single"] >= 5.0)
        shift = spectroscopy_agent(c, config)["shift_eV"]
        if k["case_type"] != "noisy_spectrum":            # noisy cases: Quality already says "do not trust"
            s_total += 1
            s += shift is not None and abs(shift - k["true_second_resonance_shift_eV"]) <= tol
        n += sample_agent(c, config)["nitrogen_present"] == (k["xps_n_peak_amplitude"] > 0)
    return {
        "quality": (q, len(cases), "pass/fail matches true SNR >= 5"),
        "spectroscopy": (s, s_total, f"shift within {tol} eV of the true shift (noisy cases left out)"),
        "sample": (n, len(cases), "nitrogen found = the case really has an XPS N peak"),
    }


def measurement_score(rows):
    """Of the cases where the Measurement agent spent budget, how many ended on the right after-follow-up label."""
    worked = [r for r in rows if r["followup_action"] in ("remeasure", "line_scan")]
    right = sum(r["predicted"] == r["expected_label_after_followup"] for r in worked)
    return right, len(worked)


def comparison_text(split, result):
    """Plain-English table of the paired comparison."""
    lines = [f"\n{split.upper()}: us vs baseline, case by case"]
    for name, c in result.items():
        verdict = "REAL difference (p < 0.05)" if c["p_value"] < 0.05 else "could be chance (p >= 0.05)"
        lines.append(f"  {name:<16} ours {c['ours']}/300  baseline {c['baseline']}/300  "
                     f"only we right {c['only_ours']:>2}  only baseline right {c['only_baseline']:>2}  "
                     f"both wrong {c['both_wrong']:>2}  McNemar p = {c['p_value']:.2g}  -> {verdict}")
    return "\n".join(lines)


def main():
    """Build the scorecard, save the practice summary, and compare with the baseline on practice and exam."""
    RESULTS.mkdir(exist_ok=True)
    config = load_config()

    # 1. Agents on their own jobs (practice only)
    card = agent_scorecard(load_cases("practice"), config)
    rows = predict(load_cases("practice"), config, followups=True)    # fresh cases: budgets unused
    m_right, m_total = measurement_score(rows)
    card["measurement"] = (m_right, m_total, "right after-follow-up label on cases where it spent budget")
    for name, col, ans in (("orchestrator (one measurement)", "first_label", "expected_label"),
                           ("orchestrator (after follow-up)", "predicted", "expected_label_after_followup")):
        card[name] = (sum(r[col] == r[ans] for r in rows), len(rows), "final label")
    card_text = "AGENT SCORECARD (300 practice cases, checked against the answer key)\n"
    card_text += f"{'agent':<32}{'right':>7}{'missed':>8}{'total':>7}   what is checked\n"
    for name, (right, total, note) in card.items():
        card_text += f"{name:<32}{right:>7}{total - right:>8}{total:>7}   {note}\n"
    (RESULTS / "agent_scorecard.txt").write_text(card_text)
    print(card_text)

    # 2. Practice summary with both confusion tables
    baselines = {"one_measurement": baseline_scores("practice", "expected_label", "baseline_single"),
                 "after_followup": baseline_scores("practice", "expected_after_followup", "baseline_after_followup")}
    summary = make_summary(rows, baselines, "practice (frozen config)")
    (RESULTS / "practice_summary.json").write_text(json.dumps(summary, indent=2))
    text = summary_text(summary).replace("EXAM (", "PRACTICE (")
    (RESULTS / "practice_summary.txt").write_text(text)

    # 3. Case-by-case comparison with the baseline
    with open(RESULTS / "exam_predictions.csv") as f:
        exam_rows = list(csv.DictReader(f))
    comp = comparison_text("practice", compare(rows, "practice")) + "\n" + \
        comparison_text("exam", compare(exam_rows, "exam"))
    comp += ("\n\nPractice was used to tune the thresholds, so its gap is partly fitted. The exam (never tuned on,"
             "\nrun once) is the fair comparison.\n")
    (RESULTS / "baseline_comparison.txt").write_text(comp)
    print(comp)
    print("Saved results/agent_scorecard.txt, practice_summary.txt/.json, baseline_comparison.txt")


if __name__ == "__main__":
    main()
