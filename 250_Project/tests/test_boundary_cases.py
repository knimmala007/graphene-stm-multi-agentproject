"""Tests for the opt-in Boundary case type (generator --boundary N) and the Boundary scorer tests/run_boundary.py."""
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src" / "dataset"))

import generate_dataset as g  # noqa: E402
import run_boundary as rb  # noqa: E402

DATA = ROOT / "data" / "synthetic_dataset"
GENERATOR = ROOT / "src" / "dataset" / "generate_dataset.py"
TEMPLATE_FILES = [ROOT / "data" / "digitised" / "maps" / f"fig{n}_dZdV_map.csv" for n in ("4b", "5b", "5c", "7c")] + [
    ROOT / "data" / "digitised" / "maps" / "fig4b_5b_5c_7c_FER_tracks.csv",
    ROOT / "data" / "digitised" / "spectra" / "fig3_xps_N1s.csv"]


@pytest.fixture(scope="module")
def templates(tmp_path_factory):
    """The generator wants all six template CSVs in one folder, so copy them into a temporary one."""
    folder = tmp_path_factory.mktemp("templates")
    for f in TEMPLATE_FILES:
        shutil.copy(f, folder)
    return folder


def run_generator(templates, out, *extra):
    """Run the generator with seed 250 (the default) and --no-zip into `out`."""
    subprocess.run([sys.executable, str(GENERATOR), "--templates", str(templates), "--out", str(out), "--no-zip",
                    *extra], check=True, capture_output=True)


def same_files(folder_a, folder_b, pattern="*.json"):
    """True when both folders hold the same file names and every file is byte-for-byte identical."""
    a = sorted(p.name for p in Path(folder_a).glob(pattern))
    b = sorted(p.name for p in Path(folder_b).glob(pattern))
    return a == b and len(a) > 0 and all((Path(folder_a) / n).read_bytes() == (Path(folder_b) / n).read_bytes()
                                         for n in a)


# ---------------------------------------------------------------- (a) the 600 practice/exam cases did not change
def test_default_flags_rebuild_the_600_cases_byte_for_byte(templates, tmp_path):
    run_generator(templates, tmp_path)
    for split in ("practice", "exam"):
        assert same_files(tmp_path / "cases" / split, DATA / "cases" / split)
    assert (tmp_path / "manifest.csv").read_bytes() == (DATA / "manifest.csv").read_bytes()
    assert not (tmp_path / "cases" / "boundary").exists() and not (tmp_path / "manifest_boundary.csv").exists()


def test_boundary_flag_rebuilds_the_boundary_set_and_leaves_the_rest_alone(templates, tmp_path):
    run_generator(templates, tmp_path, "--boundary", "60", "--boundary-only")
    assert same_files(tmp_path / "cases" / "boundary", DATA / "cases" / "boundary")
    assert (tmp_path / "manifest_boundary.csv").read_bytes() == (DATA / "manifest_boundary.csv").read_bytes()
    assert not (tmp_path / "cases" / "practice").exists() and not (tmp_path / "manifest.csv").exists()


def test_small_run_with_boundary_gives_same_practice_and_exam_as_without(templates, tmp_path):
    run_generator(templates, tmp_path / "off", "--scale", "0.05")
    run_generator(templates, tmp_path / "on", "--scale", "0.05", "--boundary", "2")
    for split in ("practice", "exam"):
        assert same_files(tmp_path / "off" / "cases" / split, tmp_path / "on" / "cases" / split)
    assert len(list((tmp_path / "on" / "cases" / "boundary").glob("B*.json"))) == 2


