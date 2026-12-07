"""Compare agent versions side by side on practice, exam and Boundary cases. Report only: nothing is tuned here.

Run from the project root (with .venv active):
    python tests/compare_configs.py

Systems compared:
    v1 frozen        agents/    + configs/config.yaml            (the exam result 291/300 came from this)
    v1 no strong     agents/    + configs/config_no_strong.yaml  (Step 6 strong-left-shift rule undone)
    v2               agents_v2/ + configs/config_v2.yaml         (built after the exam, tuned on practice only)

Exam and Boundary numbers for anything except "v1 frozen" are NOT a clean test: they were made after the exam was seen.
Like run_practice.py this is a scorer: it may read the answer key, the agents never do.
Writes results/compare_configs.md.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from run_boundary import load_boundary_cases, load_config_file, predict_with  # noqa: E402
from run_practice import load_cases, score  # noqa: E402

SYSTEMS = [  # (name, agent version, config file)
    ("v1 frozen", "v1", "configs/config.yaml"),
    ("v1 no strong rule", "v1", "configs/config_no_strong.yaml"),
    ("v2", "v2", "configs/config_v2.yaml"),
]
SETS = ["practice", "exam", "boundary"]


def load_set(name):
    """Fresh Case objects for one case set ("practice", "exam" or "boundary"). Fresh matters: follow-ups use up a case's budget."""
    return load_boundary_cases() if name == "boundary" else load_cases(name)


def run_v2(cases, config):
    """Run the v2 agents (agents_v2.run_case) with follow-ups on, one row per case in the same shape as run_practice rows."""
    from agents_v2 import run_case
    rows = []
    for c in cases:
        out = run_case(c, config, use_followups=True)
        rows.append({"case_id": c.case_id, "case_type": c.key["case_type"],
                     "first_label": out["first_label"], "predicted": out["label"],
                     "expected_label": c.key["expected_label"],
                     "expected_label_after_followup": c.key["expected_label_after_followup"]})
    return rows


def run_system(version, config, cases):
    """Run one system ("v1" or "v2") on a list of cases and return the prediction rows."""
    return predict_with(cases, config) if version == "v1" else run_v2(cases, config)


def wrong_distinct(rows, predicted_key, expected_key):
    """How many spots were called Distinct when the answer key says something else (the costly mistake)."""
    return sum(r[predicted_key] == "Distinct" and r[expected_key] != "Distinct" for r in rows)


def summarise(rows):
    """Right answers and wrong-Distinct counts for one measurement and after follow-up, overall and per case type."""
    one, _ = score(rows, "expected_label", "first_label")
    after, _ = score(rows, "expected_label_after_followup", "predicted")
    return {"one": one, "after": after,
            "wrong_distinct_one": wrong_distinct(rows, "first_label", "expected_label"),
            "wrong_distinct_after": wrong_distinct(rows, "predicted", "expected_label_after_followup")}


def cell(right_total):
    """Format (right, total) as 'right/total (pct%)'."""
    right, total = right_total
    return f"{right}/{total} ({100 * right / total:.1f}%)"


def markdown(results):
    """Build the Markdown report from {(system, set): summary}."""
    lines = ["# Agent versions compared (report only)", "",
             "Only **v1 frozen** on the exam is the clean, run-once result. Every other exam or Boundary number was made "
             "after the exam was seen, so read it as a diagnosis, not a test score.", "",
             "| System | Set | One measurement | After follow-up | Wrong Distinct (one / after) |",
             "|---|---|---|---|---|"]
    for (system, name), s in results.items():
        lines.append(f"| {system} | {name} | {cell(s['one']['ALL'])} | {cell(s['after']['ALL'])} | "
                     f"{s['wrong_distinct_one']} / {s['wrong_distinct_after']} |")
    lines += ["", "## Per case type, after follow-up", ""]
    types = sorted({t for s in results.values() for t in s["after"] if t != "ALL"})
    lines += ["| System | Set | " + " | ".join(types) + " |", "|---|---|" + "---|" * len(types)]
    for (system, name), s in results.items():
        cells = [f"{s['after'][t][0]}/{s['after'][t][1]}" if t in s["after"] else "-" for t in types]
        lines.append(f"| {system} | {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main():
    """Run every system on every set, print the summary table and save results/compare_configs.md."""
    results = {}
    for system, version, path in SYSTEMS:
        config = load_config_file(path)
        for name in SETS:
            results[(system, name)] = summarise(run_system(version, config, load_set(name)))
            s = results[(system, name)]
            print(f"{system:18s} {name:9s} one {cell(s['one']['ALL']):>17s}  after {cell(s['after']['ALL']):>17s}  "
                  f"wrong Distinct {s['wrong_distinct_one']}/{s['wrong_distinct_after']}")
    out = ROOT / "results" / "compare_configs.md"
    out.write_text(markdown(results))
    print(f"Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
