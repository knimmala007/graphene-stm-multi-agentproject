# v2 agents: tuning on practice only (after the v1 exam)

**v1 is frozen and unchanged**: `agents/` + `configs/config.yaml`, exam 300/300 one measurement, 291/300 after follow-up.
v2 lives in `agents_v2/` + `configs/config_v2.yaml`. It was built AFTER the v1 exam, so the exam is not a clean
test of v2. The Boundary case type was not opened for any of this; it is v2's held-out test, to be scored later.

Tool: `python tests/tune_v2.py` (reuses `tests/tune_practice.py`: `make_folds`, `compare`, `keep_change`, `set_value`).
Keep rules (unchanged from Step 6): 1. one score goes up and the other does not go down; 2. helps or ties in at least
4 of 5 folds; 3. no true Consistent called Distinct and no NEW wrong-Consistent call. Scores are cases right out of
300 practice cases: "one" = first call vs `expected_label`, "after" = final call vs `expected_label_after_followup`.

Starting point (all v2 switches off = v1): practice one 300, after 289 (noisy_spectrum 19/30), folds after
follow-up [58, 58, 57, 56, 60]. Every other case type is already 100% on practice for both scores.

Where the changes come from (`results/ablation.md`): every practice follow-up miss is a noisy spot whose
**averaged** spectrum fails the SNR check although its shift is clear (the weakest link), and the line scan is never
used after a quality failure. Change 3 is a physics hypothesis, not a fix for a practice miss.

## Change 1: a fairer SNR for the averaged spectrum. KEPT

**What it should fix.** The 10 doped practice spots (plus P0023) that stay Inconclusive because the averaged SNR reads low.

**Why (physics).** The Quality agent smooths by 2 points before taking the peak height. On the 30 practice noisy
spots that height, divided by the generator's hidden SNR, has median 0.94x on pristine spots but 0.77x on doped
ones: smoothing cuts the top off the narrower doped peak. Averaging 3 curves has already cut the noise by about
sqrt(3), so less smoothing is needed. Agent SNR / hidden SNR (median, practice noisy spots, averaged spectrum):

| smoothing (points) | pristine | doped |
|---|---|---|
| 0.5 | 1.15 (reads high: noise spikes lift the maximum) | 1.04 |
| **1** | **1.01 (fair)** | **0.92** |
| 1.5 | 0.97 | 0.82 |
| 2 (v1) | 0.94 | 0.77 |

With 1 point the estimate is fair on pristine spots, so the averaged spectrum no longer needs v1's special lower bar
(4.7): it can use the same 5.0 as one measurement (`quality.min_snr`, and the line the answer key itself uses).
One idea ("fix the estimator instead of lowering the bar"), two settings.

**Diff.** Code: `agents_v2/measurement.py` `averaged_quality_config_v2` (reuses v1's `averaged_quality_config`, then
sets the smoothing). Config (`configs/config_v2.yaml`):
```
measurement.min_snr_after_remeasure: 4.7 -> 5.0
v2.averaged_snr_smoothing_points:  null -> 1
```

**Practice.** one 300 -> 300, after 289 -> **295**; folds after [58, 58, 57, 56, 60] -> [60, 60, 58, 57, 60];
worst cell 0; no new wrong-Consistent. Fixed: P0058, P0079, P0136, P0161, P0164, P0241 (all doped noisy).
Per type: only noisy_spectrum changes, 19/30 -> 25/30 after follow-up (one-measurement 30/30 both).
**Keep: rules 1-3 pass.**

Plateau checks (all on practice):

| bar 5.0, smoothing = | 0.5 | 0.75 | **1** | 1.25 | 1.5 | 2 |
|---|---|---|---|---|---|---|
| after follow-up | 298 | 297 | **295** | 292 | 289 | 286 |
| keep rules | keep | keep | **keep** | keep | reject | reject |

| smoothing 1, bar = | 4.6-4.8 | 4.9 | **5.0** | 5.1 | 5.2 | 5.3-5.4 |
|---|---|---|---|---|---|---|
| after follow-up | 296-297 | 296 | **295** | 293 | 291 | 290 |
| keep rules | reject (P0015 new wrong Consistent) | keep | **keep** | keep | keep | keep |