# ---------------------------------------------------------------- (b) every Boundary case meets the definition
def test_every_boundary_case_meets_the_definition(templates):
    man = pd.read_csv(DATA / "manifest_boundary.csv")
    files = sorted(p.stem for p in (DATA / "cases" / "boundary").glob("*.json"))
    assert len(man) == 60 and files == list(man.case_id)
    assert all(re.fullmatch(r"B\d{4}", cid) for cid in man.case_id)
    assert set(man.case_type) == {"boundary"} and set(man.split) == {"boundary"}
    assert set(man.expected_label) == {"Inconclusive"} and set(man.expected_label_after_followup) == {"Inconclusive"}
    assert set(man.underlying_truth) == {"Mixed"} and set(man.resolvable_by) == {"none"}
    assert man.xps_n_peak_amplitude.between(0.8, 1.3).all()
    assert (man.fwhm_ratio_spot_over_reference >= 1.0).all()
    # The definition is on the map ROW (World.shift <= -0.06). The stored shift is re-measured on the clean
    # spectra after needle offset and blur, so it may drift by a few meV (one case: -0.058); allow 0.005 eV.
    assert (man.true_second_resonance_shift_eV <= g.BOUNDARY_MAX_SHIFT + 0.005).all()
    tracks = pd.read_csv(templates / "fig4b_5b_5c_7c_FER_tracks.csv")
    for name, sub in man.groupby("world_map"):
        w = g.World(name, templates / f"fig{name}_dZdV_map.csv", tracks)
        for pos in sub.spot_position_nm:
            row = int(abs(w.P - pos).argmin())
            assert abs(w.P[row] - pos) < 0.001 and w.boundary_mask()[row]


def test_boundary_rows_exist_only_on_the_doped_maps(templates):
    tracks = pd.read_csv(templates / "fig4b_5b_5c_7c_FER_tracks.csv")
    counts = {n: int(g.World(n, templates / f"fig{n}_dZdV_map.csv", tracks).boundary_mask().sum())
              for n in ("4b", "5b", "5c", "7c")}
    assert counts == {"4b": 56, "5b": 24, "5c": 50, "7c": 0}


# ---------------------------------------------------------------- (c) the scorer's pieces on toy rows
def toy_rows():
    """Three hand-made prediction rows shaped like run_practice.predict() output plus a map column."""
    base = dict(case_type="boundary", expected_label="Inconclusive", expected_label_after_followup="Inconclusive",
                shift_eV=-0.1, width_ratio=1.1, nitrogen_present=True)
    return [
        dict(base, case_id="B0001", map="4b", first_label="Distinct", first_rule="distinct_strong",
             predicted="Distinct", rule="distinct_strong"),
        dict(base, case_id="B0002", map="4b", first_label="Inconclusive", first_rule="not_narrow",
             predicted="Inconclusive", rule="not_narrow"),
        dict(base, case_id="B0003", map="5c", first_label="Inconclusive", first_rule="not_narrow",
             predicted="Distinct", rule="distinct_strong", width_ratio=0.9),
    ]


def test_rule_counts():
    assert rb.rule_counts(toy_rows(), "first_rule") == {"not_narrow": 2, "distinct_strong": 1}
    assert rb.rule_counts(toy_rows(), "rule") == {"distinct_strong": 2, "not_narrow": 1}


def test_per_map():
    d = rb.per_map(toy_rows())
    assert d["4b"] == {"n": 2, "first_right": 1, "after_right": 1,
                       "first_rules": {"distinct_strong": 1, "not_narrow": 1}}
    assert d["5c"]["first_right"] == 1 and d["5c"]["after_right"] == 0


def test_confusion_markdown():
    table = rb.confusion_markdown(Counter({("Inconclusive", "Distinct"): 7, ("Inconclusive", "Inconclusive"): 3}))
    assert "| Inconclusive | 0 | 7 | 3 |" in table and table.count("\n") == 4


def test_markdown_report_scores_both_calls():
    text = rb.markdown_report(toy_rows(), "configs/config.yaml", "agents", "frozen v1")
    assert text.startswith("# Boundary cases, frozen v1: agents package `agents`")
    assert "One measurement: 2/3" in text and "After follow-ups: 1/3" in text
    assert "| distinct_strong | 1 | 2 |" in text and "1/3 cases looked narrower" in text


def test_wrong_call_summary():
    assert rb.wrong_call_summary(toy_rows()) == ("2 of 3 cases were called wrong after follow-ups; "
                                                 "the rules behind them: distinct_strong 2.")
    assert rb.wrong_call_summary(toy_rows()[1:2]).startswith("Every Boundary case")


def test_load_config_file_reads_the_yaml():
    assert "spectroscopy" in rb.load_config_file("configs/config.yaml")


def test_predict_with_runs_the_frozen_agents_on_real_boundary_cases():
    cases = rb.load_boundary_cases()[:3]
    rows = rb.predict_with(cases, rb.load_config_file("configs/config.yaml"), "agents")
    assert [r["case_id"] for r in rows] == ["B0001", "B0002", "B0003"]
    assert all(r["map"] in ("4b", "5b", "5c") and r["expected_label"] == "Inconclusive" for r in rows)
