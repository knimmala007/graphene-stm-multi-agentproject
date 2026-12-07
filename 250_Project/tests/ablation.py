"""Ablation table: how much does each agent add? A scorer (it reads the answers). Agent code is NOT changed.

Run from the project root:
    python tests/ablation.py

How it works
1. Runs the real agents ONCE per case (Orchestrator with follow-ups switched on, through run_practice.predict),
   on both splits. Each row keeps the numbers the agents measured: shift, width ratio, the first-call rule,
   the first-call label and the label after follow-up.
2. Applies growing rule sets to those numbers, here in the scorer (thresholds from configs/config.yaml):
     Level 1   shift only                 Spectroscopy agent's shift alone
     Level 2   + width                    Distinct also needs a narrower peak
     Level 2q  + quality                  level 2, but a spot that failed the Quality agent is Inconclusive
     Level 3   + XPS (full first call)    the Orchestrator's real first label (adds the Sample agent)
     Level 4   + follow-up                the Orchestrator's real final label (adds the Measurement agent)
   Levels 1 to 3 are scored against expected_label (the answer for ONE measurement).
   Level 4 is scored against expected_label_after_followup.
   "Level 3 vs after-follow-up key" scores the level 3 label against expected_label_after_followup, so the
   follow-up gain can be read like-for-like (same answer key, with and without the Measurement agent).
3. Checks the results match the saved prediction files, then writes results/ablation.md.

The exam split is report-only: nothing here is tuned, and results/exam_* files are only read.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from agents.common import load_config  # noqa: E402
from run_practice import load_cases, predict, score  # noqa: E402

# (column name, row title, which answer column it is scored against)
LEVELS = [
    ("level1", "1. Shift only", "expected_label"),
    ("level2", "2. + width", "expected_label"),
    ("level2q", "2q. + quality", "expected_label"),
    ("level3", "3. + XPS (full first call)", "expected_label"),
    ("level4", "4. + follow-up", "expected_label_after_followup"),
    ("level3", "3 vs after-follow-up key (no follow-up)", "expected_label_after_followup"),
]

# Expected totals (right answers out of 300) that the script checks before writing anything.
SANITY = {"practice": {"level3": 300, "level4": 289}, "exam": {"level3": 300, "level4": 291}}

# Saved prediction files: (file, column in that file, our column it must equal row-for-row).
SAVED = {
    "practice": [("practice_predictions.csv", "predicted", "level3"),
                 ("practice_predictions_followups.csv", "first_label", "level3"),
                 ("practice_predictions_followups.csv", "predicted", "level4")],
    "exam": [("exam_predictions.csv", "first_label", "level3"),
             ("exam_predictions.csv", "predicted", "level4")],
}


def shift_only_label(shift, config):
    """Level 1: label a spot from its shift alone (eV, negative = moved left).

    |shift| below consistent_if_shift_below_eV -> Consistent; moved left by at least
    distinct_if_left_shift_at_least_eV -> Distinct; anything else (grey zone, right shift) -> Inconclusive.
    No shift (the peak could not be fitted) -> Inconclusive, because there is nothing to judge.
    """
    s = config["spectroscopy"]
    if shift is None:
        return "Inconclusive"
    if abs(shift) < s["consistent_if_shift_below_eV"]:
        return "Consistent"
    if shift <= -s["distinct_if_left_shift_at_least_eV"]:
        return "Distinct"
    return "Inconclusive"


def shift_width_label(shift, ratio, config):
    """Level 2: like level 1, but Distinct also needs a narrower peak (width ratio below
    narrow_peak_width_ratio_below). A left-shifted peak that is not narrower becomes Inconclusive."""
    label = shift_only_label(shift, config)
    if label == "Distinct" and (ratio is None or ratio >= config["spectroscopy"]["narrow_peak_width_ratio_below"]):
        return "Inconclusive"
    return label


def quality_gated_label(shift, ratio, quality_passed, config):
    """Level 2q: level 2, but a spot that failed the Quality agent is Inconclusive (its peaks cannot be trusted)."""
    if not quality_passed:
        return "Inconclusive"
    return shift_width_label(shift, ratio, config)


def add_levels(rows, config):
    """Add the columns level1, level2, level2q, level3 and level4 to each prediction row (in place) and return rows.

    The rows come from run_practice.predict with follow-ups on. Quality passed = first_rule is not
    "quality_fail": the Orchestrator checks quality before anything else, so that rule fires exactly when
    the Quality agent failed the spot.
    """
    for r in rows:
        shift, ratio = r["shift_eV"], r["width_ratio"]
        r["level1"] = shift_only_label(shift, config)
        r["level2"] = shift_width_label(shift, ratio, config)
        r["level2q"] = quality_gated_label(shift, ratio, r["first_rule"] != "quality_fail", config)
        r["level3"] = r["first_label"]
        r["level4"] = r["predicted"]
    return rows


def ablation_table(rows):
    """Score every level. Returns a list of (row title, accuracy dict, worst-cell count), one per entry in LEVELS.

    The accuracy dict is {"ALL" or case type: (right, total)}, as run_practice.score gives it. The worst
    cell counts spots whose answer is Consistent but were called Distinct.
    """
    table = []
    for column, title, answer in LEVELS:
        acc, confusion = score(rows, expected_key=answer, predicted_key=column)
        table.append((title, acc, confusion[("Consistent", "Distinct")]))
    return table


def check_sanity(split, table_rows, saved_dir):
    """Stop the script (AssertionError) if level 3 or 4 totals differ from the known results, or if their labels
    differ from the saved prediction CSVs row-for-row. table_rows are the rows after add_levels."""
    for column, expected_right in SANITY[split].items():
        answer = "expected_label" if column == "level3" else "expected_label_after_followup"
        right = sum(r[column] == r[answer] for r in table_rows)
        assert right == expected_right, f"{split} {column}: {right}/300, expected {expected_right}/300"
    for filename, saved_column, our_column in SAVED[split]:
        with open(Path(saved_dir) / filename) as f:
            saved = {row["case_id"]: row[saved_column] for row in csv.DictReader(f)}
        ours = {r["case_id"]: r[our_column] for r in table_rows}
        assert ours == saved, f"{split} {our_column} does not match {filename} column {saved_column}"


def markdown_table(table):
    """Turn the result of ablation_table into a Markdown table: rows = levels, columns = overall,
    each case type (alphabetical) and the worst cell."""
    types = sorted(g for g in table[0][1] if g != "ALL")
    lines = ["| Level | Overall | " + " | ".join(types) + " | Consistent called Distinct |",
             "|---" * (len(types) + 3) + "|"]
    for title, acc, worst in table:
        right, total = acc["ALL"]
        cells = [f"{acc[t][0]}/{acc[t][1]}" for t in types]
        lines.append(f"| {title} | {right}/{total} ({right / total:.1%}) | " + " | ".join(cells) + f" | {worst} |")
    return "\n".join(lines)


EXPLANATION = """\
## How to read the tables

