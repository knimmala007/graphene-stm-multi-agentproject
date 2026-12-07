# Leave-one-map-out check

Made by `python tests/leave_one_map_out.py`. Every case comes from one of 4 STM maps (4b, 5b, 5c, 7c).
Scores: one measurement = first_label vs expected_label; after follow-up = label vs expected_label_after_followup. Worst cell = true Consistent called Distinct.

## View A: frozen config, score per map

**Not a true hold-out: the frozen thresholds were tuned on practice rows of all 4 maps.** This view only shows whether any one map is harder than the others.

| map | n (practice+exam) | one measurement | after follow-up | worst cell (one / follow-up) |
|---|---|---|---|---|
| 4b | 139 | 139/139 (100.0%) | 131/139 (94.2%) | 0 / 0 |
| 5b | 185 | 185/185 (100.0%) | 180/185 (97.3%) | 0 / 0 |
| 5c | 139 | 139/139 (100.0%) | 133/139 (95.7%) | 0 / 0 |
| 7c | 137 | 137/137 (100.0%) | 136/137 (99.3%) | 0 / 0 |

Per case type (cases right / cases):

| case type | 4b one meas. | 4b follow-up | 5b one meas. | 5b follow-up | 5c one meas. | 5c follow-up | 7c one meas. | 7c follow-up |
|---|---|---|---|---|---|---|---|---|
| clean_doped | 49/49 | 49/49 | 60/60 | 60/60 | 51/51 | 51/51 | - | - |
| clean_pristine | 27/27 | 27/27 | 34/34 | 34/34 | 27/27 | 27/27 | 22/22 | 22/22 |
| doped_missing_xps | 11/11 | 11/11 | 30/30 | 30/30 | 19/19 | 19/19 | - | - |
| grey_zone_shift | 15/15 | 15/15 | 24/24 | 24/24 | 9/9 | 9/9 | 22/22 | 22/22 |
| noisy_spectrum | 21/21 | 13/21 | 19/19 | 14/19 | 10/10 | 4/10 | 10/10 | 9/10 |
| patch_edge_right | - | - | - | - | - | - | 60/60 | 60/60 |
| tip_offset_pristine | 16/16 | 16/16 | 18/18 | 18/18 | 23/23 | 23/23 | 23/23 | 23/23 |

Sanity check (passed): summed over the 4 maps, the per-split totals equal the saved results.

| split | one measurement (here / saved) | after follow-up (here / saved) | n |
|---|---|---|---|
| practice | 300 / 300 | 289 / 289 | 300 |
| exam | 300 / 300 | 291 / 291 | 300 |

## View B: true hold-out of the two Step 6 values

For each map, `strong_left_shift_eV` and `min_snr_after_remeasure` are chosen using ONLY the other 3 maps (their practice + exam cases); then the held-out map is scored with the chosen values. All other settings stay at the frozen values. Changes are made in memory; config.yaml is not changed.

