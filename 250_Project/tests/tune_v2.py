"""v2 tuning tool: test a change to configs/config_v2.yaml on the 300 PRACTICE cases, with the v2 agents.

Run from the project root:
    python tests/tune_v2.py                                            # v2 config as it is now vs v1
    python tests/tune_v2.py --set v2.line_scan_after_quality_fail=true
    python tests/tune_v2.py --sweep v2.averaged_snr_smoothing_points=0.5,1,1.5
    python tests/tune_v2.py --report      # AFTER tuning: v1 vs v2 on leave-one-map-out and (report-only) exam

Same keep rules as Step 6 (tests/tune_practice.py, reused by import, not copied):
  1. one score goes up and the other does not go down, 2. it helps or ties in at least 4 of 5 folds,
  3. no true Consistent called Distinct and no NEW wrong-Consistent call.
Changes are made in memory only; config_v2.yaml is never written by this tool. The tuning modes (--set, --sweep)
open only practice cases. --report opens all 600 practice + exam cases, but only to REPORT the finished v2;
nothing it prints is used to choose a value. It never touches results/exam_* and never runs tests/run_exam.py.
Like run_practice.py, this is a scorer: it reads the answers, the agents never do.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from agents.common import Case, load_config  # noqa: E402
from agents_v2 import load_config_v2, run_case  # noqa: E402
from tune_practice import (compare, correct, keep_change, make_folds, parse_value, practice_paths,  # noqa: E402
                           predict, print_report, set_value, worst_cell)
import leave_one_map_out as lomo  # noqa: E402

# Leave-one-map-out view B for v2: the grid for change 1's smoothing, picked on 3 maps with the SNR bar at 5.0.
SMOOTHING = "v2.averaged_snr_smoothing_points"
SMOOTHING_GRID = [0.5, 0.75, 1, 1.25, 1.5, 2]


def predict_v2(config, paths=None):
    """Run the v2 agents with follow-ups on a fresh copy of every case (default: the practice cases).

    Returns rows shaped like tune_practice.predict: {case_id: {type, single, followup, expected_single,
    expected_followup}}, so tune_practice's compare and keep_change work on them unchanged.
    """
    rows = {}
    for path in paths or practice_paths():
        c = Case(path)
        out = run_case(c, config, use_followups=True)
        rows[c.case_id] = {
            "type": c.key["case_type"],
            "single": out["first_label"], "followup": out["label"],
            "expected_single": c.key["expected_label"],
            "expected_followup": c.key["expected_label_after_followup"],
        }
    return rows


def parse_v2_value(text):
    """Like tune_practice.parse_value, but 'true', 'false' and 'null' become True, False and None
    (the v2 switches are true/false or null)."""
    words = {"true": True, "false": False, "null": None, "none": None}
    return words[text.lower()] if text.lower() in words else parse_value(text)


def per_type(rows, score):
    """Cases right per case type for one score: {case type: (right, total)}."""
    out = {}
    for r in rows.values():
        right, total = out.get(r["type"], (0, 0))
        out[r["type"]] = (right + (r[score] == r["expected_" + score]), total + 1)
    return dict(sorted(out.items()))


def by_map_table(v1_rows, v2_rows, info):
    """Markdown rows comparing v1 and v2 map by map (cases right, one measurement and after follow-up)."""
    lines = ["| Map | n | v1 one meas. | v2 one meas. | v1 after follow-up | v2 after follow-up |",
             "|---|---|---|---|---|---|"]
    groups = lomo.group_by(info, "world_map")
    for m in sorted(groups) + ["All"]:
        ids = [i for ids in groups.values() for i in ids] if m == "All" else groups[m]
        a, b = lomo.summarise(lomo.subset(v1_rows, ids)), lomo.summarise(lomo.subset(v2_rows, ids))
        lines.append(f"| {m} | {a['n']} | {a['single']} | {b['single']} | {lomo.pct(a['followup'], a['n'])} | "
                     f"{lomo.pct(b['followup'], b['n'])} |")
    return lines


def lomo_view_b(v1_rows, grid_rows, info):
    """True hold-out for change 1: for each map, pick the smoothing on the OTHER 3 maps (lomo.pick_value:
    keep rules 1-3 against v1, then the middle of the best plateau), then score the held-out map.

    grid_rows = {smoothing value: v2 rows on all 600 cases}. If no value is kept, the map keeps v1's rows.
    Returns a list of (map, chosen value or None, plateau, held-out summary).
    """
    by_map = lomo.group_by(info, "world_map")
    out = []
    for held in sorted(by_map):
        train = sorted(i for m, ids in by_map.items() if m != held for i in ids)
        folds = make_folds({i: info[i]["type"] for i in train})
        value, plateau, _ = lomo.pick_value(v1_rows, grid_rows, train, folds)
        rows = grid_rows[value] if value is not None else v1_rows
        out.append((held, value, plateau, lomo.summarise(lomo.subset(rows, by_map[held]))))
    return out


def per_type_compare(v1_rows, v2_rows):
    """Markdown rows: per case type, v1 and v2 cases right (one measurement / after follow-up)."""
    a, b = per_type(v1_rows, "single"), per_type(v2_rows, "single")
    fa, fb = per_type(v1_rows, "followup"), per_type(v2_rows, "followup")
    lines = ["| case type | n | v1 one / after | v2 one / after |", "|---|---|---|---|"]
    for t in a:
        lines.append(f"| {t} | {a[t][1]} | {a[t][0]} / {fa[t][0]} | {b[t][0]} / {fb[t][0]} |")
    return lines


def report_v1_vs_v2():
    """Print v1 vs the finished v2 (config_v2.yaml as saved): practice, leave-one-map-out views A and B,
    and the exam (report-only: the exam was seen before v2 was built, so it is not a clean test)."""
    v2_config = load_config_v2()
    paths = lomo.all_paths()
    info = lomo.load_case_info()
    v1_rows = predict(load_config(), paths)
    v2_rows = predict_v2(v2_config, paths)
    info = {i: dict(info[i], type=v1_rows[i]["type"]) for i in v1_rows}     # only the 600 practice + exam cases
    split = lomo.group_by(info, "split")
    for name in ("practice", "exam"):
        ids = split[name]
        print(f"\n{name.upper()}" + (" (REPORT ONLY: exam seen before v2 was built, not a clean test)"
                                     if name == "exam" else ""))
        print("\n".join(per_type_compare(lomo.subset(v1_rows, ids), lomo.subset(v2_rows, ids))))
        for label, rows in (("v1", v1_rows), ("v2", v2_rows)):
            r = lomo.subset(rows, ids)
            print(f"{label}: one {correct(r, 'single')}/{len(ids)}  after {correct(r, 'followup')}/{len(ids)}  "
                  f"worst {worst_cell(r, 'single') + worst_cell(r, 'followup')}")
    print("\nLEAVE-ONE-MAP-OUT view A (settings as saved; not a true hold-out)")
    print("\n".join(by_map_table(v1_rows, v2_rows, info)))
    print(f"\nLEAVE-ONE-MAP-OUT view B (change 1's smoothing picked on the other 3 maps, bar 5.0, grid {SMOOTHING_GRID})")
    grid = {v: predict_v2(set_value(v2_config, SMOOTHING, v), paths) for v in SMOOTHING_GRID}
    total = [0, 0, 0]
    for held, value, plateau, s in lomo_view_b(v1_rows, grid, info):
        v1s = lomo.summarise(lomo.subset(v1_rows, lomo.group_by(info, "world_map")[held]))
        print(f"| {held} | {s['n']} | chosen {value} (plateau {lomo.span(plateau)}) | one {s['single']} | "
              f"after {s['followup']} (v1 frozen {v1s['followup']}) | worst {s['worst_single'] + s['worst_followup']} |")
        total = [total[0] + s["single"], total[1] + s["followup"], total[2] + s["n"]]
    print(f"| All | {total[2]} | | one {total[0]} | after {total[1]} | |")


def main():
    """Score v1 and the current v2 config on practice, then a --set change (keep or reject) or a --sweep
    (each sweep value is applied on top of any --set changes and compared with the current v2 config)."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", default=[], help="section.name=value (repeatable)")
    ap.add_argument("--sweep", help="section.name=v1,v2,... (one setting, several values)")
    ap.add_argument("--report", action="store_true", help="v1 vs v2 on LOMO and (report-only) exam; no tuning")
    args = ap.parse_args()
    if args.report:
        report_v1_vs_v2()
        return

    v1_rows = predict(load_config())
    base = load_config_v2()
    before = predict_v2(base)
    folds = make_folds({i: r["type"] for i, r in before.items()})
    for name, rows in (("v1", v1_rows), ("v2 now", before)):
        print(f"{name:<7} single {correct(rows, 'single')}/300  followup {correct(rows, 'followup')}/300  "
              f"worst {worst_cell(rows, 'single') + worst_cell(rows, 'followup')}  "
              f"noisy follow-up {per_type(rows, 'followup').get('noisy_spectrum')}")

    config = base
    for item in args.set:
        name, value = item.split("=", 1)
        config = set_value(config, name, parse_v2_value(value))

    if args.set and not args.sweep:
        after = predict_v2(config)
        report = compare(before, after, folds)
        print(f"\nChange: {', '.join(args.set)}")
        print_report(report)
        print(f"per type follow-up before {per_type(before, 'followup')}\n"
              f"per type follow-up after  {per_type(after, 'followup')}")
        keep, reasons = keep_change(report)
        print(("KEEP" if keep else "REJECT") + ": " + " ".join(reasons))

    if args.sweep:
        name, values = args.sweep.split("=", 1)
        print(f"\nSweep {name}" + (f" (on top of {', '.join(args.set)})" if args.set else ""))
        for v in values.split(","):
            report = compare(before, predict_v2(set_value(config, name, parse_v2_value(v))), folds)
            keep, reasons = keep_change(report)
            s, f = report["single"], report["followup"]
            print(f"  {v:>8}: single {s['after']:>3}  followup {f['after']:>3}  folds {f['folds_after']}"
                  f"  worst {s['worst_cell'] + f['worst_cell']}  new wrong-C "
                  f"{s['new_wrong_consistent'] + f['new_wrong_consistent'] or '-'}  {'KEEP' if keep else 'reject'}")

if __name__ == "__main__":
    main()
