# CLAUDE.md — Multi-Agent Comparison of Candidate Sites with Pristine Graphene in STM Data

ENGR 250 course project. The owner is a beginner at projects: explain what you do in plain words,
keep code simple, and prefer small steps over clever ones. The owner must be able to explain the
architecture and data flow from memory, so end each session with a short "what we built and how data flows" summary.

## What the project does
One measured STM spot is compared with a clean (pristine) reference curve taken with the same tip.
Rule-based agents plus an Orchestrator label it **Consistent**, **Distinct** or **Inconclusive**.
Consistent = looks like pristine graphene. Distinct = differs the way nitrogen would cause.
The agents never "place" nitrogen; they judge one measured spot.

Decision rules (values live in `configs/config.yaml`, never hard-code them):
- shift = peak position at the spot minus peak position in the reference (negative = moved left)
- |shift| < 0.04 eV -> Consistent
- left shift >= 0.06 eV AND narrower peak (width ratio < 0.95) AND XPS N 1s peak at 398.4 eV -> Distinct
- Step 6 addition: left shift >= 0.08 eV (`strong_left_shift_eV`) AND XPS N 1s peak -> Distinct even if the peak
  is not narrower (width is unreliable, especially after averaging re-measures). Kept by the 5-fold check.
- Step 6 addition: after 2 re-measures, the averaged spectrum's quality check uses `min_snr_after_remeasure`
  (4.7) instead of `min_snr` (5). The first call is unchanged. Kept by the 5-fold check.
- everything else (including the 0.04–0.06 grey zone) -> Inconclusive, then use the follow-up budget:
  2 re-measures and 1 line scan (13 points, 0.25 nm apart)

## Folder map (read README.md for the full tree)
- `data/synthetic_dataset/cases/{practice,exam}/` 300 JSON cases each
- `data/synthetic_dataset/manifest.csv` one row per case (both splits). The generator also writes `settings.json` next to it,
  but that file is not in the repo.
- `data/digitised/` curves digitised from the paper; `data/validation/` baseline results
- `data/digitised/spectra/` holds all six generator inputs (4 maps, FER tracks, XPS). Regenerate with
  `python src/dataset/generate_dataset.py --templates data/digitised/spectra --out data/synthetic_dataset --no-zip`
  (add `--boundary 60 --boundary-only` for the Boundary set)
- `src/dataset/generate_dataset.py` builds the 600 cases and holds the `Case` loader, `fer_fit` and `baseline_label`
- `agents/` one folder per agent: frozen v1, the agents behind the exam result
- `configs/config.yaml` frozen v1 thresholds; `tests/` scorers, exam runner and tests
- Built after the exam (report only, never used for the exam result):
  `data/synthetic_dataset/cases/boundary/` 60 Boundary cases (B0001-B0060) + `manifest_boundary.csv`;
  `agents_v2/` + `configs/config_v2.yaml` v2 agents (fairer SNR on averaged spectra), tuned on practice only;
  `configs/config_no_strong.yaml` = frozen config without the Step 6 strong-left-shift rule;
  `tests/compare_configs.py` scores v1, v1-no-strong and v2 on practice, exam and Boundary
- `docs/handoff_deck_source/` source of the 42-slide handoff deck (do not edit)
- `docs/UI_SPEC.md` full spec for the Streamlit demo (Session 4)

## Rules you must follow
1. **Practice vs exam.** Tune thresholds on `practice` ONLY. Freeze them. Run `exam` once at the end.
   Never read `expected_label` or `expected_label_after_followup` inside an agent. Only the scorer may use them.
2. Agents are plain Python functions: take a `Case`, return a verdict dict (label or flag, the numbers used,
   a one-line reason). No LLM calls inside agents. Peak fitting must stay deterministic and testable.
3. Do not edit anything in `data/` or `src/dataset/generate_dataset.py` unless the owner asks. If something breaks
   there, explain the problem first. Regenerate data only with the generator (seed 250 gives the same 600 cases).
