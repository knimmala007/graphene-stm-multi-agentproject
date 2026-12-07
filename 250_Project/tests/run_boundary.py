"""Score the agents on the Boundary cases (mixed sites at a doped-patch edge). This is a scorer: it reads the answers.

Run from the project root:
    python tests/run_boundary.py --config configs/config.yaml --out results/boundary_v1.md
    python tests/run_boundary.py --config configs/config_v2.yaml --agents agents_v2 --out results/boundary_v2.md

The right answer for every Boundary case is Inconclusive, both after one measurement and after follow-ups
(the peak moved left a lot and nitrogen is present, but the peak got BROADER, which a single dopant does not do).

It reuses tests/run_practice.py: one predict() run with follow-ups on gives both calls (first_label = one
measurement, predicted = after follow-ups), and score() makes the accuracy and confusion tables.
--agents names the package that holds orchestrator/ and measurement/ (default: agents, the frozen v1).
Writes a plain-English Markdown report to --out.
"""
import argparse
import importlib
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import run_practice  # noqa: E402
from run_practice import LABELS, predict, score  # noqa: E402
from agents.common import Case  # noqa: E402

BOUNDARY_FOLDER = ROOT / "data" / "synthetic_dataset" / "cases" / "boundary"
# (name, column with our answer, column with the true answer)
SCORES = [("One measurement", "first_label", "expected_label"),
          ("After follow-ups", "predicted", "expected_label_after_followup")]


def load_boundary_cases(folder=BOUNDARY_FOLDER):
    """Return every Boundary Case in the folder (B0001.json, B0002.json, ...), sorted by case id."""
    return [Case(p) for p in sorted(Path(folder).glob("B*.json"))]


def load_config_file(path):
    """Read a YAML config file (path relative to the project root, or absolute) into a dictionary."""
    path = Path(path)
    with open(path if path.is_absolute() else ROOT / path) as f:
        return yaml.safe_load(f)


def predict_with(cases, config, package="agents"):
    """Run predict() from run_practice with follow-ups on, using the Orchestrator and Measurement agent of
    `package` (e.g. "agents" or "agents_v2"). Adds each case's map name (from the answer key) to its row."""
    orch = importlib.import_module(f"{package}.orchestrator.orchestrator").orchestrator_agent
    meas = importlib.import_module(f"{package}.measurement.measurement").measurement_agent

    def orchestrator(case, cfg, use_followups=False, measurement=None):
        return orch(case, cfg, use_followups=use_followups, measurement=meas if measurement else None)

    saved = run_practice.orchestrator_agent
    run_practice.orchestrator_agent = orchestrator      # predict() calls this name
    try:
        rows = predict(cases, config, followups=True)
    finally:
        run_practice.orchestrator_agent = saved
    for row, c in zip(rows, cases):
        row["map"] = c.key["world_map"]
    return rows


def rule_counts(rows, rule_key):
    """How many cases each rule decided, e.g. {"distinct_strong": 12, "not_narrow": 40}, largest first."""
    return dict(Counter(r[rule_key] for r in rows).most_common())


def per_map(rows):
    """Per map: {map: {"n": cases, "first_right": right after one measurement, "after_right": right after
    follow-ups, "first_rules": rule counts of the first call}}."""
    out = {}
    for m in sorted({r["map"] for r in rows}):
        sub = [r for r in rows if r["map"] == m]
        out[m] = {"n": len(sub),
                  "first_right": sum(r["first_label"] == r["expected_label"] for r in sub),
                  "after_right": sum(r["predicted"] == r["expected_label_after_followup"] for r in sub),
                  "first_rules": rule_counts(sub, "first_rule")}
    return out


def confusion_markdown(confusion):
    """A 3x3 Markdown table from a {(true, predicted): count} dict (rows = true label, columns = predicted)."""
    lines = ["| true \\ predicted | " + " | ".join(LABELS) + " |", "|---" * (len(LABELS) + 1) + "|"]
    for t in LABELS:
        lines.append(f"| {t} | " + " | ".join(str(confusion[(t, p)]) for p in LABELS) + " |")
    return "\n".join(lines)


def wrong_call_summary(rows):
    """One plain-English sentence naming the rules behind the wrong calls after follow-ups."""
    wrong = [r for r in rows if r["predicted"] != r["expected_label_after_followup"]]
    if not wrong:
        return "Every Boundary case was called right after follow-ups."
    parts = ", ".join(f"{k} {v}" for k, v in rule_counts(wrong, "rule").items())
    return f"{len(wrong)} of {len(rows)} cases were called wrong after follow-ups; the rules behind them: {parts}."


