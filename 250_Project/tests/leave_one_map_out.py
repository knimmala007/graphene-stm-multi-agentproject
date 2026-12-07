"""Leave-one-map-out check (Step 9, harder test). Writes results/leave_one_map_out.md.

Run from the project root:
    python tests/leave_one_map_out.py

Every case comes from one of 4 STM maps (4b, 5b, 5c, 7c). The practice/exam split cuts each map into
alternating 0.4 nm blocks, so exam rows sit next to practice rows. This script asks: does the method still
work on a map it has never seen?

View A (frozen config): run the frozen agents on all 600 cases and report the score map by map.
    NOT a true hold-out: the frozen thresholds were tuned on practice rows of all 4 maps.
View B (true hold-out of the two Step 6 values): for each map, pick strong_left_shift_eV and
    min_snr_after_remeasure using ONLY the other 3 maps, then score the held-out map with those values.

All config changes are made in memory (copies of the config). configs/config.yaml is never written.
View B uses exam-split cases of the training maps. It is a separate experiment: the frozen exam result
(results/exam_*) is not touched and nothing here changes it. Like run_practice.py, this is scorer code:
it reads the answer key, the agents never do.
"""
import copy
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.common import load_config  # noqa: E402
from tests.tune_practice import compare, keep_change, make_folds, predict, set_value  # noqa: E402

CASES = ROOT / "data" / "synthetic_dataset" / "cases"
MANIFEST = ROOT / "data" / "synthetic_dataset" / "manifest.csv"
REPORT = ROOT / "results" / "leave_one_map_out.md"

STRONG = "spectroscopy.strong_left_shift_eV"
SNR = "measurement.min_snr_after_remeasure"
# Grids: same ranges Step 6 looked at. 0.08 and 4.7 (the frozen values) are on the grids.
STRONG_GRID = [0.065, 0.07, 0.075, 0.08, 0.085, 0.09, 0.095, 0.10, 0.105, 0.11, 0.115, 0.12]
SNR_GRID = [4.5, 4.55, 4.6, 4.65, 4.7, 4.75, 4.8, 4.85, 4.9, 4.95, 5.0]
SCORES = ("single", "followup")


# ----------------------------------------------------------------------------- loading and grouping
def all_paths():
    """Every case file of both splits (300 practice + 300 exam), sorted by case id."""
    return sorted(CASES.glob("practice/*.json")) + sorted(CASES.glob("exam/*.json"))


def load_case_info(path=MANIFEST):
    """Read the manifest and return {case_id: {"split": ..., "world_map": ...}} for every case."""
    with open(path) as f:
        return {row["case_id"]: {"split": row["split"], "world_map": row["world_map"]} for row in csv.DictReader(f)}


def group_by(info, field):
    """Group case ids by one manifest field (e.g. "world_map" or "split"). Returns {value: sorted list of ids}."""
    groups = defaultdict(list)
    for cid in sorted(info):
        groups[info[cid][field]].append(cid)
    return dict(groups)


def subset(rows, ids):
    """Only the prediction rows whose case id is in ids."""
    return {i: rows[i] for i in ids}


# ----------------------------------------------------------------------------- scoring a group of cases
def summarise(rows):
    """Score a group of prediction rows (from tune_practice.predict).

    Returns n, cases right for each score, the worst cell (true Consistent called Distinct) for each score,
    and per case type {type: {"n", "single", "followup"}} (cases right).
    """
    out = {"n": len(rows), "per_type": defaultdict(Counter)}
    for score in SCORES:
        out[score] = sum(r[score] == r["expected_" + score] for r in rows.values())
        out["worst_" + score] = sum(r["expected_" + score] == "Consistent" and r[score] == "Distinct"
                                    for r in rows.values())
    for r in rows.values():
        t = out["per_type"][r["type"]]
        t["n"] += 1
        for score in SCORES:
            t[score] += r[score] == r["expected_" + score]
    out["per_type"] = {k: dict(v) for k, v in sorted(out["per_type"].items())}
    return out


