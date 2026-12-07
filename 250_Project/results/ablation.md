# Ablation: what each agent adds

Made by `python tests/ablation.py`. Frozen agents and config.yaml; each variant switches one piece off in memory. Exam is report-only.

## Practice (300 cases)

### Growing rule sets

| Level | Overall | clean_doped | clean_pristine | doped_missing_xps | grey_zone_shift | noisy_spectrum | patch_edge_right | tip_offset_pristine | Consistent called Distinct |
|---|---|---|---|---|---|---|---|---|---|
| 1. Shift only | 238/300 (79.3%) | 80/80 | 55/55 | 0/30 | 33/35 | 0/30 | 30/30 | 40/40 | 0 |
| 2. + width | 242/300 (80.7%) | 72/80 | 55/55 | 1/30 | 35/35 | 9/30 | 30/30 | 40/40 | 0 |
| 2q. + quality | 263/300 (87.7%) | 72/80 | 55/55 | 1/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 3a. + XPS (no strong-left-shift rule) | 292/300 (97.3%) | 72/80 | 55/55 | 30/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 3b. + strong-left-shift rule (full first call) | 300/300 (100.0%) | 80/80 | 55/55 | 30/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 4r. + follow-up: re-measures only | 259/300 (86.3%) | 80/80 | 55/55 | 30/30 | 35/35 | 19/30 | 0/30 | 40/40 | 0 |
| 4s. + follow-up: line scan only | 272/300 (90.7%) | 80/80 | 55/55 | 30/30 | 35/35 | 2/30 | 30/30 | 40/40 | 0 |
| 4. + full follow-up | 289/300 (96.3%) | 80/80 | 55/55 | 30/30 | 35/35 | 19/30 | 30/30 | 40/40 | 0 |
| 3b vs after-follow-up key (no follow-up) | 242/300 (80.7%) | 80/80 | 55/55 | 30/30 | 35/35 | 2/30 | 0/30 | 40/40 | 0 |

### Leave one agent out

| System | One measurement | change | After follow-up | change | Consistent called Distinct (one / after) |
|---|---|---|---|---|---|
| Full system (level 4) | 300/300 | +0 | 289/300 | +0 | 0 / 0 |
| - Quality agent | 285/300 | -15 | 283/300 | -6 | 0 / 0 |
| - width test | 300/300 | +0 | 289/300 | +0 | 0 / 0 |
| - Sample agent (XPS) | 270/300 | -30 | 259/300 | -30 | 0 / 0 |
| - strong-left-shift rule | 292/300 | -8 | 281/300 | -8 | 0 / 0 |
| - odd-shape check | 300/300 | +0 | 289/300 | +0 | 0 / 0 |
| - Measurement agent | 300/300 | +0 | 242/300 | -47 | 0 / 0 |

Per case type (one measurement / after follow-up):

| System | clean_doped | clean_pristine | doped_missing_xps | grey_zone_shift | noisy_spectrum | patch_edge_right | tip_offset_pristine |
|---|---|---|---|---|---|---|---|
| Full system (level 4) | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 19 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - Quality agent | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 15 / 13 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - width test | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 19 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - Sample agent (XPS) | 80 / 80 of 80 | 55 / 55 of 55 | 0 / 0 of 30 | 35 / 35 of 35 | 30 / 19 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - strong-left-shift rule | 72 / 76 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 15 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - odd-shape check | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 19 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - Measurement agent | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 2 of 30 | 30 / 0 of 30 | 40 / 40 of 40 |

## Exam (300 cases)

### Growing rule sets

| Level | Overall | clean_doped | clean_pristine | doped_missing_xps | grey_zone_shift | noisy_spectrum | patch_edge_right | tip_offset_pristine | Consistent called Distinct |
|---|---|---|---|---|---|---|---|---|---|
| 1. Shift only | 238/300 (79.3%) | 80/80 | 55/55 | 0/30 | 33/35 | 0/30 | 30/30 | 40/40 | 0 |
| 2. + width | 240/300 (80.0%) | 70/80 | 55/55 | 5/30 | 35/35 | 5/30 | 30/30 | 40/40 | 0 |
| 2q. + quality | 265/300 (88.3%) | 70/80 | 55/55 | 5/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 3a. + XPS (no strong-left-shift rule) | 290/300 (96.7%) | 70/80 | 55/55 | 30/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 3b. + strong-left-shift rule (full first call) | 300/300 (100.0%) | 80/80 | 55/55 | 30/30 | 35/35 | 30/30 | 30/30 | 40/40 | 0 |
| 4r. + follow-up: re-measures only | 261/300 (87.0%) | 80/80 | 55/55 | 30/30 | 35/35 | 21/30 | 0/30 | 40/40 | 0 |
| 4s. + follow-up: line scan only | 272/300 (90.7%) | 80/80 | 55/55 | 30/30 | 35/35 | 2/30 | 30/30 | 40/40 | 0 |
| 4. + full follow-up | 291/300 (97.0%) | 80/80 | 55/55 | 30/30 | 35/35 | 21/30 | 30/30 | 40/40 | 0 |
| 3b vs after-follow-up key (no follow-up) | 242/300 (80.7%) | 80/80 | 55/55 | 30/30 | 35/35 | 2/30 | 0/30 | 40/40 | 0 |

### Leave one agent out

| System | One measurement | change | After follow-up | change | Consistent called Distinct (one / after) |
|---|---|---|---|---|---|
| Full system (level 4) | 300/300 | +0 | 291/300 | +0 | 0 / 0 |
| - Quality agent | 281/300 | -19 | 289/300 | -2 | 0 / 0 |
| - width test | 300/300 | +0 | 291/300 | +0 | 0 / 0 |
| - Sample agent (XPS) | 270/300 | -30 | 261/300 | -30 | 0 / 0 |
| - strong-left-shift rule | 290/300 | -10 | 282/300 | -9 | 0 / 0 |
| - odd-shape check | 300/300 | +0 | 293/300 | +2 | 0 / 0 |
| - Measurement agent | 300/300 | +0 | 242/300 | -49 | 0 / 0 |

Per case type (one measurement / after follow-up):

| System | clean_doped | clean_pristine | doped_missing_xps | grey_zone_shift | noisy_spectrum | patch_edge_right | tip_offset_pristine |
|---|---|---|---|---|---|---|---|
| Full system (level 4) | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 21 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - Quality agent | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 11 / 19 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - width test | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 21 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - Sample agent (XPS) | 80 / 80 of 80 | 55 / 55 of 55 | 0 / 0 of 30 | 35 / 35 of 35 | 30 / 21 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - strong-left-shift rule | 70 / 76 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 16 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - odd-shape check | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 23 of 30 | 30 / 30 of 30 | 40 / 40 of 40 |
| - Measurement agent | 80 / 80 of 80 | 55 / 55 of 55 | 30 / 30 of 30 | 35 / 35 of 35 | 30 / 2 of 30 | 30 / 0 of 30 | 40 / 40 of 40 |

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
