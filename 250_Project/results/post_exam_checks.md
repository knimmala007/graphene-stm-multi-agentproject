# Post-exam checks (Step 9)

Report only. The exam was run once (commit `57716f2`, after the freeze commit `e6bf137`). Nothing in `configs/`, `agents/`,
`data/` or `src/` changed during these checks. `results/exam_predictions.csv` and `results/exam_summary.txt` have the same checksum
before and after. Full tests: **126 passed**.

Detailed reports: `check_process_and_misses.md` (checks 1–2), `leave_one_map_out.md` (check 3), `ablation.md` (check 4).
The orchestrator re-ran each subagent's key claims (commands below) before merging.

## 1. Process check

| Check | Result | Evidence |
|---|---|---|
| Values changed in Step 6 | **None changed; 2 keys added** | `git log -p -- configs/config.yaml`: `41b0a2f` adds `strong_left_shift_eV: 0.08`, `22868f4` adds `min_snr_after_remeasure: 4.7`, `e6bf137` adds only comments. 0.04 / 0.06 / 0.95 / 398.4 / 5.0 untouched. |
| New rules | 2: strong left shift (≥0.08 eV + nitrogen → Distinct even if not narrower); SNR bar 4.7 for the averaged spectrum | config.yaml, `agents/orchestrator/orchestrator.py`, `agents/measurement/measurement.py`, CLAUDE.md "Decision rules" |
| CLAUDE.md lists them | **PASS** (after Step 9.0) | The working copy had dropped the two lines; restored in `8994081`. |
| Freeze before exam | **PASS** | `git merge-base --is-ancestor e6bf137 57716f2` succeeds; `git diff e6bf137 HEAD -- configs agents` is empty; `exam_summary.txt` line 1 names `e6bf137`; `exam_predictions.csv` only touched in `57716f2`. |
| Rule 1: agents never read the answer key | PASS | no `expected_label` / `answer_key` in `agents/` |
| Rule 2: no LLM calls | PASS | no openai/anthropic/requests in `agents/` |
| Rule 4: thresholds only in config | PASS | numbers appear only in comments/docstrings; config read with `yaml.safe_load` |
| Rule 7: relative paths | PASS | no absolute paths in agents or new scripts |
| Rule 8: no new dependencies | PASS | numpy, scipy, yaml, pandas, stdlib only |

### Flags (found, not fixed)
1. **Step 6 changed agent code, not only config.** CLAUDE.md Step 6 says "Change values in `config.yaml`, never code". But
   `git show --stat 41b0a2f 22868f4` shows edits to `orchestrator.py` (+11/−2, +3/−1) and `measurement.py` (+18/−1). A new rule
   needs code to read the new key, so this was probably unavoidable. It was documented and tested, and it happened before the freeze. **Say so in the write-up.**
2. **Rule 5, minor:** all 34 agent functions have docstrings, but 15 helpers (e.g. `measure_snr`, `find_spot_peak`, `remeasure_and_check`)
   are tested only indirectly through the agent tests.
3. **CLAUDE.md folder map is out of date:** it says `cases/{practice,exam}/` hold `manifest.csv` and `settings.json`. The manifest is at
   `data/synthetic_dataset/manifest.csv` and there is no `settings.json`. Not fixed: ask the owner.
4. Config keys `measurement.remeasure_budget`, `line_scan_points`, `line_scan_step_nm` are not read by any agent (the budget comes from the
   case). Not a rule break.

## 2. The misses after follow-up (9 exam, 11 practice: all noisy_spectrum)

Verified: `exam_predictions.csv` has 9 rows with `expected != predicted`, `practice_predictions_followups.csv` has 11, all `noisy_spectrum`.

