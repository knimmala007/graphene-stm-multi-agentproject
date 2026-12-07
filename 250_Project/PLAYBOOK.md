# Build playbook (graphene STM agents)

A short version of the "Orchestrator Playbook", cut down for a small course project.
`CLAUDE.md` is the source of truth. If the two disagree, `CLAUDE.md` wins.

## Words
- **Project agents**: the Python functions we are building (Quality, Spectroscopy, ...). No LLM inside.
- **Helpers**: Claude sessions that help write or review code. They are not part of the project.

## Working rules
1. **Plan, then "go".** Each batch starts with the files, tests and "done" targets.
2. **Done means evidence.** Show the test output (and the commit id once committed).
3. **Time box.** If one problem takes more than 20 minutes, stop and report what was tried.
4. **One question at a time**, with a recommendation.
5. **Reuse first**: `Case`, `fer_fit`, `noise_sigma_estimate`, `baseline_label`.
6. **Nothing leaves this computer without a yes**: no push, post or upload.
7. **Thresholds and tuning numbers** go in `configs/config.yaml`.
8. **Practice only** until the owner asks for the exam. Agents never read `c.key`.

## Speeding up
- Build Steps 1-3 together: they do not use each other's output.
- Each agent owns its own folder and test file.
- `configs/config.yaml` is shared, so only one session edits it.
- One fresh-eyes review per batch (see below). Helpers do not commit.

## Brief for a helper
    Goal:        <one step from CLAUDE.md, with its "done when" line>
    Read first:  CLAUDE.md, configs/config.yaml, src/dataset/generate_dataset.py
    May edit:    agents/<name>/ and tests/test_<name>.py only
    Must not:    read c.key inside an agent, open exam cases, edit data/ or the generator,
                 change config.yaml (report the keys you need), commit or push
    Time box:    20 minutes
    Return:      files changed, test command, its output, open questions

## Review checklist (after each batch)
- Does any file in `agents/` mention `key`, `expected_label`, `manifest` or `exam`?
- Is any threshold written in code instead of `config.yaml`?
- Does every new function have a plain-English docstring and a test?
- Do the tests pass when run again from the project root?
- Can the owner explain each file: what goes in and what comes out?

## Left out on purpose
Message bus script, 15-minute scheduled check, background monitors, model roles and a
separate deliverables folder. They suit long runs with many helpers, not this project.

## Session start and end
- Start: read `CLAUDE.md`, this file and "Where we are".
- End: update "Where we are" and give the "what we built and how data flows" summary.

## Where we are (7 December 2026)
- Step 0 passes inside `.venv` (`source .venv/bin/activate`).
- Batch A (Steps 1-3, 3b) and Batch B (Steps 4-5) done; 78 tests pass.
- Practice: 292/300 one measurement, 281/300 after follow-up (`python tests/run_practice.py [--followups]`).
- Step 6 done (stratified 5-fold check, `python tests/tune_practice.py`). Kept 2 changes:
  strong_left_shift_eV 0.08 (292->300 single, 281->286 follow-up) and min_snr_after_remeasure 4.7 (286->289).
  Rejected: moving 0.04 / 0.06 / min_snr / width bar (no gain or adds wrong Consistent).
- FROZEN practice: 300/300 one measurement, 289/300 (96.3%, 95% range 94.0-98.3%) after follow-up, worst cell 0.
- Success rule written BEFORE the exam:
  - one measurement >= 93.7% (baseline) = beats baseline. 0/300 practice errors -> if nothing is overfit,
    the true error rate is below ~1% (rule of three), so exam >= 97% = as expected; 93.7-97% = some overfit;
    below 93.7% = clear overfit, say so in the write-up.
  - follow-up inside 94.0-98.3% = as expected; below = overfit.
- Step 7 EXAM, run once (commit 57716f2, frozen config e6bf137). Guard now refuses a rerun.
  - One measurement: 300/300 = 100% (baseline 93.7%). Worst cell 0. Verdict: as expected (>= 97%).
  - After follow-up: 291/300 = 97.0% (baseline 89.3%), inside the 94.0-98.3% range. Worst cell 0.
  - All 9 misses are noisy_spectrum: 8 stay Inconclusive (median confidence 0.02), 1 called Consistent
    (E0066: truly pristine, key says Inconclusive because the generator's averaged SNR is 4.86 < 5).
- Step 8 done. No thresholds changed after the exam. Optional next: Session 4 demo (Step 9).
- Write-up limits: synthetic data from 4 maps + 1 XPS curve; line scans share map rows across the split
  (exam may be optimistic); XPS sees pyridinic N, the shift comes from graphitic N; noisy-case answers use the
  generator's true SNR, which the agents cannot see.
- Open: keep `min_snr: 5`? (item 5).
- Open: the public GitHub repo contains the paper PDF and figures from it.
- Owner's instruction: stop at Step 6 and wait for new instructions.