Honest note: neither sweep has a flat plateau; less smoothing always scores higher on practice. 1 point was
chosen for the physical reason above (the fair estimate), not for the score: 0.5 scores 3 more but only because
its SNR reads 15% high on pristine spots. The bar 5.0 sits inside the kept range 4.9-5.4, one step from its edge
(4.8 adds a wrong Consistent, P0015). It was chosen because it is the documented SNR line, not the middle (5.1-5.2).

## Change 2: use the middle of the line scan after a quality failure. REJECTED

**What it should fix.** The 5 practice misses left after change 1 (P0017, P0023, P0205, P0272, P0291): averaged SNR
still under 5.0. The line scan budget is unused for these spots.

**Why (physics).** The middle line-scan point is the same spot measured again (fresh noise), and its neighbours
lie within 0.5 nm, about the size of the tip drift. Averaging them in is close to 5 more re-measures.

**Diff.** Code: `agents_v2/measurement.py` `measurement_agent_v2` + `middle_points`: for a `quality_fail` trigger,
if the averaged spectrum still fails quality and the line scan is unused, spend it and average the middle
2 x half + 1 points with the 3 curves. Config: `v2.line_scan_after_quality_fail: false -> true`
(`v2.line_scan_middle_half_points: 2`).

**Practice (on top of change 1).** one 300 -> 300, after 295 -> 298; folds [60, 60, 58, 57, 60] -> [59, 60, 59, 60, 60];
worst cell 0; **new wrong Consistent: P0015, P0049**. noisy_spectrum 25 -> 28/30. **Reject: rule 3 fails.**
Every middle-points width tried (half = 0, 1, 2, 3, 4, 6: after 297, 298, 298, 298, 298, 296) fails rule 3 the
same way.