- **Levels 1, 2, 2q and 3** are scored against `expected_label` (the right answer after ONE measurement).
- **Level 4** is scored against `expected_label_after_followup` (the right answer once the follow-up budget
  is spent). It cannot be compared directly with level 3, because the answer key is different.
- **"3 vs after-follow-up key"** scores the level 3 label against the after-follow-up key. Compare THIS row
  with level 4 to see what the Measurement agent adds: same answer key, with and without follow-up.
- Per-type cells are right/total. The last column counts the worst mistake: a spot whose answer is
  Consistent but was called Distinct.
- All levels use the same single run of the real agents; levels 1, 2 and 2q only re-apply simpler rules
  to the numbers the agents measured. Thresholds come from `configs/config.yaml`.

## Choices made for levels 1, 2 and 2q

- A spot with no fitted peak (no shift) is Inconclusive: there is no number to judge. (No spot in either
  split actually had a failed fit.)
- Levels 1 and 2 do NOT use the Quality agent: they trust the shift even on a noisy spectrum. That is what
  "spectroscopy only" really means, and it lets level 2q show what the Quality agent adds on its own.
- Levels 1 and 2 ignore the "odd shape" flag. With the quality check in place (levels 2q to 4) it never
  matters here: every odd-shaped spot also failed quality.
- Level 2q uses the Quality agent's result as the Orchestrator saw it (first rule = quality_fail).
- Level 3 is the Orchestrator's real first label, not a copy of its rules. On top of 2q it adds the Sample
  agent (XPS nitrogen check) and the strong-left-shift rule, which needs nitrogen to be present.

## What each agent adds

- **Level 1, shift only (Spectroscopy agent).** The shift alone already sorts pristine and doped spots, but
  it calls every far-left shift Distinct, even with no nitrogen in the sample (doped_missing_xps), and it
  believes noisy spectra.
- **Level 2, + width.** Asking for a narrower peak removes some wrong Distinct calls, but it also throws away
  real doped spots whose peak is not narrower (the peak width is a noisy measure).
- **Level 2q, + quality (Quality agent).** Noisy spectra become Inconclusive instead of being trusted. This
  fixes the noisy_spectrum type for one measurement.
- **Level 3, + XPS (Sample agent).** Distinct now needs nitrogen in the XPS curve. This fixes
  doped_missing_xps, and the strong-left-shift rule (big shift + nitrogen) wins back the doped spots the width
  test lost. This is the full first call.
- **Level 4, + follow-up (Measurement agent).** Re-measures and line scans turn many Inconclusive first calls
  into a firm label. Compare it with the "3 vs after-follow-up key" row: the difference is what the follow-up
  budget buys. Line scans fix patch_edge_right (0/30 to 30/30) and re-measures fix most noisy spectra. The
  remaining misses are noisy spectra where the averaged repeats still do not settle it.
- **Worst cell.** No level ever called a true Consistent spot Distinct, not even shift only: in this dataset
  the agents' extra checks fix missed or over-confident calls, not that mistake.

## Caveat

`expected_label` comes straight from the case type, and the case types were designed around these same rules
(shift, width, XPS, SNR). So the full first call reaching 100% shows the agents reproduce those rules on realistic
curves; it does not prove they are right on a new lab's samples. Spots come from 4 maps and 1 XPS curve.
"""


def main():
    """Run the agents once per case on both splits, check the results, print and save results/ablation.md."""
    config = load_config()
    parts = ["# Ablation: what each agent adds\n",
             "Made by `python tests/ablation.py`. One run of the frozen agents per case; exam is report-only.\n"]
    for split in ("practice", "exam"):
        rows = add_levels(predict(load_cases(split), config, followups=True), config)
        check_sanity(split, rows, ROOT / "results")
        table = markdown_table(ablation_table(rows))
        print(f"\n{split.upper()}\n{table}")
        parts.append(f"## {split.capitalize()} (300 cases)\n\n{table}\n")
    parts.append(EXPLANATION)
    out = ROOT / "results" / "ablation.md"
    out.write_text("\n".join(parts))
    print(f"\nSanity checks passed. Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
