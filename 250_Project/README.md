# Multi-Agent Comparison of Candidate Sites with Pristine Graphene in STM Data
ENGR 250 project. One measured STM spot -> Consistent / Distinct / Inconclusive, using an Orchestrator and
rule-based agents (Quality, Spectroscopy, Sample, Measurement; Image agent later).

## Where everything is
```
docs/
  paper/nielsen_2019_JPCC_123_8802.pdf        the source paper
  slides/250_Presentation_v2|v3|v3.1.pptx     decks (v3.1 = latest), neilson_slides_explained.pdf
  speech_scripts/LINKS.md                     links to the two speech-script docs
data/
  raw_figures/                                images pulled out of the paper PDF (fig1..fig7)
  digitised/
    spectra/    curves as CSV: fig4c (Z-V), fig4d (dZ/dV), fig7b, fig3 XPS, fig2d, fig7d histogram, fig4d_FER_fits
                (*_A_B.csv = raw trace with gaps; *_filled.csv = gaps interpolated, flagged in the last columns)
                + fig4b, 5b, 5c, 7c dZ/dV map matrices + fig4b_5b_5c_7c_FER_tracks.csv (peak position per row).
                All six generator inputs are here: --templates data/digitised/spectra
    overlays/   check pictures: extracted points drawn over the original figure (one per digitised figure)
  synthetic_dataset/
    cases/practice, cases/exam                300 JSON cases each (inputs + answer key)
    manifest.csv                              one row per case: type, key, true shift, noise, tip...
    settings.json                             seed and options used
  validation/   baseline_predictions.csv, example_cases.png
src/
  digitise/     digitise.py, dig2.py, run_fig4.py   (figure -> numbers)
  dataset/      generate_dataset.py                 (numbers -> 600 test cases; also holds the Case loader)
agents/         your agent code, one folder each (empty for now, see agents/README.md)
configs/        config.yaml  thresholds
tests/          agent tests / exam runner (empty for now)
notebooks_and_logs/   notebook.ipynb + log.md = the recorded runs behind the digitising and dataset
```

## Re-make things
```
pip install -r requirements.txt
python src/digitise/run_fig4.py                                   # redo Fig 4c/4d (needs data/raw_figures)
python src/dataset/generate_dataset.py --templates data/digitised --out data/synthetic_dataset_new
```
Same seed (250) gives the same 600 cases.

## Use a case
```python
import sys; sys.path.insert(0, "src/dataset")
from generate_dataset import Case
c = Case("data/synthetic_dataset/cases/practice/P0001.json")
c.V, c.spot, c.reference, c.xps_E, c.xps_I      # what the agents see
c.remeasure()   # max 2        c.line_scan()   # max 1        c.key   # answer: keep from the agents
```

## Known limits (say these in the report)
- All 600 cases come from 4 real maps + 1 XPS curve: shapes repeat. Practice/exam spot rows are disjoint, but line scans read neighbouring rows.
- Case types, counts, 8 needles and SNR threshold 5 are my assumptions: change with `--n-tips`, `--snr-threshold`.
- Digitised values are good to a few percent (maps) and to about 10% for lifetimes of sharp peaks.
- Not digitised: STM images (no measurements) and the DFT structures (Fig 6).
