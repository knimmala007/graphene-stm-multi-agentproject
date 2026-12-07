"""Tests for tests/precompute_results.py (the 600-case predictions file the app reads)."""
import pandas as pd

from agents.common import ROOT
from precompute_results import main, precompute


def test_precompute_small_subset():
    """A quick run on 3 cases per split gives 6 rows with a split column first."""
    rows = precompute(limit=3)
    assert len(rows) == 6
    assert list(rows[0])[0] == "split"
    assert {r["split"] for r in rows} == {"practice", "exam"}


def test_main_writes_csv(tmp_path):
    """main() writes 600 rows to the path it is given, and the exam rows match exam_predictions.csv."""
    out = tmp_path / "all_predictions.csv"
    assert main(out) == 600
    df = pd.read_csv(out)
    assert df["split"].value_counts().to_dict() == {"practice": 300, "exam": 300}
    exam = pd.read_csv(ROOT / "results" / "exam_predictions.csv")
    mine = df[df["split"] == "exam"].set_index("case_id")["predicted"]
    assert mine.loc[exam["case_id"]].tolist() == exam["predicted"].tolist()


def test_saved_csv_is_complete():
    """The committed results/all_predictions.csv has 600 rows across both splits."""
    df = pd.read_csv(ROOT / "results" / "all_predictions.csv")
    assert len(df) == 600 and set(df["split"]) == {"practice", "exam"}