4. Thresholds only in `configs/config.yaml`. Read them with `yaml.safe_load`.
5. Every new function gets a docstring in plain English and at least one test in `tests/`.
6. Reuse, don't rewrite. `fer_fit` and `baseline_label` in `generate_dataset.py` already work
   (baseline: 281/300 = 93.7% on one measurement). Match that score first, then improve on it.
7. Use relative paths from the project root. No absolute paths.
8. Ask before adding any dependency beyond `requirements.txt`.

## How to work (this keeps it fast)
- **Plan first.** Before each batch below, show a short plan (files you will create, tests you will write, what "done" means)
  and wait for the owner to say "go". The owner may use plan mode.
- **Tests are the finish line.** Each step is done only when its test passes. Run the tests yourself and show the result.
- **Batch independent work.** Build agents that do not depend on each other in the same session.
- **One step, one commit.** Commit after every step. Do not commit data you did not change.
- **Explain as you go.** After each batch give a 5-line plain-English summary: what each new file does,
  and where data enters and leaves it.
- **Stay inside the step.** Do not start the next step or change files outside the current one without asking.

## Work plan: 4 sessions

### Session 1: Setup, then Batch A (Steps 0–3)
Step 0. Setup check
```
pip install -r requirements.txt
python -c "import json,glob; print(len(glob.glob('data/synthetic_dataset/cases/practice/*.json')), len(glob.glob('data/synthetic_dataset/cases/exam/*.json')))"
```
Expect `300 300`. Open one case with the `Case` loader and print the shapes of `c.V`, `c.spot`, `c.reference`.
Stop and report before continuing.

Batch A (independent, build all three together, one test file each):
- Step 1. Quality agent (`agents/quality/quality.py`): SNR check, returns pass/fail + SNR.
  Done when: every `noisy_spectrum` practice case has lower SNR than the median `clean_pristine` case, and the test passes.
- Step 2. Spectroscopy agent (`agents/spectroscopy/spectroscopy.py`): peak positions, shift (eV), width ratio. Reuse `fer_fit`.
  Done when: shift on `clean_pristine` practice cases is near 0 (median |shift| < 0.02 eV) and on `clean_doped` is negative.
  First ask the owner which peak the shape test uses (see Open item 4).
- Step 3. Sample agent (`agents/sample/sample.py`): line-background test for the N 1s peak at 398.4 eV.
  Done when: all `clean_doped` cases report nitrogen present and `doped_missing_xps` cases do not.

### Session 2: Batch B (Steps 4–5) and the practice scorer
- Step 4. Measurement agent (`agents/measurement/measurement.py`): spends the budget with `c.remeasure()` and
  `c.line_scan()`. It runs only when the first call is Inconclusive.
- Step 5. Orchestrator (`agents/orchestrator/orchestrator.py`): collects the verdicts, applies the config rules,
  returns the label plus a short list of reasons.
- Write `tests/run_practice.py`: score the 300 practice cases, print accuracy overall and per case type,
  and a confusion table (worst cell: true Consistent but called Distinct).
Done when: practice accuracy on one measurement is at least the baseline's practice accuracy (about 93%), and all tests pass.

### Session 3: Tune, freeze, exam (Steps 6–8)
- Step 6. Tune on practice only. Change values in `config.yaml`, never code. Propose one change at a time and say what it
  should fix before applying it. Stop when accuracy no longer improves. Then freeze the config and commit it
  with the message "Freeze thresholds before exam".
- Step 7. Write `tests/run_exam.py`: runs the frozen agents ONCE on the 300 exam cases and saves `results/exam_predictions.csv`,
  plus accuracy, per-type accuracy and the confusion table. After seeing the exam result, do not change any thresholds.
- Step 8. Done check. The project is finished when: all agents have passing tests, the exam has been run once,
  the results file and confusion table are saved, and exam accuracy is compared with the 93.7% baseline.

-Step 9:
Check the process. Look at which values config.yaml changed in Step 6, whether any new rule was added (and CLAUDE.md updated), and that the freeze commit comes before the exam run.
Look at the misses (9 exam, 11 practice). They're all noisy cases after follow-up. Find out whether a better follow-up could fix them, or whether the answer key is itself uncertain there. That's your honest "limits" slide.
Add a harder test. The strongest option is leave-one-map-out: hold out one whole map as the exam. That removes the neighbouring-row issue. The missing Boundary case type would also stress the agents.
Add an ablation table. Score shift only, shift plus width, then add XPS, then add follow-up. For a project about multi-agent comparison, showing each agent's contribution is more convincing than a single accuracy number.

