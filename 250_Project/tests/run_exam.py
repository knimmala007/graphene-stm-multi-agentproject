"""Step 7: run the FROZEN agents ONCE on the 300 EXAM cases. This is a scorer: it may read the answers.

Run from the project root, only after the "Freeze thresholds before exam" commit:
    python tests/run_exam.py

One Orchestrator run per case gives both scores:
    first_label  = the call after one measurement   (scored against expected_label)
    label        = the call after follow-ups        (scored against expected_label_after_followup)

It refuses to run (and exits with an error) if:
    - results/exam_predictions.csv already exists (the exam is run only once),
    - configs/config.yaml or agents/ has uncommitted changes,
    - the last commit that touched configs/config.yaml is not "Freeze thresholds before exam".

Writes results/exam_predictions.csv, results/exam_summary.txt and results/exam_summary.json.
After seeing the exam result, do not change any thresholds.
"""
import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from agents.common import load_config  # noqa: E402
from run_practice import LABELS, baseline_scores, load_cases, predict, print_report, score, write_rows  # noqa: E402

FREEZE_MESSAGE = "Freeze thresholds before exam"
PREDICTIONS = "exam_predictions.csv"

# The two scores: (name, column with our answer, column with the true answer, baseline columns in the CSV).
SCORES = [
    ("one_measurement", "first_label", "expected_label", ("expected_label", "baseline_single")),
    ("after_followup", "predicted", "expected_label_after_followup",
     ("expected_after_followup", "baseline_after_followup")),
]


def run_git(args):
    """Run one git command from the project root and return what it printed (stripped)."""
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def check_ready(out_dir, git_runner=run_git):
    """Return a list of reasons the exam must NOT run yet (an empty list means it is safe to run).

    git_runner is a function that takes a list of git arguments and returns git's output as text;
    tests pass a fake one so no real git command is needed.
    """
    problems = []
    if (Path(out_dir) / PREDICTIONS).exists():
        problems.append(f"{PREDICTIONS} already exists: the exam has already been run once.")
    if git_runner(["status", "--porcelain", "configs/config.yaml", "agents/"]).strip():
        problems.append("configs/config.yaml or agents/ has uncommitted changes: commit or undo them first.")
    subject = git_runner(["log", "-1", "--format=%s", "--", "configs/config.yaml"]).strip()
    if subject != FREEZE_MESSAGE:
        problems.append(f"Last config commit is {subject!r}, not {FREEZE_MESSAGE!r}: freeze the config first.")
    return problems


def make_summary(rows, baselines, freeze_hash):
    """Build the summary dict for both scores: accuracy, per-type accuracy, confusion table, worst cell.

    baselines is {score name: {group: baseline accuracy}} (see baseline_scores). The confusion table is
    stored as {true label: {predicted label: count}} so it can be saved as JSON.
    """
    summary = {"freeze_commit": freeze_hash, "n_cases": len(rows), "scores": {}}
    for name, predicted_key, expected_key, _ in SCORES:
        acc, confusion = score(rows, expected_key=expected_key, predicted_key=predicted_key)
        summary["scores"][name] = {
            "accuracy": {g: {"right": r, "total": t, "fraction": r / t} for g, (r, t) in acc.items()},
            "baseline": baselines[name],
            "confusion": {t: {p: confusion[(t, p)] for p in LABELS} for t in LABELS},
            "worst_cell_consistent_called_distinct": confusion[("Consistent", "Distinct")],
        }
    return summary


def summary_text(summary):
    """Turn the summary dict into the same printed report as run_practice.py, once per score."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        print(f"EXAM ({summary['n_cases']} cases), frozen config at commit {summary['freeze_commit']}")
        for name, title in (("one_measurement", "One measurement"), ("after_followup", "With follow-ups")):
            s = summary["scores"][name]
            acc = {g: (v["right"], v["total"]) for g, v in s["accuracy"].items()}
            confusion = {(t, p): n for t, row in s["confusion"].items() for p, n in row.items()}
            print_report(acc, confusion, s["baseline"], title)
    return buffer.getvalue()


def write_summary(summary, out_dir):
    """Save the summary as exam_summary.json and exam_summary.txt in out_dir. Returns the text."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "exam_summary.json").write_text(json.dumps(summary, indent=2))
    text = summary_text(summary)
    (out_dir / "exam_summary.txt").write_text(text)
    return text


def main(out_dir=ROOT / "results", git_runner=run_git):
    """Check the guard, run the exam once, save predictions and summaries. Returns the exit code."""
    problems = check_ready(out_dir, git_runner)
    if problems:
        print("Refusing to run the exam:")
        for p in problems:
            print(f"  - {p}")
        return 1

    freeze_hash = git_runner(["log", "-1", "--format=%H", "--", "configs/config.yaml"]).strip()
    rows = predict(load_cases("exam"), load_config(), followups=True)  # fresh Case per case, one run each
    baselines = {name: baseline_scores("exam", *columns) for name, _, _, columns in SCORES}
    summary = make_summary(rows, baselines, freeze_hash)

    write_rows(rows, Path(out_dir) / PREDICTIONS)
    print(write_summary(summary, out_dir))
    print(f"Saved {PREDICTIONS}, exam_summary.txt and exam_summary.json in {Path(out_dir).name}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
