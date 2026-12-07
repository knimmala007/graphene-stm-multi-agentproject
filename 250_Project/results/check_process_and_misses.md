# Step 9 check: process and the follow-up misses

Written 7 Dec 2026 on branch `agents`, HEAD `8994081`. Nothing in `configs/`, `agents/`, `data/`, `src/` or
`results/exam_*` was changed to make this report. The exam was not re-run. All experiments ran in memory only.

Python used: `.venv/bin/python` (the system `python3` has no pandas). Scratch scripts for the experiments live
outside the repo (`misses.py` and `budget.py` in the session scratchpad); every number below can be checked with
the commands shown.

---

## 1. Process check

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Which config values changed in Step 6 | PASS (nothing old was changed; two new keys added) | see 1.1 |
| 2 | New rules written down in CLAUDE.md, config and code | PASS | see 1.2 |
| 2b | CLAUDE.md Step 6 says "Change values in config.yaml, never code" | **FLAG** | both Step 6 commits also changed agent code, see 1.2 |
| 3 | Freeze commit comes before the exam run | PASS | see 1.3 |
| 3b | Nothing in `configs/` or `agents/` changed after the freeze | PASS | `git diff e6bf137 HEAD -- configs/ agents/` is empty |
| 3c | Exam results created once and not touched since | PASS | see 1.3 |
| 4 | CLAUDE.md rules 1, 2, 4, 5, 7, 8 against the code | PASS, except rule 5 = **FLAG** (minor) | see 1.4 |

### 1.1 Values changed in `configs/config.yaml`

Command: `git log -p --format='=== %h %s' -- configs/config.yaml | grep -E '^(===|[-+][^-+])'`

| Commit | What changed | Old -> new |
|---|---|---|
| `41b0a2f` Step 6: strong-left-shift rule | added `spectroscopy.strong_left_shift_eV` | (did not exist) -> `0.08` |
| `22868f4` Step 6: SNR bar for averaged re-measures | added `measurement.min_snr_after_remeasure` | (did not exist) -> `4.7` |
| `e6bf137` Freeze thresholds before exam | added two comment lines only ("FROZEN 7 Dec 2026 ...") | no value changed |
| `4e95122` Step 6.1 (5-fold tuning tool) | did not touch config.yaml | - |

Every line in those diffs starts with `+`; there is no `-` line. So in Step 6 **no existing threshold was changed**
(0.04, 0.06, 0.95, 398.4, min_snr 5.0 are all as in the initial commit `e36e795`). Step 6 only added two new keys.

### 1.2 Where the two new rules appear

Command: `grep -n "strong_left_shift\|min_snr_after_remeasure" CLAUDE.md configs/config.yaml agents/orchestrator/orchestrator.py agents/measurement/measurement.py`

| Rule | CLAUDE.md | config.yaml | Code that reads it |
|---|---|---|---|
| `strong_left_shift_eV: 0.08` | lines 17-18 ("Step 6 addition: left shift >= 0.08 eV ...") | line 12 | `agents/orchestrator/orchestrator.py:60` reads it; used at `:83` (`shift <= -strong` -> `distinct_strong`); listed in the docstring at `:53` and in `RULES` at `:19` |
| `min_snr_after_remeasure: 4.7` | lines 19-20 ("Step 6 addition: after 2 re-measures ...") | line 31 | `agents/measurement/measurement.py:58` reads it in `averaged_quality_config`; used at `:74` for the averaged spectrum |

Both rules were in CLAUDE.md from the commit that added them (`git show <hash>:250_Project/CLAUDE.md | grep -c 'Step 6 addition'`
gives 1 at `41b0a2f` and 2 at `22868f4`, `e6bf137`, `57716f2` and later).

**FLAG (process, not a rule break in code):** CLAUDE.md Step 6 says "Change values in config.yaml, never code."
Both Step 6 commits also changed agent code:
`git show --stat 41b0a2f 22868f4` shows `orchestrator.py | 11 ++++++++--` (41b0a2f) and
`measurement.py | 18 +++...`, `orchestrator.py | 3 ++-` (22868f4). The changes add new rules rather than tune old
numbers, they were tested (`test_orchestrator.py`, `test_measurement.py` changed in the same commits) and recorded in
CLAUDE.md, and the numbers themselves live in config.yaml. But strictly, Step 6 changed code. Say so in the write-up.