def markdown_report(rows, config_path, package, label=""):
    """Build the plain-English Markdown report: accuracy, confusion, rules fired, per-map table, every case."""
    n = len(rows)
    title = f"{label}: " if label else ""
    out = [f"# Boundary cases, {title}agents package `{package}` with `{config_path}`", "",
           f"{n} Boundary cases (mixed sites at a doped-patch edge), made with "
           "`generate_dataset.py --boundary 60 --boundary-only` (seed 250). The right answer is **Inconclusive** "
           "every time, before and after follow-ups: the peak moved left by 0.06 eV or more and nitrogen is present, "
           "but the peak is broader, not narrower. The rows come from the same 4 maps as practice and exam "
           "(every row, no block split), so this is a new case type, not new data. These thresholds were NOT "
           "tuned on these cases.", ""]
    for title, pred, true in SCORES:
        acc, confusion = score(rows, true, pred)
        right, total = acc["ALL"]
        out += [f"## {title}: {right}/{total} = {right / total:.1%} right", "", confusion_markdown(confusion), ""]
        called_distinct = confusion[("Inconclusive", "Distinct")]
        out += [f"Called Distinct (the costly mistake here): {called_distinct}", ""]
    out += ["## In plain words", "", wrong_call_summary(rows),
            "Rule names are the Orchestrator's (agents/orchestrator/orchestrator.py RULES). distinct_strong means "
            "'peak moved far left and nitrogen is present', and it ignores the width, so it cannot see that a "
            "Boundary peak got broader. not_narrow means 'moved left with nitrogen, but not narrower', the right "
            "call here.", "",
            "## Which rule decided", "", "| rule | first call | after follow-ups |", "|---|---|---|"]
    first, after = rule_counts(rows, "first_rule"), rule_counts(rows, "rule")
    for rule in sorted(set(first) | set(after), key=lambda k: -first.get(k, 0)):
        out.append(f"| {rule} | {first.get(rule, 0)} | {after.get(rule, 0)} |")
    out += ["", "## Per map", "", "| map | cases | right (one measurement) | right (after follow-ups) | first-call rules |",
            "|---|---|---|---|---|"]
    for m, d in per_map(rows).items():
        rules = ", ".join(f"{k} {v}" for k, v in d["first_rules"].items())
        out.append(f"| {m} | {d['n']} | {d['first_right']}/{d['n']} | {d['after_right']}/{d['n']} | {rules} |")
    narrow = sum(r["width_ratio"] is not None and r["width_ratio"] < 0.95 for r in rows)
    out += ["", f"Width ratio as measured by the Spectroscopy agent: {narrow}/{n} cases looked narrower than 0.95.",
            "", "## Every case", "",
            "| case | map | shift (eV) | width ratio | N present | first call (rule) | after follow-ups (rule) |",
            "|---|---|---|---|---|---|---|"]
    for r in rows:
        shift = "" if r["shift_eV"] is None else f"{r['shift_eV']:+.3f}"
        width = "" if r["width_ratio"] is None else f"{r['width_ratio']:.2f}"
        out.append(f"| {r['case_id']} | {r['map']} | {shift} | {width} | {r['nitrogen_present']} | "
                   f"{r['first_label']} ({r['first_rule']}) | {r['predicted']} ({r['rule']}) |")
    return "\n".join(out) + "\n"


def main():
    """Score the chosen agents and config on every Boundary case, print the headline and save the report."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/config.yaml", help="YAML config to give the agents")
    ap.add_argument("--agents", default="agents", help="package with orchestrator/ and measurement/")
    ap.add_argument("--out", default="results/boundary_v1.md", help="where to write the Markdown report")
    ap.add_argument("--label", default="", help='name for the report title, e.g. "frozen v1"')
    args = ap.parse_args()

    cases = load_boundary_cases()
    if not cases:
        sys.exit("No Boundary cases found. Make them first with generate_dataset.py --boundary 60 --boundary-only")
    rows = predict_with(cases, load_config_file(args.config), args.agents)
    for title, pred, true in SCORES:
        acc, confusion = score(rows, true, pred)
        print(f"{title}: {acc['ALL'][0]}/{acc['ALL'][1]}  called Distinct: {confusion[('Inconclusive', 'Distinct')]}")
    print("First-call rules:", rule_counts(rows, "first_rule"))
    out = Path(args.out)
    out = out if out.is_absolute() else ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown_report(rows, args.config, args.agents, args.label))
    print(f"Saved {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")


if __name__ == "__main__":
    main()
