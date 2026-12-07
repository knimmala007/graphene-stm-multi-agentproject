"""Tests for app_ui/adapter.py, the bridge between the Streamlit app and the frozen agents."""
import numpy as np
import pandas as pd
import pytest

from agents.common import load_config
from app_ui import adapter


def test_label_parity_with_exam_file():
    """For every exam spot, run_spot gives the same label as results/exam_predictions.csv."""
    exam = pd.read_csv(adapter.ROOT / "results" / "exam_predictions.csv")
    ids = adapter.list_spots("exam")
    assert ids == sorted(exam["case_id"])
    saved = dict(zip(exam["case_id"], exam["predicted"]))
    config = load_config()
    wrong = [cid for cid in ids if adapter.run_spot("exam", cid, config)["orchestrator"]["label"] != saved[cid]]
    assert wrong == []


def all_keys_and_strings(obj):
    """Walk a nested dict/list and yield every dict key and every string value."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from all_keys_and_strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from all_keys_and_strings(v)
    elif isinstance(obj, str):
        yield obj


def test_result_has_no_answer_key():
    """No key or text in the result mentions the answer key, at any depth."""
    for cid in ("E0001", "E0007", "E0009"):
        result = adapter.run_spot("exam", cid)
        for item in all_keys_and_strings(result):
            assert "expected" not in item.lower()
        assert all("key" not in k.lower() for k in dict_keys(result))


def dict_keys(obj):
    """Walk a nested dict/list and yield every dict key only."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from dict_keys(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from dict_keys(v)


def test_reveal_key_picks_the_right_answer():
    """reveal_key uses the after-follow-up answer only when the Measurement agent was used."""
    used = adapter.reveal_key("exam", "E0009", measurement_used=True)
    assert used["which"] == "expected_label_after_followup"
    assert used["key"] == used["expected_label_after_followup"]
    not_used = adapter.reveal_key("exam", "E0001", measurement_used=False)
    assert not_used["which"] == "expected_label"
    assert not_used["key"] == not_used["expected_label"]


def test_run_spot_twice_gives_same_label():
    """A fresh Case each call, so spending the budget once does not change a second run."""
    first = adapter.run_spot("exam", "E0009")
    second = adapter.run_spot("exam", "E0009")
    assert first["measurement"]["used"] and second["measurement"]["used"]
    assert first["orchestrator"]["label"] == second["orchestrator"]["label"]


def test_run_spot_missing_case():
    """An unknown spot id raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        adapter.run_spot("exam", "E9999")


def test_list_spots_and_case_type():
    """300 spots per split, the type filter works, and a bad split raises."""
    assert len(adapter.list_spots("exam")) == 300
    assert len(adapter.list_spots("practice")) == 300
    doped = adapter.list_spots("practice", "clean_doped")
    assert doped and all(adapter.case_type_of("practice", c) == "clean_doped" for c in doped[:5])
    assert sum(len(adapter.list_spots("exam", t)) for t in adapter.CASE_TYPES) == 300
    with pytest.raises(ValueError):
        adapter.list_spots("training")


def test_load_curves():
    """Curves load as equal-length arrays; a missing spot gives None instead of an error."""
    curves = adapter.load_curves("practice", "P0001")
    assert set(curves) == {"V", "spot", "reference"}
    assert curves["V"].shape == curves["spot"].shape == curves["reference"].shape
    assert adapter.load_curves("practice", "P9999") is None


def test_load_thresholds_match_config():
    """Every threshold comes from config.yaml."""
    c = load_config()
    t = adapter.load_thresholds()
    assert t["min_snr"] == c["quality"]["min_snr"]
    assert t["min_snr_after_remeasure"] == c["measurement"]["min_snr_after_remeasure"]
    assert t["consistent_below_eV"] == c["spectroscopy"]["consistent_if_shift_below_eV"]
    assert t["distinct_at_least_eV"] == c["spectroscopy"]["distinct_if_left_shift_at_least_eV"]
    assert t["strong_left_shift_eV"] == c["spectroscopy"]["strong_left_shift_eV"]
    assert t["n1s_eV"] == c["sample"]["xps_n1s_eV"]
    assert t["remeasure_budget"] == c["measurement"]["remeasure_budget"]
    assert t["line_scan_points"] == c["measurement"]["line_scan_points"]
    assert t["line_scan_step_nm"] == c["measurement"]["line_scan_step_nm"]


def test_exam_scores(tmp_path):
    """No exam file -> None. Real file -> the saved exam numbers (300/300 one measurement, 291/300 after)."""
    assert adapter.exam_scores(tmp_path) is None
    s = adapter.exam_scores()
    assert s["one_measurement"] == 1.0
    assert s["after_followup"] == pytest.approx(291 / 300)
    assert s["worst_cell"] == 0
    assert s["baseline_one_measurement"] == pytest.approx(281 / 300)
    assert len(s["per_type"]) == 7
    assert list(s["per_type"].columns) == ["Case type", "One measurement", "After follow-up", "Spots"]
    assert s["per_type"]["Spots"].sum() == 300
    assert s["confusion"].shape == (3, 3) and s["confusion"].values.sum() == 300
    assert s["confusion"].index.name == "True answer"


def test_default_split(tmp_path):
    """Practice until the exam file exists, then exam."""
    assert adapter.default_split(tmp_path) == "practice"
    assert adapter.default_split() == "exam"


def test_measurement_shapes():
    """A re-measure spot spends 2 re-measures; a line-scan spot gives 13 points; a clear spot uses nothing."""
    budget = adapter.load_thresholds()
    rem = adapter.run_spot("exam", "E0009")["measurement"]
    assert rem["used"] and rem["action"] == "remeasure"
    assert len(rem["remeasures"]) == budget["remeasure_budget"]
    assert rem["averaged"] is not None and rem["line_scan"] is None

    scan = adapter.run_spot("exam", "E0007")["measurement"]
    assert scan["used"] and scan["action"] == "line_scan"
    assert len(scan["line_scan"]["position_nm"]) == budget["line_scan_points"]
    assert len(scan["line_scan"]["shift_eV"]) == budget["line_scan_points"]
    assert np.allclose(np.diff(scan["line_scan"]["position_nm"]), budget["line_scan_step_nm"])

    clear = adapter.run_spot("exam", "E0001")["measurement"]
    assert clear["used"] is False and clear["action"] == "none"