### 1.3 Freeze before exam

| Command | Output |
|---|---|
| `git merge-base --is-ancestor e6bf137 57716f2 && echo yes` | `yes` (freeze is an ancestor of the exam commit) |
| `git log --format='%h %ad %s' --date=iso e6bf137 -1` | `e6bf137 2026-12-07 13:56:27 -0800 Freeze thresholds before exam` |
| `git log --format='%h %ad %s' --date=iso 57716f2 -1` | `57716f2 2026-12-07 13:57:03 -0800 Step 7: exam run (once) ...` |
| `git diff --stat e6bf137 HEAD -- configs/ agents/` | empty |
| `grep -n e6bf137 results/exam_summary.txt results/exam_summary.json` | `exam_summary.txt:1: ... frozen config at commit e6bf1370b01b...`; `exam_summary.json:2: "freeze_commit": "e6bf1370b01b..."` |
| `git log --oneline -- results/exam_predictions.csv results/exam_summary.txt` | only `57716f2` (created there, never modified since) |
| `git show --stat 57716f2` | adds `exam_predictions.csv` (301 lines), `exam_summary.json`, `exam_summary.txt` only |

The one commit between freeze and exam is `91bea01` (exam runner with a run-once guard, `tests/run_exam.py:56`
refuses to run if `results/exam_predictions.csv` exists). It touched `tests/` only. The tuning tool
(`tests/tune_practice.py`) has no reference to the exam split (`grep -n exam tests/tune_practice.py` is empty).

### 1.4 CLAUDE.md rules against the code (`agents/`)