| Pattern | Cases | Why it fails |
|---|---|---|
| A. Averaged SNR just under the bar | 17 (15 true Distinct, 2 true Consistent) | Averaged SNR 3.47–4.69 < 4.7, so the call stays Inconclusive. The shift itself is clear (Distinct ones −0.10 to −0.23 eV). Our SNR estimate reads low on doped peaks (median 0.77× the generator's hidden SNR vs 0.94× on pristine). |
| B. Odd shape after averaging | 2 (E0009, E0094) | Pass quality, but the odd-shape flag keeps them Inconclusive. |
| C. Agents right, key says Inconclusive | 1 (E0066) | Agents say Consistent (−0.001 ± 0.008 eV). True shift −0.0041 eV, true answer Consistent. The key says Inconclusive only because the hidden SNR after two re-measures is 4.86 < 5.0. Checked in the case file. |

**Could a better follow-up fix them?** Yes, but it can't be applied to this exam. The case was rebuilt in memory with the generator's
seeded `build_case` (the first 2 re-measures came out identical to the stored ones, so this is reproducible). Over all 60 noisy cases:

| Follow-up | Right vs key | Misses fixed | Right before, now disagree with key |
|---|---|---|---|
| 2 re-measures (today) | 40/60 | 0/20 | 0 |
| 4 re-measures | 55/60 | 18/20 | 3 |
| 8 or 16 re-measures | 56/60 | 19/20 | 3 |
| 2 re-measures + middle 5 line-scan points | 56/60 | 19/20 | 3 |

At 8 re-measures, 2 of the 3 "now disagree" cases (P0015, P0049) and E0041 are keyed Inconclusive, but the agents give the *true* answer.
The middle-5 line-scan option fits inside today's budget (the agent currently never uses the line scan after a quality failure). It was found by looking at exam
cases, so applying it would break the freeze. It would have to be chosen on practice alone and tested on new data.

**Is the key uncertain?** Yes, near its hidden SNR line. The generator (`generate_dataset.py` ~lines 351–356) sets the key to the true label
only if the hidden `snr_single × √3 ≥ 5.0`. The agents never see that number. E0026 (hidden 5.03, key Distinct) and E0041 (hidden 4.94, key
Inconclusive) are both clearly doped, yet the key expects different labels. For 19 of the 20 misses the key is fair: our SNR check is
too strict for doped peaks. For E0066 the key itself is the questionable part.

## 3. Harder test: leave-one-map-out

| Held-out map | n | View A: frozen, one meas. | View A: after follow-up | View B: retuned w/o this map, after follow-up | Chosen (strong, SNR) |
|---|---|---|---|---|---|
| 4b | 139 | 139/139 | 131 (94.2%) | 131 | 0.09, 4.8 |
| 5b | 185 | 185/185 | 180 (97.3%) | 178 | 0.075, 4.85 |
| 5c | 139 | 139/139 | 133 (95.7%) | 132 | 0.075, 4.8 |
| 7c | 137 | 137/137 | 136 (99.3%) | 136 | 0.075, 4.55 |
| **All** | 600 | **600/600** | **580/600** | **577/600 (96.2%)** | frozen: 0.08, 4.7 |

- View A is **not a true hold-out** (thresholds were tuned on practice rows from all 4 maps). Its totals add back to the saved results (300/289 practice, 300/291 exam). The script asserts this.
- View B is the honest hold-out. One-measurement accuracy holds at 100%, and follow-up loses only 3 cases. No true Consistent is called Distinct.
- **0.08 (strong shift) is inside every fold's plateau: robust.** **4.7 (SNR bar) is inside none: data-dependent.** In 3 folds the
  keep rule rejects 4.7 because of a single case (E0066, the same key-uncertain case as above).
- Limits: case types are tied to maps (patch_edge_right exists only in 7c), and view B trains on exam-split rows of the other maps. The Boundary case type was
  not generated (open item 1). That needs the generator and your OK.

## 4. Ablation: what each agent adds

Accuracy out of 300. Levels 1–3 scored against `expected_label`; level 4 and "no follow-up" against `expected_label_after_followup`.

| Level | Practice | Exam | Main effect |
|---|---|---|---|
| 1. Shift only | 238 | 238 | fails all doped_missing_xps and noisy cases |
| 2. + width | 242 | 240 | throws away 8–10 real doped spots |
| 2q. + quality (added by the subagent) | 263 | 265 | noisy cases → 30/30 Inconclusive |
| 3. + XPS (full first call) | 300 | 300 | doped_missing_xps → 30/30; strong-shift rule wins back the doped spots |
| 3, scored against the after-follow-up key (no follow-up) | 242 | 242 | baseline for the follow-up gain |
| 4. + follow-up | 289 | 291 | line scans fix all 30 patch_edge_right; re-measures fix 17–19 noisy |

Sanity checks (asserted): levels 3 and 4 match the saved prediction CSVs row for row. No level calls a true Consistent Distinct.
Caveat: `expected_label` comes from the case type, and the case types were designed around these rules. So 100% means the agents apply
the rules correctly on realistic curves, not that they work on a new lab's samples.

## Honest limits (for the slide)
- All 20 follow-up misses are noisy spots. 19 are our SNR check being too strict for doped peaks, and 1 is a borderline answer key.
- A bigger follow-up would fix most of them, but choosing it now would use exam knowledge, so it stays future work.
- Held out by map, the method keeps 100% on one measurement. The tuned SNR bar (4.7) is the fragile value, and the strong-shift value (0.08) is robust.
- Synthetic data from 4 maps and 1 XPS curve. Not proof on a new lab's samples.

## Part 2 (added later): Boundary cases, ablation of every agent, v2, strong rule undone

Everything here was made **after the exam**. Only "v1 frozen, exam" is a clean, run-once score.

**Boundary case type** (`results/boundary_v1.md`): 60 mixed-site spots from maps 4b/5b/5c (7c has none); the answer is Inconclusive.
The 600 practice/exam cases rebuild byte-for-byte (fingerprints checked by the orchestrator).

**Ablation of every agent** (`results/ablation.md`), leave one agent out, after follow-up (practice / exam, full = 289 / 291):

| Removed | Practice | Exam | Main loss |
|---|---|---|---|
| Measurement agent | 242 (−47) | 242 (−49) | noisy + patch_edge_right |
| Sample agent (XPS) | 259 (−30) | 261 (−30) | doped_missing_xps |
| Strong-left-shift rule | 281 (−8) | 282 (−9) | clean_doped |
| Quality agent | 283 (−6) | 289 (−2) | noisy (−15/−19 on one measurement) |
| Width test | 289 (0) | 291 (0) | redundant once the strong rule exists |
| Odd-shape check | 289 (0) | 293 (+2) | adds nothing here |

Weakest link: the SNR check on the averaged spectrum, which causes 17 of the 20 follow-up misses.

**Versions compared** (`results/compare_configs.md`), one measurement / after follow-up:

| System | Practice | Exam | Boundary |
|---|---|---|---|
| v1 frozen | 300 / 289 | 300 / 291 | 29 / 28 (31 wrong Distinct) |
| v1 without strong rule | 292 / 281 | 290 / 282 | 59 / 59 (1 wrong Distinct) |
| v2 (SNR fix, tuned on practice) | 300 / 295 | 300 / 295 | 29 / 28 (31 wrong Distinct) |

**Limits-slide sentence:** the Step 6 strong-left-shift rule lifted practice to 300/300, but Boundary shows it calls mixed sites
Distinct (31/60). Removing it fixes Boundary but loses 8–9 doped spots, so no single rule set wins everywhere. v2's SNR fix
targets a different weakness (noisy spots). Frozen v1 and its 291/300 exam stay the official result.

## Re-run (from the project root, `.venv` active)
```
python tests/ablation.py
python tests/leave_one_map_out.py
python tests/run_boundary.py --config configs/config.yaml --out results/boundary_v1.md --label "frozen v1"
python tests/compare_configs.py
python tests/tune_v2.py --report
python -m pytest tests -q
git log -p -- configs/config.yaml
git merge-base --is-ancestor e6bf137 57716f2 && echo freeze-before-exam
```
