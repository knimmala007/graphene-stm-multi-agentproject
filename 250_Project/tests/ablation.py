"""Ablation table: how much does each agent add? A scorer (it reads the answers). Agent code is NOT changed.

Run from the project root:
    python tests/ablation.py

How it works
1. Runs the real agents (Orchestrator with follow-ups switched on, through run_practice.predict) on both
   splits, once with the frozen config and once per "variant". A variant switches ONE piece off, without
   touching agent code, in one of two ways:
     - a config override made in memory (copy.deepcopy of the frozen config), for example removing
       strong_left_shift_eV switches the strong-left-shift rule off (orchestrator.py reads it with .get);
     - a budget limit on a fresh Case (remeasures_left or scans_left set to 0), so the Measurement agent
       finds that follow-up already spent and does nothing for it.
2. Growing rule sets ("levels"):
     Level 1   shift only                 Spectroscopy agent's shift alone (re-applied here in the scorer)
     Level 2   + width                    Distinct also needs a narrower peak (scorer)
     Level 2q  + quality                  level 2, but a spot that failed the Quality agent is Inconclusive (scorer)
     Level 3a  + XPS                      Orchestrator's real first label with the strong-left-shift rule removed
     Level 3b  + strong-left-shift rule   Orchestrator's real first label (frozen config = old "level 3")
     Level 4r  + re-measures only         real final label with the line scan hidden
     Level 4s  + line scan only           real final label with the re-measures hidden
     Level 4   + full follow-up           real final label (adds the Measurement agent)
   Levels 1 to 3b are scored against expected_label (the answer for ONE measurement); levels 4r, 4s and 4
   against expected_label_after_followup. "Level 3b vs after-follow-up key" scores level 3b against the
   after-follow-up key, so the follow-up gain can be read like-for-like.
3. Leave-one-agent-out: the full system (level 4) with ONE piece switched off (see LEAVE_OUT), scored for
   one measurement and after follow-up.
4. Checks the frozen results match the saved prediction files, then writes results/ablation.md.

The exam split is report-only: nothing here is tuned, and results/exam_* files are only read.
"""
import copy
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
    ("level3a", "3a. + XPS (no strong-left-shift rule)", "expected_label"),
    ("level3", "3b. + strong-left-shift rule (full first call)", "expected_label"),
    ("level4r", "4r. + follow-up: re-measures only", "expected_label_after_followup"),
    ("level4s", "4s. + follow-up: line scan only", "expected_label_after_followup"),
    ("level4", "4. + full follow-up", "expected_label_after_followup"),
    ("level3", "3b vs after-follow-up key (no follow-up)", "expected_label_after_followup"),
]

# A value that switches a threshold test off: every number is below HUGE and above -HUGE.
HUGE = 1e9

# Variants: name -> (config overrides {dotted name: value, None = remove the setting}, keep re-measures, keep line scan)
VARIANTS = {
    "no_strong": ({"spectroscopy.strong_left_shift_eV": None}, True, True),
    "remeasure_only": ({}, True, False),
    "line_scan_only": ({}, False, True),
    "no_quality": ({"quality.min_snr": -HUGE, "quality.max_flat_run_points": HUGE,
                    "measurement.min_snr_after_remeasure": -HUGE}, True, True),
    "no_width": ({"spectroscopy.narrow_peak_width_ratio_below": HUGE}, True, True),
    "no_sample": ({"sample.peak_over_noise_sigma": -HUGE}, True, True),
    "no_odd_shape": ({"spectroscopy.odd_shape_prominence_fraction": HUGE}, True, True),
}

