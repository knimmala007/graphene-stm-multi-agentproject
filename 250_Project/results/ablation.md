# Ablation: what each agent adds

Made by `python tests/ablation.py`. One run of the frozen agents per case; exam is report-only.

## Practice (300 cases)

| Level | Overall | clean_doped | clean_pristine | doped_missing_xps | grey_zone_shift | noisy_spectrum | patch_edge_right | tip_offset_pristine | Consistent called Distinct |
|---|---|---|---|---|---|---|---|---|---|
| 1. Shift only | 238/300 (79.3%) | 80/80 | 55/55 | 0/30 | 33/35 | 0/30 | 30/30 | 40/40 | 0 |
| 2. + width | 242/300 (80.7%) | 72/80 | 55/55 | 1/30 | 35/35 | 9/30 | 30/30 | 40/40 | 0 |
| 2q. + quality | 263/300 (87.7%) | 72/80 | 55/55 | 1/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 3. + XPS (full first call) | 300/300 (100.0%) | 80/80 | 55/55 | 30/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 4. + follow-up | 289/300 (96.3%) | 80/80 | 55/55 | 30/30 | 35/35 | 19/30 | 30/30 | 40/40 | 0 |
| 3 vs after-follow-up key (no follow-up) | 242/300 (80.7%) | 80/80 | 55/55 | 30/30 | 35/35 | 2/30 | 0/30 | 40/40 | 0 |

## Exam (300 cases)

| Level | Overall | clean_doped | clean_pristine | doped_missing_xps | grey_zone_shift | noisy_spectrum | patch_edge_right | tip_offset_pristine | Consistent called Distinct |
|---|---|---|---|---|---|---|---|---|---|
| 1. Shift only | 238/300 (79.3%) | 80/80 | 55/55 | 0/30 | 33/35 | 0/30 | 30/30 | 40/40 | 0 |
| 2. + width | 240/300 (80.0%) | 70/80 | 55/55 | 5/30 | 35/35 | 5/30 | 30/30 | 40/40 | 0 |
| 2q. + quality | 265/300 (88.3%) | 70/80 | 55/55 | 5/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 3. + XPS (full first call) | 300/300 (100.0%) | 80/80 | 55/55 | 30/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 4. + follow-up | 291/300 (97.0%) | 80/80 | 55/55 | 30/30 | 35/35 | 21/30 | 30/30 | 40/40 | 0 |
| 3 vs after-follow-up key (no follow-up) | 242/300 (80.7%) | 80/80 | 55/55 | 30/30 | 35/35 | 2/30 | 0/30 | 40/40 | 0 |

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
