"""Tests for the leave-one-map-out check. Mostly hand-made rows, so they run in a second.

Only practice cases are run through the agents here (two of them, for get_rows).
"""
import pytest

from agents.common import load_config
from tests.leave_one_map_out import (SNR, STRONG, all_paths, check_sanity, config_with, get_rows, group_by,
                                     load_case_info, middle, missing_types, pct, per_type_table, pick_value,
                                     run_fold, saved_totals, span, split_totals, subset, summarise, write_report)


def row(ctype, single, exp_single, followup=None, exp_followup=None):
    """One hand-made prediction row in the tune_practice.predict format."""
    return {"type": ctype, "single": single, "expected_single": exp_single,
            "followup": followup or single, "expected_followup": exp_followup or exp_single}


def toy_info():
    """Six toy cases on two maps and two splits."""
    return {"P1": {"split": "practice", "world_map": "4b"}, "P2": {"split": "practice", "world_map": "5b"},
            "P3": {"split": "practice", "world_map": "5b"}, "E1": {"split": "exam", "world_map": "4b"},
            "E2": {"split": "exam", "world_map": "4b"}, "E3": {"split": "exam", "world_map": "5b"}}


def toy_rows():
    """Predictions for toy_info: P3 is wrong after follow-up, E2 is a true Consistent called Distinct."""
    return {"P1": row("clean_pristine", "Consistent", "Consistent"),
            "P2": row("clean_doped", "Distinct", "Distinct"),
            "P3": row("noisy_spectrum", "Inconclusive", "Inconclusive", "Inconclusive", "Distinct"),
            "E1": row("clean_doped", "Distinct", "Distinct"),
            "E2": row("clean_pristine", "Distinct", "Consistent"),
            "E3": row("clean_pristine", "Consistent", "Consistent")}


def test_all_paths_and_manifest_cover_600_cases_on_4_maps():
    paths = all_paths()
    info = load_case_info()
    assert len(paths) == 600 and len(info) == 600
    assert {p.stem for p in paths} == set(info)
    assert sorted(group_by(info, "world_map")) == ["4b", "5b", "5c", "7c"]


def test_group_by_and_subset():
    info = toy_info()
    assert group_by(info, "world_map") == {"4b": ["E1", "E2", "P1"], "5b": ["E3", "P2", "P3"]}
    assert sorted(subset(toy_rows(), ["P1", "E3"])) == ["E3", "P1"]


def test_summarise_counts_right_answers_worst_cell_and_types():
    s = summarise(toy_rows())
    assert s["n"] == 6 and s["single"] == 5 and s["followup"] == 4
    assert s["worst_single"] == 1 and s["worst_followup"] == 1
    assert s["per_type"]["clean_pristine"] == {"n": 3, "single": 2, "followup": 2}


def test_split_totals_and_sanity_check():
    totals = split_totals(toy_rows(), toy_info())
    assert totals == {"practice": (3, 2, 3), "exam": (2, 2, 3)}
    check_sanity(totals, {"practice": (3, 2, 3), "exam": (2, 2, 3)})
    with pytest.raises(AssertionError):
        check_sanity(totals, {"practice": (3, 3, 3), "exam": (2, 2, 3)})


def test_saved_totals_match_the_frozen_results():
    assert saved_totals() == {"practice": (300, 289, 300), "exam": (300, 291, 300)}


def test_config_with_sets_or_removes_without_touching_the_original():
    base = load_config()
    off = config_with(base, None, None)
    assert "strong_left_shift_eV" not in off["spectroscopy"] and "min_snr_after_remeasure" not in off["measurement"]
    on = config_with(base, 0.1, 4.9)
    assert on["spectroscopy"]["strong_left_shift_eV"] == 0.1 and on["measurement"]["min_snr_after_remeasure"] == 4.9
    assert base == load_config()                      # original copy unchanged
    assert STRONG.split(".")[0] == "spectroscopy" and SNR.split(".")[0] == "measurement"


def test_get_rows_runs_once_and_then_uses_the_cache():
    paths = all_paths()[:2]                            # two practice cases
    cache = {}
    first = get_rows(cache, load_config(), paths, 0.08, 4.7)
    assert set(first) == {"P0001", "P0002"} and list(cache) == [(0.08, 4.7)]
    assert get_rows(cache, None, paths, 0.08, 4.7) is first      # base is not even needed the second time


def test_middle_picks_the_middle_or_lower_middle():
    assert middle([4.8]) == 4.8
    assert middle([0.09, 0.065, 0.07]) == 0.07
    assert middle([4.8, 4.85, 4.9, 4.95]) == 4.85