# Leave-one-agent-out rows: (row title, variant name or None = frozen run, score after follow-up with follow-ups on?)
# "- Measurement agent" uses the frozen run's FIRST label for both scores: no follow-up is spent.
LEAVE_OUT = [
    ("Full system (level 4)", None, True),
    ("- Quality agent", "no_quality", True),
    ("- width test", "no_width", True),
    ("- Sample agent (XPS)", "no_sample", True),
    ("- strong-left-shift rule", "no_strong", True),
    ("- odd-shape check", "no_odd_shape", True),
    ("- Measurement agent", None, False),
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


def variant_config(config, overrides):
    """Return a deep copy of config with some settings changed. overrides = {"section.name": value};
    a value of None REMOVES the setting (the agents then treat that rule as switched off)."""
    new = copy.deepcopy(config)
    for dotted, value in overrides.items():
        section, name = dotted.split(".")
        if value is None:
            new[section].pop(name, None)
        else:
            new[section][name] = value
    return new


def limit_budget(case, keep_remeasures=True, keep_line_scan=True):
    """Hide part of a fresh case's follow-up budget (in place) and return the case.

    Setting remeasures_left or scans_left to 0 makes the Measurement agent see that follow-up as already
    spent, so it spends nothing on it. The stored spectra are untouched.
    """
    if not keep_remeasures:
        case.remeasures_left = 0
    if not keep_line_scan:
        case.scans_left = 0
    return case


def run_variant(split, config, variant=None):
    """Run the agents with follow-ups on every case of one split, with one variant applied (None = frozen).

    Loads fresh cases every time, because follow-ups use up a case's budget. Returns run_practice.predict rows.
    """
    if variant is None:
        return predict(load_cases(split), config, followups=True)
    overrides, keep_remeasures, keep_line_scan = VARIANTS[variant]
    cases = [limit_budget(c, keep_remeasures, keep_line_scan) for c in load_cases(split)]
    return predict(cases, variant_config(config, overrides), followups=True)


def add_levels(rows, config, variants):
    """Add the columns level1, level2, level2q, level3a, level3, level4r, level4s and level4 to each row
    (in place) and return rows.

    rows come from the frozen run (run_variant with no variant); variants = {variant name: rows of that run},
    matched to rows by case id. Quality passed = first_rule is not "quality_fail": the Orchestrator checks
    quality before anything else, so that rule fires exactly when the Quality agent failed the spot.
    """
    by_id = {name: {r["case_id"]: r for r in vrows} for name, vrows in variants.items()}
    for r in rows:
        shift, ratio, cid = r["shift_eV"], r["width_ratio"], r["case_id"]
        r["level1"] = shift_only_label(shift, config)
        r["level2"] = shift_width_label(shift, ratio, config)
        r["level2q"] = quality_gated_label(shift, ratio, r["first_rule"] != "quality_fail", config)
        r["level3a"] = by_id["no_strong"][cid]["first_label"]
        r["level3"] = r["first_label"]
        r["level4r"] = by_id["remeasure_only"][cid]["predicted"]
        r["level4s"] = by_id["line_scan_only"][cid]["predicted"]
        r["level4"] = r["predicted"]
    return rows


def leave_out_rows(rows, variants):
    """Leave-one-agent-out scores. Returns a list of (title, one-measurement accuracy, after-follow-up accuracy,
    worst cell one-measurement, worst cell after follow-up). Accuracies are {group: (right, total)}.

    One measurement = first_label vs expected_label; after follow-up = final label vs expected_label_after_followup.
    For "- Measurement agent" the final label is the first label (no follow-up is spent).
    """
    out = []
    for title, variant, with_followup in LEAVE_OUT:
        vrows = rows if variant is None else variants[variant]
        single, c1 = score(vrows, expected_key="expected_label", predicted_key="first_label")
        final_key = "predicted" if with_followup else "first_label"
        after, c2 = score(vrows, expected_key="expected_label_after_followup", predicted_key=final_key)
        out.append((title, single, after, c1[("Consistent", "Distinct")], c2[("Consistent", "Distinct")]))
    return out


def leave_out_markdown(table):
    """Two Markdown tables from leave_out_rows: a summary (overall scores and change from the full system),
    then per case type (cells: one measurement / after follow-up)."""
    full_single, full_after = table[0][1]["ALL"][0], table[0][2]["ALL"][0]
    lines = ["| System | One measurement | change | After follow-up | change | Consistent called Distinct (one / after) |",
             "|---|---|---|---|---|---|"]
    for title, single, after, w1, w2 in table:
        (s, n), a = single["ALL"], after["ALL"][0]
        lines.append(f"| {title} | {s}/{n} | {s - full_single:+d} | {a}/{n} | {a - full_after:+d} | {w1} / {w2} |")
    types = sorted(g for g in table[0][1] if g != "ALL")
    lines += ["", "Per case type (one measurement / after follow-up):", "",
              "| System | " + " | ".join(types) + " |", "|---" * (len(types) + 1) + "|"]
    for title, single, after, _, _ in table:
        cells = [f"{single[t][0]} / {after[t][0]} of {single[t][1]}" for t in types]
        lines.append(f"| {title} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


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

- **Levels 1 to 3b** are scored against `expected_label` (the right answer after ONE measurement).
- **Levels 4r, 4s and 4** are scored against `expected_label_after_followup` (the right answer once the follow-up
  budget is spent). They cannot be compared directly with level 3b, because the answer key is different.
- **"3b vs after-follow-up key"** scores the level 3b label against the after-follow-up key. Compare THIS row
  with levels 4r, 4s and 4 to see what the Measurement agent adds: same answer key, with and without follow-up.
- **Leave one agent out**: the full system with ONE piece switched off. "One measurement" = first call vs
  `expected_label`; "after follow-up" = final call vs `expected_label_after_followup`. "change" is the
  difference from the full system (negative = that piece was helping).
- Per-type cells are right/total. The last column counts the worst mistake: a spot whose answer is
  Consistent but was called Distinct.

## How each piece is switched off (no agent code is changed)

| Row | Method |
|---|---|
| Levels 1, 2, 2q | Simpler rules re-applied in this script to the numbers the frozen agents measured (shift, width ratio, quality pass) |
| 3a / - strong-left-shift rule | `spectroscopy.strong_left_shift_eV` removed from an in-memory copy of the config; `orchestrator.py` reads it with `.get`, so the rule is off |
| 4r. re-measures only | fresh cases with `scans_left = 0`: the Measurement agent sees the line scan as already used |
| 4s. line scan only | fresh cases with `remeasures_left = 0`: the Measurement agent sees the re-measures as already used |
| - Quality agent | `quality.min_snr` and `measurement.min_snr_after_remeasure` set to -1e9 and `quality.max_flat_run_points` to 1e9: every spectrum passes (only the "wrong length / NaN" check is left, and no case fails it) |
| - width test | `spectroscopy.narrow_peak_width_ratio_below` set to 1e9: every peak counts as narrower |
| - Sample agent (XPS) | `sample.peak_over_noise_sigma` set to -1e9: nitrogen always counts as present |
| - odd-shape check | `spectroscopy.odd_shape_prominence_fraction` set to 1e9: no extra bump is ever tall enough |
| - Measurement agent | the frozen run's first label, scored against the after-follow-up key (no follow-up spent) |

No option needed an agent code change, so nothing was added to `agents_v2/` for the ablation.

## Choices made for levels 1, 2 and 2q

- A spot with no fitted peak (no shift) is Inconclusive: there is no number to judge. (No spot in either
  split actually had a failed fit.)
- Levels 1 and 2 do NOT use the Quality agent: they trust the shift even on a noisy spectrum. That lets
  level 2q show what the Quality agent adds on its own.
- Levels 1 and 2 ignore the "odd shape" flag. With the quality check in place it never matters for one
  measurement: every odd-shaped first spectrum also failed quality.

## What each agent contributes

- **Spectroscopy (shift, level 1)** does most of the sorting: 238/300 alone. It cannot tell "no nitrogen" from
  "nitrogen", and it believes noisy spectra.
- **Sample agent (XPS)** is the biggest single loss when removed: -30 on both splits, both scores (every
  doped_missing_xps spot is then called Distinct). Level 3a shows it lifts 2q from 263 to 292 (practice).
- **Strong-left-shift rule** wins back the 8 (practice) / 10 (exam) real doped spots whose peak is not narrower:
  level 3a to 3b, and -8 / -10 when removed.
- **Quality agent** protects the one-measurement call (-15 practice, -19 exam when removed: noisy spectra are
  then trusted). After follow-up it matters less (-6 / -2), because averaging three noisy curves often gives the
  right shift anyway, and the after-follow-up key wants a label for most noisy spots.
- **Measurement agent** is the biggest gain after follow-up (+47 practice, +49 exam over no follow-up). Levels
  4r and 4s split it cleanly: the line scan alone fixes all 30 patch_edge_right, the re-measures alone fix
  17-19 noisy spectra, and neither helps the other's case type. The line scan adds nothing to noisy spectra
  (4s noisy = 2/30, the same as no follow-up), because the agent never spends it after a quality failure.
- **Width test** and **odd-shape check** add nothing here: removing either changes 0 cases on practice. With the
  strong-left-shift rule in place, the width only decides spots that moved left by 0.06-0.08 eV with nitrogen
  present, and no spot in this dataset sits there. Removing the odd-shape check even gains 2 exam cases
  (E0009, E0094, odd-shaped after averaging). Exam evidence cannot be used to change anything.
- **Worst cell.** No row, not even shift only or any leave-one-out, ever called a true Consistent spot Distinct.

## Weakest link

**The SNR check on the averaged spectrum (Quality agent, used by the Measurement agent after re-measuring).** It
causes 17 of the 20 follow-up misses (practice 11/11 are `quality_fail` after averaging, exam 6/9; the other
3 are 2 odd-shape and 1 key-uncertain case, see `check_process_and_misses.md`). The shift in those spots is clear (doped ones -0.10 to -0.23 eV,
at least 3.4 error bars past the line), but the SNR estimate reads low on doped peaks: on the 30 practice noisy
spots the averaged SNR is a median 0.77x the generator's hidden SNR for doped spots and 0.94x for pristine ones.
Smoothing (2 points) cuts the top off the narrower doped peak. The Measurement agent then has no second
chance: after a quality failure it never spends the line scan (`agents/measurement/measurement.py`, ACTIONS).
The v2 experiments (`results/v2_tuning.md`) test both points on practice only.

## Caveat

`expected_label` comes straight from the case type, and the case types were designed around these same rules
(shift, width, XPS, SNR). So the full first call reaching 100% shows the agents reproduce those rules on realistic
curves; it does not prove they are right on a new lab's samples. Spots come from 4 maps and 1 XPS curve.
"""


def main():
    """Run the agents once per case on both splits, check the results, print and save results/ablation.md."""
    config = load_config()
    parts = ["# Ablation: what each agent adds\n",
             "Made by `python tests/ablation.py`. Frozen agents and config.yaml; each variant switches one piece off "
             "in memory. Exam is report-only.\n"]
    for split in ("practice", "exam"):
        rows = run_variant(split, config)
        variants = {name: run_variant(split, config, name) for name in VARIANTS}
        add_levels(rows, config, variants)
        check_sanity(split, rows, ROOT / "results")
        table = markdown_table(ablation_table(rows))
        leave_out = leave_out_markdown(leave_out_rows(rows, variants))
        print(f"\n{split.upper()}\n{table}\n\nLeave one agent out\n{leave_out}")
        parts.append(f"## {split.capitalize()} (300 cases)\n\n### Growing rule sets\n\n{table}\n\n"
                     f"### Leave one agent out\n\n{leave_out}\n")
    parts.append(EXPLANATION)
    out = ROOT / "results" / "ablation.md"
    out.write_text("\n".join(parts))
    print(f"\nSanity checks passed. Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