| Rule | Result | Evidence (command -> output) |
|---|---|---|
| 1. Agents never read the answer key | PASS | `grep -rn --include='*.py' -E "expected_label\|\.key\b\|answer_key\|underlying\|\._rem\|\._scan" agents` -> no hits. Agents only use `case.spot`, `case.reference`, `case.V`, `case.xps_*`, `case.remeasure()`, `case.line_scan()` |
| 2. No LLM calls; deterministic | PASS | `grep -rni --include='*.py' -E "openai\|anthropic\|requests\|http\|llm\|langchain\|urllib" agents` -> no hits. No random numbers in agents; `remeasure()` returns stored spectra (see 3b) |
| 4. Thresholds only in config.yaml | PASS | `grep -rn --include='*.py' -E "(^\|[^0-9.])(0\.04\|0\.06\|0\.95\|398\.4\|0\.08\|4\.7\|5\.0\|0\.25\|13)([^0-9]\|$)" agents` -> only comments/docstrings (`orchestrator.py:57-59,154`, `measurement.py:7,11,90`). Only literal numbers in code are divide-by-zero guards (`1e-6`) and `SLACK = 1e-6` in `sample.py:9`. Config is read with `yaml.safe_load` (`agents/common.py:18`) |
| 5. Every function has a docstring and a test | **FLAG (minor)** | All 34 functions in `agents/` have a docstring (checked with `ast`). 15 helper functions are never named in `tests/test_*.py`: `remeasure_and_check`, `line_scan_shifts` (measurement); `clip01`, `error_bar`, `nearest_shift_line`, `agent_votes` (orchestrator); `measure_snr` (quality); `make_windows`, `in_window`, `check_data`, `measure_peak` (sample); `empty_verdict`, `count_extra_peaks`, `find_reference_peak`, `find_spot_peak` (spectroscopy). They are exercised only indirectly through the public agent tests. Agent tests pass: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_common.py tests/test_quality.py tests/test_spectroscopy.py tests/test_sample.py tests/test_measurement.py tests/test_orchestrator.py tests/test_frozen_config.py` -> `85 passed` |
| 7. No absolute paths | PASS | `grep -rn --include='*.py' -E "\"/\|'/\|/Users" agents` -> no hits. Root is found with `Path(__file__).resolve().parents[1]` (`agents/common.py:9`) |
| 8. No packages beyond requirements.txt | PASS | imports in `agents/`: numpy, scipy, yaml (pyyaml), plus standard library (`copy`, `sys`, `pathlib`). requirements.txt: numpy, scipy, pandas, pyyaml, pytest |

Small notes (not rule breaks):
- Config keys `measurement.remeasure_budget`, `line_scan_points`, `line_scan_step_nm` are not read by any agent; the
  budget comes from the `Case` object (`measurement.py:69` loops on `case.remeasures_left`).
- CLAUDE.md says `cases/{practice,exam}/` hold `manifest.csv` and `settings.json`. In fact the manifest is
  `data/synthetic_dataset/manifest.csv` and there is no `settings.json` anywhere (`find data -name settings.json` is empty).

---

## 2. The misses after follow-up

Found with `results/exam_predictions.csv` (9 rows where `expected != predicted`) and
`results/practice_predictions_followups.csv` (11 rows). `results/practice_predictions.csv` (one measurement) has 0
misses. In both follow-up files `expected` equals `expected_label_after_followup` for every row.
All 20 misses are `noisy_spectrum`. Re-running the frozen orchestrator in memory on all 60 noisy cases reproduces
exactly these 20 misses (11 practice, 9 exam).

The SNR and shift columns in the CSVs are from the FIRST call. The "avg" columns below come from re-running the
frozen agents in memory (orchestrator + measurement agent, frozen config). "Gen SNR" is the generator's own hidden
number from the manifest (`snr_single`, `snr_after_two_remeasures`). Err = standard error of the 3 single readings.

| Split | Case | Map | SNR 1st | SNR avg (bar 4.7) | Gen SNR x3 | Shift 1st | Shift avg | Err | Width ratio avg | Odd shape avg | N | Predicted (rule) | Key after follow-up | resolvable_by | Truth | True shift |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| practice | P0017 | 5c | 2.14 | 3.52 | 6.23 | -0.248 | -0.230 | 0.003 | 0.93 | yes | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.234 |
| practice | P0023 | 5b | 2.91 | 4.38 | 5.20 | -0.032 | -0.007 | 0.011 | 1.15 | no | no | Inconclusive (quality_fail) | Consistent | remeasure | Consistent | -0.005 |
| practice | P0058 | 5c | 2.44 | 4.30 | 5.22 | -0.232 | -0.214 | 0.009 | 0.89 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.210 |
| practice | P0079 | 4b | 2.07 | 3.99 | 5.22 | -0.130 | -0.129 | 0.011 | 0.74 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.134 |
| practice | P0136 | 4b | 3.01 | 4.69 | 6.10 | -0.131 | -0.134 | 0.019 | 0.89 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.136 |
| practice | P0161 | 4b | 2.41 | 4.56 | 5.89 | -0.132 | -0.127 | 0.001 | 0.97 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.136 |
| practice | P0164 | 5c | 2.22 | 4.31 | 6.05 | -0.178 | -0.189 | 0.021 | 0.78 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.200 |
| practice | P0205 | 5c | 2.43 | 4.14 | 5.51 | -0.204 | -0.196 | 0.001 | 1.08 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.200 |
| practice | P0241 | 5c | 2.29 | 4.54 | 7.20 | -0.205 | -0.200 | 0.001 | 1.14 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.200 |
| practice | P0272 | 5b | 2.30 | 3.47 | 5.18 | -0.134 | -0.119 | 0.009 | 1.16 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.110 |
| practice | P0291 | 5b | 2.61 | 4.02 | 5.35 | -0.083 | -0.102 | 0.007 | 0.99 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.114 |
| exam | E0009 | 4b | 3.93 | 5.68 | 6.53 | -0.153 | -0.137 | 0.012 | 1.09 | yes | yes | Inconclusive (odd_shape) | Distinct | remeasure | Distinct | -0.139 |
| exam | E0026 | 5c | 2.30 | 3.71 | 5.03 | -0.206 | -0.226 | 0.012 | 0.89 | yes | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.219 |
| exam | E0066 | 7c | 2.42 | 4.78 | 4.86 | -0.021 | -0.001 | 0.008 | 0.97 | no | no | **Consistent** (consistent) | Inconclusive | none | Consistent | -0.004 |
| exam | E0094 | 4b | 2.97 | 4.78 | 5.24 | -0.094 | -0.105 | 0.011 | 0.86 | yes | yes | Inconclusive (odd_shape) | Distinct | remeasure | Distinct | -0.128 |
| exam | E0205 | 5b | 2.43 | 4.17 | 6.23 | -0.138 | -0.102 | 0.012 | 0.75 | yes | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.110 |
| exam | E0210 | 5b | 2.86 | 4.66 | 5.58 | -0.001 | +0.001 | 0.007 | 1.04 | no | yes | Inconclusive (quality_fail) | Consistent | remeasure | Consistent | 0.000 |
| exam | E0212 | 4b | 2.73 | 4.58 | 5.91 | -0.127 | -0.115 | 0.006 | 0.88 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.119 |
| exam | E0258 | 4b | 1.97 | 4.66 | 5.08 | -0.116 | -0.142 | 0.014 | 1.07 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.136 |
| exam | E0265 | 4b | 2.84 | 4.65 | 5.32 | -0.113 | -0.123 | 0.018 | 0.79 | no | yes | Inconclusive (quality_fail) | Distinct | remeasure | Distinct | -0.137 |

---

## 3. Why they fail

Over all 60 noisy cases (both splits): doped (key Distinct) 13 right / 17 missed; pristine (key Consistent) 24 right /
2 missed; key Inconclusive 3 right / 1 "missed".

**Pattern A: the averaged spectrum fails the SNR gate even though the shift is clear (17 cases: 15 Distinct,
2 Consistent).** They end on rule `quality_fail`: P0017, P0023, P0058, P0079, P0136, P0161, P0164, P0205, P0241,
P0272, P0291, E0026, E0205, E0210, E0212, E0258, E0265. Their averaged SNR is 3.47-4.69, just under the 4.7 bar.
(P0017, E0026, E0205 are also odd-shaped, but quality is checked first.) The shift itself is not in doubt:
- For the 15 Distinct ones the averaged shift is -0.10 to -0.23 eV, at least 3.4 error bars beyond the -0.06 line
  (E0265: |-0.123 + 0.06| / 0.018 = 3.4; P0017: 34 bars), and within 0.014 eV of the generator's true shift. Every one
  is also past the 0.08 strong-shift line with nitrogen present, so `distinct_strong` would fire if quality passed.
- For P0023 and E0210 (Consistent) the averaged |shift| is 0.007 and 0.001 eV, 3.0 and 5.6 error bars inside the
  0.04 line.

Why the SNR reads low: our quality agent's SNR (smoothed peak height / point-to-point noise) reads lower than the
generator's hidden SNR, and more so for doped spectra. Agent avg SNR / generator SNR x3: doped median 0.77
(range 0.57-1.05), pristine median 0.94 (range 0.76-1.08). Same for one measurement: doped 0.81, pristine 0.92.
A likely reason is that smoothing (2 points) cuts the top off the narrower doped peak more than the wider pristine
one. The code already notes this at `agents/measurement/measurement.py:55-56`.

**Pattern B: the averaged spectrum passes quality but shows an "odd shape" (2 cases: E0009, E0094).** SNR avg 5.68 and
4.78 (pass), shift clearly far left, but leftover noise makes an extra bump in the fit window, so the rule
`odd_shape` (`orchestrator.py:70`) returns Inconclusive before the shift is looked at.

**Pattern C: the agents are right and the key says Inconclusive (1 case: E0066).** Map 7c, pristine, true shift
-0.004 eV, averaged shift -0.001 +/- 0.008 eV, SNR avg 4.78 (passes 4.7), no nitrogen -> Consistent. The key says
Inconclusive only because the generator's hidden SNR x3 is 4.86, just under its own 5.0 line (`resolvable_by = none`).
This is the only miss in the "dangerous" direction (a confident label where the key wanted Inconclusive), and the
label matches the underlying truth.

---

## 4. Could a better follow-up fix them?

**Is `remeasure()` reproducible?** Yes. `Case.remeasure()` (`src/dataset/generate_dataset.py:411-417`) just returns
the next stored spectrum from the JSON file; no random numbers are drawn when it is called. The stored spectra were
made by `build_case` with `np.random.SeedSequence([250, split, idx])` (`generate_dataset.py:242`).

**How the experiment works.** Only 2 re-measures are stored, so to try 4, 8 and 16 I rebuilt each noisy case in
memory with the generator's own `build_case` (same seed 250, same index), with `REMEASURE_BUDGET` set to 16 in memory
only. The random draws before the re-measure loop are unchanged, so the spot and the first two re-measures came out
**identical** to the stored ones (max difference 0.0). Each extra re-measure is a fresh, independently seeded draw
with the same tip drift and noise as the real ones. Then I ran exactly the frozen pipeline (average, quality with the
4.7 bar, spectroscopy, error bar, `judge_followup`) with the case's own XPS verdict. No file was written.
Nothing here is allowed to change the frozen exam result; it only answers "would more data help?".

Result over all 60 noisy cases (30 practice + 30 exam):

| Follow-up | Correct vs key (of 60) | Of the 20 misses, fixed | Correct at budget 2, now wrong vs key | Matches underlying truth (of 60) | Confident label that is wrong vs truth |
|---|---|---|---|---|---|
| 2 re-measures (frozen, today) | 40 | 0 | 0 | 38 | 0 |
| 4 re-measures | 55 | 18 | 3 (P0015, P0049, P0095) | 57 | 0 |
| 8 re-measures | 56 | 19 | 3 (P0015, P0049, E0041) | 60 | 0 |
| 16 re-measures | 56 | 19 | 3 (P0015, P0049, E0041) | 60 | 0 |
| 2 re-measures + middle 3 line-scan points (+-0.25 nm) | 55 | 18 | 3 (P0015, P0049, E0041) | 59 | 0 |
| 2 re-measures + middle 5 line-scan points (+-0.5 nm) | 56 | 19 | 3 (P0015, P0049, E0041) | 60 | 0 |
| 2 re-measures + all 13 line-scan points | 51 | 15 | 4 (adds P0133) | 55 | 0 |

How to read the "now wrong" column:
- P0015, P0049 (pristine) and E0041 (doped) have key **Inconclusive** with `resolvable_by = none`, because their hidden
  SNR x3 is 4.92, 4.95 and 4.94, just below 5.0. With more data the agents give Consistent, Consistent and Distinct,
  which **match the underlying truth**. They are "wrong" only against the key.
- P0095 at budget 4 is a real flip: it goes from Distinct to Inconclusive (`odd_shape`). It is safe (no wrong
  confident label) and is fixed again at budget 8.
- P0133 with the full 13-point scan is a real flip: Consistent -> Inconclusive (`still_uncertain`), because the far
  scan points are different positions and widen the error bar.
- No follow-up in the table ever produced a confident label that disagrees with the underlying truth.

What this means:
- **Yes, more data fixes them.** At 8 re-measures 19 of 20 misses are fixed; the only one left is E0066, where the agents
  already agree with the truth. The misses are a budget-and-SNR-gate problem, not a shift-measuring problem.
- **Inside today's budget there is unused data.** The measurement agent never uses the line scan for `quality_fail`
  (`measurement.py:23-28`). Adding the 5 middle line-scan spectra (+-0.5 nm) to the average gives the same result as 8
  re-measures. The full 13-point scan is worse (the far ends are not the same spot: 3 doped cases become `not_narrow`).
- **But this cannot be used now.** It is a code change to the measurement agent and I found it while looking at exam
  cases. Applying it would break the "tune on practice, freeze, run exam once" rule. If the owner wants it, it must be
  chosen on practice only (on practice alone it would move noisy cases from 19/30 to 28/30) and then needs a fresh
  held-out test (for example leave-one-map-out). Also note the line scan reads neighbouring rows across the
  practice/exam split (Known limits in CLAUDE.md), so this fix would lean further on that leak.

---

## 5. Is the answer key uncertain there?

How the key is made (`src/dataset/generate_dataset.py`, read only):
- `:320-322` noisy spot noise is set so the hidden single-measurement SNR is uniform in 2.8-4.2.
- `:351` `snr3 = snr_single * sqrt(1 + 2)` (assumes averaging 3 curves is perfect).
- `:354-356` if `snr3 >= 5.0` (`--snr-threshold`, default 5.0 at `:477`) then key = underlying truth,
  `resolvable_by = remeasure`; otherwise key stays Inconclusive.
- So any noisy case with hidden `snr_single >= 2.887` is called resolvable: 56 of the 60 noisy cases.

Plain answers:
1. **For 19 of the 20 misses the key is reasonable on the physics.** After 2 re-measures the averaged shift is within
   0.014 eV of the true shift and 3-34 error bars from the deciding line, so the evidence to decide IS there. What
   blocks the agents is their own SNR gate, whose estimate reads about 23% low on averaged doped spectra. In that sense
   the key labels as "resolvable" cases that **our** quality check cannot pass with 2 re-measures, but that is a
   mismatch between two SNR definitions, not a wrong key.
2. **The key does label as "resolvable" something no agent can see.** The key decides with the generator's hidden
   SNR (clean peak amplitude / true noise sigma) against 5.0. An agent can only estimate SNR from the noisy data. Two
   cases side by side: E0026 (hidden SNR x3 = 5.03 -> key Distinct) and E0041 (4.94 -> key Inconclusive) are both doped
   with shifts around -0.11 to -0.22 eV, yet the key wants opposite kinds of answer. Our agents measure E0026's average
   at SNR 3.71. A 0.09 difference in a hidden number decides the key.
3. **Near the 5.0 line the key is uncertain.** All four `resolvable_by = none` noisy cases sit at hidden SNR x3
   4.86-4.95. In E0066 the agents already give the true label (Consistent) at budget 2; with more data they also give
   the true label for P0015, P0049, E0041. Scoring those as misses punishes a correct answer. E0066 should be described
   as "key is strict" rather than "agent error".

Honest "limits" slide, in one sentence: *The 20 follow-up misses are noisy spectra where the shift is already clear
after 2 re-measures but our SNR check (which reads low on narrow doped peaks) stops the call; 8 re-measures, or the 5
middle line-scan points we already have, would fix 19 of 20 with no wrong confident label, and the last one (E0066) is
a case where the agents match the truth but the key, set by a hidden SNR just under 5.0, says Inconclusive.*

---

## 6. Rule flags (found, not fixed)

1. **Step 6 changed code, not only config** (CLAUDE.md Step 6: "Change values in config.yaml, never code").
   `41b0a2f` changed `agents/orchestrator/orchestrator.py`; `22868f4` changed `agents/measurement/measurement.py` and
   `orchestrator.py`. The new rules are recorded in CLAUDE.md lines 17-20 and tested, and their numbers are in config,
   so this is a documented deviation, but it should be stated in the write-up.
2. **Rule 5 (minor):** 15 helper functions in `agents/` have no test that names them (list in 1.4). All have docstrings
   and the public agents are tested (85 tests pass).
3. **Doc mismatch (minor):** CLAUDE.md folder map says `cases/{practice,exam}/` contain `manifest.csv` and
   `settings.json`; the manifest is at `data/synthetic_dataset/manifest.csv` and `settings.json` does not exist.
4. **Scoring note:** the CLAUDE.md Step 9 text says the misses are all "noisy cases after follow-up". True, but one of
   them (E0066) is a Consistent call the key marks Inconclusive, not a failed follow-up.

No violation of rules 1, 2, 4, 7 or 8 was found, and the freeze-before-exam order is correct.