Why it fails: P0015 and P0049 are pristine spots (true shift near 0). Their key says Inconclusive only because
the generator's hidden SNR after exactly 2 re-measures (4.92, 4.95) is under 5.0. With 5 extra spectra the agents
call them Consistent, which matches the true state but not the key. The key only knows the 2-re-measure
budget, so rule 3 cannot reward using more data. The switch stays `false` in config_v2.yaml. A fair test needs an
answer key that counts the line-scan points (generator change, owner's decision).

## Change 3: a left-shifted but BROADER peak is not called Distinct. REJECTED (hypothesis, switch off)

**What it should guard against.** v1's strong-left-shift rule says Distinct whenever the peak moved left by at least
0.08 eV and the sample has nitrogen, whatever the width. **Hypothesis:** a nitrogen site makes the resonance
narrower, so a peak that moved left and got clearly broader more likely holds two overlapping peaks (e.g. a spot
on the edge of a doped patch, half pristine and half doped). Then Inconclusive is the honest answer. This was
reasoned from physics and practice data only. No boundary case was opened.

**Practice evidence.** First-call width ratios: clean_doped 0.77-0.97, doped_missing_xps 0.79-0.95. patch_edge_right
(an island edge, peak pushed right) 1.31-1.55, so edge spots really are much broader. But noisy doped spots,
after averaging, reach about 1.16.

**Diff.** Code: `agents_v2/orchestrator.py` `is_broad_left` + `apply_broad_left` (runs after the v1 Orchestrator;
a `distinct_strong` call with width ratio >= the bar becomes Inconclusive, rule `broad_left`, no follow-up).
Config: `v2.broad_left_shift_ratio_at_least: null -> value`.

**Practice (on top of change 1).**

| bar | 1.0-1.1 | 1.15-1.2 | 1.25-1.4 |
|---|---|---|---|
| after follow-up (was 295) | 291 | 294 | 295 |
| keep rules | reject (loses noisy doped spots) | reject | reject (rule 1: no gain) |

**Reject.** Below 1.25 it throws away real doped noisy spots. From 1.25 up it changes no practice case, so rule 1
cannot pass: practice has no evidence for it either way. The switch stays `null`. If the owner wants to test the
hypothesis on the Boundary set, the value fixed **now, before looking**, is **1.3**: the middle of the "costs
nothing" range 1.25-1.4, and below the 1.31 lowest practice edge ratio. Report that run as a separate, labelled
hypothesis test, not as tuned v2.

## v2 as saved (change 1 only) vs v1

Made by `python tests/tune_v2.py --report`.

### Practice (tuned here)

| | one measurement | after follow-up | worst cell |
|---|---|---|---|
| v1 | 300/300 | 289/300 | 0 |
| v2 | 300/300 | **295/300** | 0 |

Per type, only noisy_spectrum changes: after follow-up 19/30 -> 25/30.

### Leave-one-map-out

View A: settings as saved, scored map by map. **Not a true hold-out**: both v1 and v2 were tuned on practice rows
of all 4 maps.

| Map | n | v1 one | v2 one | v1 after follow-up | v2 after follow-up |
|---|---|---|---|---|---|
| 4b | 139 | 139 | 139 | 131 (94.2%) | 137 (98.6%) |
| 5b | 185 | 185 | 185 | 180 (97.3%) | 181 (97.8%) |
| 5c | 139 | 139 | 139 | 133 (95.7%) | 136 (97.8%) |
| 7c | 137 | 137 | 137 | 136 (99.3%) | 136 (99.3%) |
| All | 600 | 600 | 600 | 580 (96.7%) | 590 (98.3%) |

View B (true hold-out for change 1): for each map, the smoothing is picked from [0.5, 0.75, 1, 1.25, 1.5, 2] on the
other 3 maps with `leave_one_map_out.pick_value` (keep rules 1-3 against v1, then the middle of the best plateau),
bar fixed at 5.0. Then the held-out map is scored. Like the v1 LOMO report, the training maps include their exam rows.

| Held-out map | n | chosen smoothing (plateau) | one meas. | after follow-up | v1 frozen after | worst cell |
|---|---|---|---|---|---|---|
| 4b | 139 | 0.5 (0.5) | 139 | 137 | 131 | 0 |
| 5b | 185 | 0.5 (0.5) | 185 | 183 | 180 | 0 |
| 5c | 139 | 0.5 (0.5-0.75) | 139 | 137 | 133 | 0 |
| 7c | 137 | 0.5 (0.5) | 137 | 136 | 136 | 0 |
| All | 600 | | 600 | **593** | 580 (v1 view B: 577) | 0 |

The score-based pick always takes 0.5 (the grid edge), for the reason given under change 1: its SNR reads high.
Saved v2 uses 1 on physical grounds. Either way, every held-out map is as good as or better than v1, and no true
Consistent is called Distinct.

### Exam (report only: exam seen before v2 was built, not a clean test)

| | one measurement | after follow-up | worst cell |
|---|---|---|---|
| v1 (frozen, the official result) | 300/300 | 291/300 | 0 |
| v2 | 300/300 | 295/300 | 0 |

Only noisy_spectrum changes: 21/30 -> 25/30 after follow-up. This was computed in memory. `results/exam_*` was not
touched and `tests/run_exam.py` was not run. No v2 value was chosen after seeing this.

## Limits

- v2 has one kept change, tuned on 30 noisy practice spots. The gain (6 practice cases) rests on a handful of spots near the SNR line.
- The answer key for noisy spots is itself a hidden-SNR threshold (`check_process_and_misses.md`), so near 5.0
  "right vs key" is partly luck. Change 2 shows this: it agrees with the true state but fails the key.
- The clean test for v2 is the Boundary set (held out, not opened here), scored with `agents_v2.run_case`.

## Re-run

```
python tests/tune_v2.py                                         # v1 vs v2 as saved, on practice
python tests/tune_v2.py --set v2.averaged_snr_smoothing_points=null --set measurement.min_snr_after_remeasure=4.7
python tests/tune_v2.py --set v2.line_scan_after_quality_fail=true
python tests/tune_v2.py --sweep v2.broad_left_shift_ratio_at_least=1.0,1.1,1.2,1.25,1.3,1.4
python tests/tune_v2.py --report                                # LOMO + exam (report only)
python -m pytest tests/test_agents_v2.py -q
```
