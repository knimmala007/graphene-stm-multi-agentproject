"""Run the FROZEN agents (with follow-ups) on all 600 cases and save results/all_predictions.csv.

Run from the project root:
    python tests/precompute_results.py

The Streamlit app reads this file for quick lists. It reuses load_cases and predict from run_practice.py,
so every row is made exactly the way tests/run_exam.py makes it. It never touches exam_predictions.csv.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from agents.common import load_config  # noqa: E402
from run_practice import load_cases, predict, write_rows  # noqa: E402

OUTPUT = ROOT / "results" / "all_predictions.csv"
SPLITS = ("practice", "exam")


def precompute(splits=SPLITS, config=None, limit=None):
    """Return one prediction row per case for the given splits, each with a "split" column added first.

    limit (optional) keeps only the first `limit` cases of each split, so tests can run quickly.
    """
    config = config or load_config()
    rows = []
    for split in splits:
        cases = load_cases(split)[:limit] if limit else load_cases(split)
        for row in predict(cases, config, followups=True):
            rows.append({"split": split, **row})
    return rows


def main(out_path=OUTPUT):
    """Precompute both splits and write the CSV. Returns the number of rows written."""
    rows = precompute()
    write_rows(rows, Path(out_path))
    print(f"Saved {len(rows)} rows to results/{Path(out_path).name}")
    return len(rows)


if __name__ == "__main__":
    main()