Selection rule (reuses `keep_change` from tests/tune_practice.py):
1. Start from the config as it was before Step 6 (both settings removed).
2. Try strong_left_shift_eV = 0.065-0.12 (12 values). A value is kept only if keep_change rules 1-3 pass on the training cases (5 stratified folds of the 3 training maps): it gains on one score without losing the other, helps or ties in at least 4 of 5 folds, calls no true Consistent Distinct, and adds no new wrong-Consistent call.
3. The plateau = kept values with the most training cases right (one measurement + follow-up added). Pick the middle of the plateau (lower middle if the count is even), as Step 6 did.
4. With that strong value in place, repeat steps 2-3 for min_snr_after_remeasure = 4.5-5 (11 values).
5. If no value is kept, the setting stays off (shown as 'off').
Adaptation: Step 6 used the practice folder only; here the 'training set' is all cases of 3 maps. Rules 4-6 of Step 6 (physical reason, at most 3 changes) are owner judgement and are not automated; this is why the automatic middle can differ from the frozen 0.08 (which Step 6 chose for a physical reason: the generator's doped-row definition).

| held-out map | train n | chosen strong (frozen 0.08) | strong plateau | frozen 0.08 in plateau? | chosen snr (frozen 4.7) | snr plateau | frozen 4.7 in plateau? | snr plateau if strong = 0.08 | frozen 4.7 in that plateau? |
|---|---|---|---|---|---|---|---|---|---|
| 4b | 461 | 0.09 | 0.065-0.12 (12 values) | yes | 4.8 | 4.8-4.85 (2 values) | no | 4.8-4.85 (2 values) | no |
| 5b | 415 | 0.075 | 0.065-0.09 (6 values) | yes | 4.85 | 4.8-4.95 (4 values) | no | 4.8-4.95 (4 values) | no |
| 5c | 461 | 0.075 | 0.065-0.09 (6 values) | yes | 4.8 | 4.8-4.85 (2 values) | no | 4.8-4.85 (2 values) | no |
| 7c | 463 | 0.075 | 0.065-0.09 (6 values) | yes | 4.55 | 4.55 | no | 4.55 | no |

(The 'snr plateau' column is found with that fold's chosen strong value in place; the last two columns repeat the search with the frozen strong value 0.08 in place.)

Kept values (pass keep_change rules 1-3) and keep_change's verdict on the frozen pair (0.08, 4.7) against (0.08, snr off), on each fold's training cases:

| held-out map | strong values kept | snr values kept | verdict on frozen snr 4.7 |
|---|---|---|---|
| 4b | 0.065, 0.07, 0.075, 0.08, 0.085, 0.09, 0.095, 0.1, 0.105, 0.11, 0.115, 0.12 | 4.8, 4.85, 4.9, 4.95 | Rule 3 fails: new wrong Consistent (follow-up): E0066. |
| 5b | 0.065, 0.07, 0.075, 0.08, 0.085, 0.09, 0.095, 0.1, 0.105, 0.11, 0.115, 0.12 | 4.8, 4.85, 4.9, 4.95 | Rule 3 fails: new wrong Consistent (follow-up): E0066. |
| 5c | 0.065, 0.07, 0.075, 0.08, 0.085, 0.09, 0.095, 0.1, 0.105, 0.11, 0.115, 0.12 | 4.8, 4.85, 4.9, 4.95 | Rule 3 fails: new wrong Consistent (follow-up): E0066. |
| 7c | 0.065, 0.07, 0.075, 0.08, 0.085, 0.09, 0.095, 0.1, 0.105, 0.11, 0.115, 0.12 | 4.55, 4.6, 4.65, 4.7, 4.75, 4.8, 4.85, 4.9 | Rules 1-3 pass. |

Held-out score with the chosen values:

| held-out map | n | one measurement | after follow-up | worst cell (one / follow-up) | frozen config on same map (one / follow-up) |
|---|---|---|---|---|---|
| 4b | 139 | 139/139 (100.0%) | 131/139 (94.2%) | 0 / 0 | 139 / 131 |
| 5b | 185 | 185/185 (100.0%) | 178/185 (96.2%) | 0 / 0 | 185 / 180 |
| 5c | 139 | 139/139 (100.0%) | 132/139 (95.0%) | 0 / 0 | 139 / 133 |
| 7c | 137 | 137/137 (100.0%) | 136/137 (99.3%) | 0 / 0 | 137 / 136 |
| **all 4 held-out maps** | 600 | 600/600 (100.0%) | 577/600 (96.2%) | | |

Held-out per case type (cases right / cases):

| case type | 4b one meas. | 4b follow-up | 5b one meas. | 5b follow-up | 5c one meas. | 5c follow-up | 7c one meas. | 7c follow-up |
|---|---|---|---|---|---|---|---|---|
| clean_doped | 49/49 | 49/49 | 60/60 | 60/60 | 51/51 | 51/51 | - | - |
| clean_pristine | 27/27 | 27/27 | 34/34 | 34/34 | 27/27 | 27/27 | 22/22 | 22/22 |
| doped_missing_xps | 11/11 | 11/11 | 30/30 | 30/30 | 19/19 | 19/19 | - | - |
| grey_zone_shift | 15/15 | 15/15 | 24/24 | 24/24 | 9/9 | 9/9 | 22/22 | 22/22 |
| noisy_spectrum | 21/21 | 13/21 | 19/19 | 12/19 | 10/10 | 3/10 | 10/10 | 9/10 |
| patch_edge_right | - | - | - | - | - | - | 60/60 | 60/60 |
| tip_offset_pristine | 16/16 | 16/16 | 18/18 | 18/18 | 23/23 | 23/23 | 23/23 | 23/23 |

## Notes

- View B uses exam-split cases of the training maps. It is a separate experiment and changes nothing about the frozen exam result (results/exam_*), which was run once with the frozen config.
- The plateau counts kept values only. A value rejected by rule 3 (a new wrong-Consistent call) can still have more training cases right than the plateau; the verdict table names the case that blocks it.
- Only the two values tuned in Step 6 are re-chosen per fold. The other thresholds came from the slides, not from tuning on this data, so they are left at their frozen values.
- Case types are not spread evenly over the maps: 4b has no patch_edge_right; 5b has no patch_edge_right; 5c has no patch_edge_right; 7c has no clean_doped, doped_missing_xps. So a held-out map can contain a case type the training maps never showed (or none of a type they did).
- Holding out a whole map removes the neighbouring-row problem for the tuned values. But all maps still share one XPS curve and the same synthetic noise recipe, so this is still not a test on a new lab's samples.