def selection_toy():
    """10 training cases (5 types x 2) and three candidate values with known outcomes."""
    ids = [f"P{i}" for i in range(10)]
    types = ["clean_pristine", "clean_doped", "noisy_spectrum", "grey_zone_shift", "tip_offset_pristine"] * 2
    before = {i: row(t, "Inconclusive", "Distinct") for i, t in zip(ids, types)}
    gain = {i: row(t, "Distinct", "Distinct") for i, t in zip(ids, types)}            # all right
    half = dict(before, **{i: gain[i] for i in ids[:5]})                               # 5 right
    bad = dict(gain, P0=row("clean_pristine", "Consistent", "Distinct"))                # new wrong Consistent
    folds = [{ids[k], ids[k + 5]} for k in range(5)]
    return ids, before, {0.07: gain, 0.08: gain, 0.09: half, 0.10: bad, 0.11: gain}, folds


def test_pick_value_keeps_only_safe_gains_and_takes_the_plateau_middle():
    ids, before, candidates, folds = selection_toy()
    chosen, plateau, kept = pick_value(before, candidates, ids, folds)
    assert kept == [0.07, 0.08, 0.09, 0.11]          # 0.10 adds a wrong Consistent -> rule 3
    assert plateau == [0.07, 0.08, 0.11]             # 0.09 is kept but scores lower
    assert chosen == 0.08


def test_pick_value_returns_none_when_nothing_is_kept():
    ids, before, _, folds = selection_toy()
    assert pick_value(before, {0.07: before}, ids, folds) == (None, [], [])


def test_pick_value_only_looks_at_training_ids():
    ids, before, candidates, folds = selection_toy()
    # Ruin 0.11 on a case outside the training set: the choice must not change.
    candidates[0.11] = dict(candidates[0.11], X9=row("clean_pristine", "Distinct", "Consistent"))
    before = dict(before, X9=row("clean_pristine", "Consistent", "Consistent"))
    assert pick_value(before, candidates, ids, folds)[1] == [0.07, 0.08, 0.11]


def test_run_fold_chooses_on_training_maps_and_scores_the_held_out_map():
    info = {f"P{i}": {"split": "practice", "world_map": "A", "type": t}
            for i, t in enumerate(["clean_pristine", "clean_doped", "noisy_spectrum", "grey_zone_shift",
                                   "tip_offset_pristine"] * 2)}
    info["P99"] = {"split": "practice", "world_map": "B", "type": "clean_doped"}
    by_map = group_by(info, "world_map")
    wrong = {i: row(v["type"], "Inconclusive", "Distinct") for i, v in info.items()}
    right = {i: row(v["type"], "Distinct", "Distinct") for i, v in info.items()}
    cache = {(s, n): (wrong if s is None else right) for s in (None, 0.065, 0.07, 0.075, 0.08, 0.085, 0.09, 0.095,
                                                                0.10, 0.105, 0.11, 0.115, 0.12)
             for n in (None, 4.5, 4.55, 4.6, 4.65, 4.7, 4.75, 4.8, 4.85, 4.9, 4.95, 5.0)}
    f = run_fold("B", by_map, info, cache, None, [], (0.08, 4.7))
    assert f["n_train"] == 10 and f["held"]["n"] == 1 and f["held"]["single"] == 1
    assert f["strong"] == 0.09                        # middle (lower) of all 12 strong values
    assert f["snr"] is None                           # no snr value gains anything -> stays off
    assert "Rule 1 fails" in f["frozen_snr_reasons"][0]


def test_text_helpers():
    assert pct(1, 4) == "1/4 (25.0%)" and pct(0, 0) == "0/0"
    assert span([]) == "none" and span([0.08]) == "0.08" and span([0.065, 0.12]) == "0.065-0.12 (2 values)"
    s = {"4b": summarise(subset(toy_rows(), ["P1", "E1"])), "5b": summarise(subset(toy_rows(), ["P2"]))}
    assert missing_types(s) == "5b has no clean_pristine"
    table = per_type_table(s)
    assert table[0].startswith("| case type | 4b one meas.") and "| clean_pristine | 1/1 | 1/1 | - | - |" in table


def test_write_report_writes_both_views(tmp_path):
    rows = toy_rows()
    view_a = {"4b": summarise(subset(rows, ["P1", "E1", "E2"])), "5b": summarise(subset(rows, ["P2", "P3", "E3"]))}
    totals = split_totals(rows, toy_info())
    fold = {"map": "4b", "n_train": 3, "strong": 0.075, "strong_plateau": [0.065, 0.09], "strong_kept": [0.065],
            "snr": None, "snr_plateau": [], "snr_kept": [], "snr_plateau_frozen_strong": [4.7],
            "frozen_snr_reasons": ["Rules 1-3 pass."], "held": view_a["4b"], "train": view_a["5b"]}
    path = tmp_path / "report.md"
    write_report(view_a, totals, totals, [fold], (0.08, 4.7), path=path)
    text = path.read_text()
    assert "Not a true hold-out" in text and "View B" in text
    assert "| 4b | 3 | 0.075 |" in text and "| off |" in text
    assert "changes nothing" in text