def split_totals(rows, info):
    """Add up the per-map scores by split: {split: (single right, follow-up right, n)}.

    Each case is counted once through its map, then the counts are summed per split. This is what the
    sanity check compares with the saved results.
    """
    totals = defaultdict(lambda: [0, 0, 0])
    for ids in group_by(info, "world_map").values():
        for cid in ids:
            t = totals[info[cid]["split"]]
            t[0] += rows[cid]["single"] == rows[cid]["expected_single"]
            t[1] += rows[cid]["followup"] == rows[cid]["expected_followup"]
            t[2] += 1
    return {split: tuple(v) for split, v in totals.items()}


def saved_totals():
    """The saved frozen results: {split: (single right, follow-up right, n)} from results/*_summary.json."""
    out = {}
    for split in ("practice", "exam"):
        with open(ROOT / "results" / f"{split}_summary.json") as f:
            s = json.load(f)["scores"]
        out[split] = (s["one_measurement"]["accuracy"]["ALL"]["right"],
                      s["after_followup"]["accuracy"]["ALL"]["right"],
                      s["one_measurement"]["accuracy"]["ALL"]["total"])
    return out


def check_sanity(computed, saved):
    """Stop with an error if the per-split totals summed over maps differ from the saved results."""
    for split, numbers in saved.items():
        assert computed.get(split) == numbers, (
            f"{split}: summed over maps gives {computed.get(split)}, saved results say {numbers}")


# ----------------------------------------------------------------------------- configs and the grid cache
def config_with(base, strong, snr):
    """Copy of base with the two Step 6 values set. None means "setting removed" (the state before Step 6):
    no strong-shift rule, and the averaged spectrum uses the normal quality.min_snr."""
    config = copy.deepcopy(base)
    for dotted, value in ((STRONG, strong), (SNR, snr)):
        if value is None:
            section, name = dotted.split(".")
            config[section].pop(name, None)
        else:
            config = set_value(config, dotted, value)
    return config


def get_rows(cache, base, paths, strong, snr):
    """Predictions for all cases with (strong, snr), run once and then remembered in cache.

    Each fold only looks at a subset of these rows, so one run of the agents serves all four folds.
    """
    key = (strong, snr)
    if key not in cache:
        start = time.time()
        cache[key] = predict(config_with(base, strong, snr), paths)
        print(f"  ran agents on {len(paths)} cases with strong={strong}, snr={snr} ({time.time() - start:.1f} s)")
    return cache[key]