### Session 4: Demo app (Step 9, optional)
Build a two-screen Streamlit app. **The full UI spec is `docs/UI_SPEC.md`: read it first and follow it exactly.**
Show a plan first (files, what each screen contains) and wait for "go".

Summary (the spec has every dropdown, button, figure, colour, state and the animation timing):
- Before the app, write `tests/precompute_results.py`, which runs the frozen agents on all 600 cases and saves
  `results/all_predictions.csv`. No database: data stays as files in the repo.
- **Screen 1, pick a spot:** title "Multi agent comparison in STM sites"; spot-set toggle (Exam or Practice), case-type dropdown
  (All types plus the 7 types), spot dropdown, "Random spot" button, "Run agents" button, and the spot-versus-reference plot.
  The plot redraws on every change and shows evidence only, with no verdict.
- **Screen 2, agents at work:** progress bar; four agent cards revealed in order (Quality with SNR bar and threshold tick,
  Spectroscopy with mini curves, shift and width ratio, Sample with the XPS curve and 398.4 eV marker, Measurement with a dashed
  "Not needed" state or a used state); a shift ruler with green, amber and blue zones read from `config.yaml`; buttons
  Run agents, Reset and Back to spot; a coloured verdict banner with a reason; "Reveal answer"; and an "Exam scores" expander.
- Read the answer key only after "Reveal answer". Never show made-up numbers: if the exam file is missing, say "Run the exam first."
- Use matplotlib for charts and add only `streamlit` to `requirements.txt`. Ask before adding any other package.
- Optional upgrade, only if asked: replace screen 1's dropdowns with a clickable graphene honeycomb sheet. Regions map to case
  types: middle -> clean_pristine, tip_offset_pristine; patch -> clean_doped, grey_zone_shift; patch edge -> patch_edge_right;
  noisy area -> noisy_spectrum, doped_missing_xps. Caption it: "Illustration: each click draws a real measured spot of that type."

**Done when:** the acceptance checklist at the end of `docs/UI_SPEC.md` is fully ticked, `streamlit run app.py` works locally, and
the label for a spot equals the label `tests/run_exam.py` gives for that spot. Then host on Streamlit Community Cloud (or Hugging
Face Spaces), and keep a local copy and screenshots of both screens as a backup.

## Commit rhythm (keep it simple)
```
git status --short
git add <only the files for this step>
git commit -m "Step N: short plain description"
```

## Open items (do not silently decide these — ask the owner)
1. RESOLVED (Step 9.7): `Boundary` = mixed site at a doped-patch edge (left shift >= 0.06 eV, broader peak with
   width ratio >= 1.0, nitrogen present). The answer is Inconclusive on one measurement and after follow-up. It is generated
   opt-in (`--boundary N`, its own seed stream), so the 600 practice/exam cases stay byte-identical. Frozen v1 gets
   28/60 after follow-up (the Step 6 strong-left-shift rule calls 31 of them Distinct). Without that rule: 59/60, but 8-9 doped spots are lost on
   practice/exam. The owner chose to keep config.yaml frozen and record the trade-off (`results/compare_configs.md`).
2. The v3.1 slide results did not come from this dataset.
3. Needle count is assumed to be 8 (`--n-tips 8`); waiting on a teammate to confirm.
4. The shape check is on the FIRST peak in the deck but the SECOND resonance in the code. Ask before Step 2.
5. `min_snr: 5` is an assumption.
6. "4.6 (100:1)" is read as ln(100); not confirmed.
7. The Measurement agent (v2) is missing from deck slides 14–17 and the speech scripts.

## Known limits
All spots come from 4 maps and 1 XPS curve, with synthetic variations added. Line scans read neighbouring map rows across the
practice/exam split, so exam accuracy may be optimistic. The dataset tests the method on realistic data; it does not prove it
works on a new lab's samples. Say so in any write-up.