# ----------------------------------------------------------------------------- the selection rule
def middle(values):
    """The middle item of a sorted list (the lower one of the two middles when the count is even)."""
    values = sorted(values)
    return values[(len(values) - 1) // 2]


def pick_value(before, candidates, train_ids, folds):
    """Choose one grid value using the training cases only.

    before: rows without the change. candidates: {grid value: rows with that value}.
    1. Each value must pass tune_practice.keep_change (rules 1-3) against `before`, on the training cases
       and their 5 folds: it must gain on one score without losing the other, help or tie in 4 of 5 folds,
       call no true Consistent Distinct, and add no new wrong-Consistent call.
    2. Among the kept values, the plateau is those with the most training cases right (one-measurement
       plus follow-up added together).
    3. Pick the middle of the plateau, as Step 6 did.
    Returns (chosen value or None if no value is kept, sorted plateau list, sorted list of kept values).
    """
    b = subset(before, train_ids)
    kept, total = [], {}
    for value, rows in candidates.items():
        r = subset(rows, train_ids)
        report = compare(b, r, folds)
        if keep_change(report)[0]:
            kept.append(value)
            total[value] = report["single"]["after"] + report["followup"]["after"]
    if not kept:
        return None, [], []
    best = max(total.values())
    plateau = sorted(v for v in kept if total[v] == best)
    return middle(plateau), plateau, sorted(kept)


def run_fold(held_map, by_map, info, cache, base, paths, frozen):
    """One leave-one-map-out fold: choose both values on the other 3 maps, then score the held-out map.

    Step 1 picks strong_left_shift_eV starting from the pre-Step-6 config (both settings removed).
    Step 2 picks min_snr_after_remeasure with that strong value in place, as Step 6 did them in that order.
    For the report it also redoes step 2 with the frozen strong value in place (frozen = (strong, snr)),
    so "is the frozen snr inside the plateau?" is answered on equal terms, and records keep_change's
    reasons for the frozen snr value on this fold's training cases.
    """
    frozen_strong, frozen_snr = frozen
    train_ids = sorted(i for m, ids in by_map.items() if m != held_map for i in ids)
    folds = make_folds({i: info[i]["type"] for i in train_ids})

    before = get_rows(cache, base, paths, None, None)
    strong, strong_plateau, strong_kept = pick_value(
        before, {v: get_rows(cache, base, paths, v, None) for v in STRONG_GRID}, train_ids, folds)

    before2 = get_rows(cache, base, paths, strong, None)
    snr, snr_plateau, snr_kept = pick_value(
        before2, {v: get_rows(cache, base, paths, strong, v) for v in SNR_GRID}, train_ids, folds)

    before3 = get_rows(cache, base, paths, frozen_strong, None)
    _, snr_plateau_frozen_strong, _ = pick_value(
        before3, {v: get_rows(cache, base, paths, frozen_strong, v) for v in SNR_GRID}, train_ids, folds)
    frozen_snr_reasons = keep_change(compare(subset(before3, train_ids),
                                             subset(get_rows(cache, base, paths, *frozen), train_ids), folds))[1]

    held = subset(get_rows(cache, base, paths, strong, snr), by_map[held_map])
    train = subset(get_rows(cache, base, paths, strong, snr), train_ids)
    return {"map": held_map, "n_train": len(train_ids), "strong": strong, "strong_plateau": strong_plateau,
            "strong_kept": strong_kept, "snr": snr, "snr_plateau": snr_plateau, "snr_kept": snr_kept,
            "snr_plateau_frozen_strong": snr_plateau_frozen_strong, "frozen_snr_reasons": frozen_snr_reasons,
            "held": summarise(held), "train": summarise(train)}


# ----------------------------------------------------------------------------- the report
def pct(right, n):
    """'right/n (xx.x%)' as text."""
    return f"{right}/{n} ({right / n:.1%})" if n else "0/0"


def span(values):
    """A plateau list as short text: 'none', '0.08' or '0.065-0.12 (12 values)'."""
    if not values:
        return "none"
    if len(values) == 1:
        return f"{values[0]:g}"
    return f"{values[0]:g}-{values[-1]:g} ({len(values)} values)"


def per_type_table(summaries):
    """Markdown table: one row per case type, one column pair per map. summaries = {map: summarise() result}."""
    maps = sorted(summaries)
    types = sorted({t for s in summaries.values() for t in s["per_type"]})
    lines = ["| case type | " + " | ".join(f"{m} one meas. | {m} follow-up" for m in maps) + " |",
             "|---|" + "---|" * (2 * len(maps))]
    for t in types:
        cells = []
        for m in maps:
            p = summaries[m]["per_type"].get(t)
            cells += [f"{p['single']}/{p['n']}", f"{p['followup']}/{p['n']}"] if p else ["-", "-"]
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    return lines


def missing_types(summaries):
    """Plain text listing, per map, the case types that map has no cases of, e.g. '7c has no clean_doped'."""
    types = sorted({t for s in summaries.values() for t in s["per_type"]})
    parts = [f"{m} has no {', '.join(t for t in types if t not in s['per_type'])}"
             for m, s in sorted(summaries.items()) if any(t not in s["per_type"] for t in types)]
    return "; ".join(parts) or "every map has every case type"


def write_report(view_a, totals, saved, folds, frozen, path=REPORT):
    """Write results/leave_one_map_out.md from the view A summaries and the view B fold results."""
    fs, fn = frozen
    L = ["# Leave-one-map-out check", "",
         "Made by `python tests/leave_one_map_out.py`. Every case comes from one of 4 STM maps (4b, 5b, 5c, 7c).",
         "Scores: one measurement = first_label vs expected_label; after follow-up = label vs "
         "expected_label_after_followup. Worst cell = true Consistent called Distinct.", "",
         "## View A: frozen config, score per map", "",
         "**Not a true hold-out: the frozen thresholds were tuned on practice rows of all 4 maps.** "
         "This view only shows whether any one map is harder than the others.", "",
         "| map | n (practice+exam) | one measurement | after follow-up | worst cell (one / follow-up) |",
         "|---|---|---|---|---|"]
    for m, s in sorted(view_a.items()):
        L.append(f"| {m} | {s['n']} | {pct(s['single'], s['n'])} | {pct(s['followup'], s['n'])} | "
                 f"{s['worst_single']} / {s['worst_followup']} |")
    L += ["", "Per case type (cases right / cases):", ""] + per_type_table(view_a)
    L += ["", "Sanity check (passed): summed over the 4 maps, the per-split totals equal the saved results.", "",
          "| split | one measurement (here / saved) | after follow-up (here / saved) | n |", "|---|---|---|---|"]
    for split in ("practice", "exam"):
        L.append(f"| {split} | {totals[split][0]} / {saved[split][0]} | {totals[split][1]} / {saved[split][1]} "
                 f"| {totals[split][2]} |")

    L += ["", "## View B: true hold-out of the two Step 6 values", "",
          "For each map, `strong_left_shift_eV` and `min_snr_after_remeasure` are chosen using ONLY the other "
          "3 maps (their practice + exam cases); then the held-out map is scored with the chosen values. "
          "All other settings stay at the frozen values. Changes are made in memory; config.yaml is not changed.", "",
          "Selection rule (reuses `keep_change` from tests/tune_practice.py):",
          "1. Start from the config as it was before Step 6 (both settings removed).",
          f"2. Try strong_left_shift_eV = {span(STRONG_GRID)}. A value is kept only if keep_change rules 1-3 pass "
          "on the training cases (5 stratified folds of the 3 training maps): it gains on one score without "
          "losing the other, helps or ties in at least 4 of 5 folds, calls no true Consistent Distinct, and adds "
          "no new wrong-Consistent call.",
          "3. The plateau = kept values with the most training cases right (one measurement + follow-up added). "
          "Pick the middle of the plateau (lower middle if the count is even), as Step 6 did.",
          f"4. With that strong value in place, repeat steps 2-3 for min_snr_after_remeasure = {span(SNR_GRID)}.",
          "5. If no value is kept, the setting stays off (shown as 'off').",
          "Adaptation: Step 6 used the practice folder only; here the 'training set' is all cases of 3 maps. "
          "Rules 4-6 of Step 6 (physical reason, at most 3 changes) are owner judgement and are not automated; "
          f"this is why the automatic middle can differ from the frozen {fs:g} (which Step 6 chose for a physical "
          "reason: the generator's doped-row definition).", "",
          "| held-out map | train n | chosen strong (frozen 0.08) | strong plateau | frozen 0.08 in plateau? | "
          "chosen snr (frozen 4.7) | snr plateau | frozen 4.7 in plateau? | snr plateau if strong = 0.08 | "
          "frozen 4.7 in that plateau? |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    show = lambda v: "off" if v is None else f"{v:g}"
    for f in folds:
        L.append(f"| {f['map']} | {f['n_train']} | {show(f['strong'])} | {span(f['strong_plateau'])} | "
                 f"{'yes' if fs in f['strong_plateau'] else 'no'} | {show(f['snr'])} | {span(f['snr_plateau'])} | "
                 f"{'yes' if fn in f['snr_plateau'] else 'no'} | {span(f['snr_plateau_frozen_strong'])} | "
                 f"{'yes' if fn in f['snr_plateau_frozen_strong'] else 'no'} |")
    L += ["", "(The 'snr plateau' column is found with that fold's chosen strong value in place; the last two "
          "columns repeat the search with the frozen strong value 0.08 in place.)", "",
          "Kept values (pass keep_change rules 1-3) and keep_change's verdict on the frozen pair (0.08, 4.7) "
          "against (0.08, snr off), on each fold's training cases:", "",
          "| held-out map | strong values kept | snr values kept | verdict on frozen snr 4.7 |", "|---|---|---|---|"]
    for f in folds:
        L.append(f"| {f['map']} | {', '.join(f'{v:g}' for v in f['strong_kept']) or 'none'} | "
                 f"{', '.join(f'{v:g}' for v in f['snr_kept']) or 'none'} | {' '.join(f['frozen_snr_reasons'])} |")
    L += ["",
          "Held-out score with the chosen values:", "",
          "| held-out map | n | one measurement | after follow-up | worst cell (one / follow-up) | "
          "frozen config on same map (one / follow-up) |", "|---|---|---|---|---|---|"]
    held_sum = Counter()
    for f in folds:
        h, a = f["held"], view_a[f["map"]]
        held_sum.update({"n": h["n"], "single": h["single"], "followup": h["followup"]})
        L.append(f"| {f['map']} | {h['n']} | {pct(h['single'], h['n'])} | {pct(h['followup'], h['n'])} | "
                 f"{h['worst_single']} / {h['worst_followup']} | {a['single']} / {a['followup']} |")
    L.append(f"| **all 4 held-out maps** | {held_sum['n']} | {pct(held_sum['single'], held_sum['n'])} | "
             f"{pct(held_sum['followup'], held_sum['n'])} | | |")
    L += ["", "Held-out per case type (cases right / cases):", ""] + per_type_table({f["map"]: f["held"] for f in folds})
    L += ["", "## Notes", "",
          "- View B uses exam-split cases of the training maps. It is a separate experiment and changes nothing "
          "about the frozen exam result (results/exam_*), which was run once with the frozen config.",
          "- The plateau counts kept values only. A value rejected by rule 3 (a new wrong-Consistent call) can "
          "still have more training cases right than the plateau; the verdict table names the case that blocks it.",
          "- Only the two values tuned in Step 6 are re-chosen per fold. The other thresholds came from the slides, "
          "not from tuning on this data, so they are left at their frozen values.",
          "- Case types are not spread evenly over the maps: " + missing_types(view_a) + ". So a held-out map "
          "can contain a case type the training maps never showed (or none of a type they did).",
          "- Holding out a whole map removes the neighbouring-row problem for the tuned values. But all maps still "
          "share one XPS curve and the same synthetic noise recipe, so this is still not a test on a new lab's samples.",
          ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L))


def main():
    """Run view A and view B, check the sums against the saved results, and write the report."""
    base = load_config()
    frozen = (base["spectroscopy"]["strong_left_shift_eV"], base["measurement"]["min_snr_after_remeasure"])
    paths = all_paths()
    info = load_case_info()
    print(f"{len(paths)} cases, maps: {sorted(group_by(info, 'world_map'))}")

    print("View A: frozen config")
    cache = {}
    frozen_rows = get_rows(cache, base, paths, *frozen)
    for cid, r in frozen_rows.items():            # case type for the fold maker
        info[cid]["type"] = r["type"]
    by_map = group_by(info, "world_map")
    view_a = {m: summarise(subset(frozen_rows, ids)) for m, ids in by_map.items()}
    totals, saved = split_totals(frozen_rows, info), saved_totals()
    check_sanity(totals, saved)
    print(f"  sanity check passed: {totals}")

    print("View B: leave one map out")
    folds = []
    for m in sorted(by_map):
        print(f" fold: hold out {m}")
        folds.append(run_fold(m, by_map, info, cache, base, paths, frozen))
        f = folds[-1]
        print(f"  chosen strong={f['strong']} snr={f['snr']}  held-out one={f['held']['single']}/{f['held']['n']}"
              f" follow-up={f['held']['followup']}/{f['held']['n']}")

    assert load_config() == base, "config.yaml changed during the run"
    write_report(view_a, totals, saved, folds, frozen)
    print(f"Saved {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
