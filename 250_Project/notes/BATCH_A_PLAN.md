# Batch A plan: Quality, Spectroscopy and Sample agents

Planning only. No project code has been written and nothing in the project was changed.
All numbers below come from the 300 PRACTICE cases. Nothing is built until you say "go".

**Two assumptions you can still change**
- The shape test uses the SECOND resonance (open item 4).
- `min_snr` stays 5 (open item 5).

**Words used**
- *Resonance*: a peak in the measured curve.
- *SNR*: peak height divided by noise size.
- *Smoothing*: averaging neighbouring points to calm the noise.
- *XPS*: a second instrument that checks the whole sample for nitrogen.
- *Verdict dict*: the small table of results an agent returns.

---

## a. Data flow

```
case file (P0001.json)
        |
        v
      Case   gives: V, spot, reference, xps_E, xps_I
        |    (also holds `key`, the answers: agents never read it)
        |
        +--> Quality agent        V, spot             --> passed?           + snr
        +--> Spectroscopy agent   V, spot, reference  --> fit_ok?           + shift, width ratio
        +--> Sample agent         xps_E, xps_I        --> nitrogen_present? + score
                                                           |
                                                           v
                              (later) Orchestrator: applies the config rules, gives the label
                                      if Inconclusive --> (later) Measurement agent gets new
                                      spectra and runs Quality + Spectroscopy on them again
```

One line to remember: **three agents measure, none of them calls another, and only the Orchestrator decides the label.**

---

## b. The agents

Same shape for all three:
- They take `(case, config=None)`. `config` is the whole `config.yaml`; `None` means "load it".
- Quality and Spectroscopy also take `spectrum=None`. `None` means `case.spot`. Step 4 uses this for new spectra.
- They return `agent` (name), one yes/no flag, the numbers used, and a one-line `reason`.
- Values are plain Python `bool`, `float`, `str` or `None`, not numpy types.
- If a number cannot be computed it is `None`.

### Step 1: `quality_agent(case, config=None, spectrum=None)`

**Uses:** the spectrum, and `case.V` only to check the length.

**Steps**
1. If the spectrum is not the same shape as `case.V`, or has NaN/infinity: `passed = False` with the reason.
2. noise = `noise_sigma_estimate(spectrum)` (reused from the generator).
3. height = highest point of the smoothed spectrum minus the median of the unsmoothed spectrum.
4. snr = height / max(noise, 1e-6). The 1e-6 only prevents dividing by zero.
5. `decide(snr, min_snr)` gives pass/fail and the reason. **You write this (section e).**

**Verdict keys:** `agent`, `passed`, `snr`, `noise_sigma`, `peak_height`, `min_snr`, `reason`

**Config**
```yaml
quality:
  min_snr: 5.0                 # (already there) ASSUMED - confirm with your slides
  smoothing_sigma_points: 2    # NEW. smoothing before taking the height; 1 point = 0.01 V; same as baseline_label
```

**Tests** (`tests/test_quality.py`)
- Done-when (below). Also: all noisy cases fail and all clean_pristine pass, using a test config with `min_snr: 5.0` so later tuning does not break it.
- A made-up clean peak passes; pure noise (fixed random seed) fails.
- Flat, NaN, infinity, empty, 2-point and 2-D inputs all fail without crashing.
- `spectrum=` is really used; `min_snr` comes from the config; no re-measure or scan budget is spent.
- Verdict keys and types.
- `decide`: above, below and exactly at the threshold.

**Done when:** every `noisy_spectrum` case has lower SNR than the median `clean_pristine` case.

**Evidence:** noisy SNR lowest / middle / highest = 2.07 / 2.92 / 4.24. Median clean_pristine = 32.0. Target holds with a wide margin.
At 5: 30 of 30 noisy fail, 0 of the other 270 fail.

**Weak spots**
- Averaging the spot with its re-measures helps less than you might hope. Noisy cases reaching 5: with one re-measure 4/30, with two 14/30. With two re-measures and smoothing 1 it is 23/30; with no smoothing 29/30. So the smoothing width affects what Step 4 can rescue.
- This SNR is estimated from noisy data, so "5" is not exactly the generator's idea of SNR.
- SNR does not prove there is a peak: a noiseless straight ramp passes.

### Step 2: `spectroscopy_agent(case, config=None, spectrum=None)`

**Uses:** `case.V`, `case.reference`, and the spot (or `spectrum`).

**Steps**
1. If any input is the wrong shape or has NaN/infinity: `fit_ok = False`.
2. Smooth the spot and the reference (`gaussian_filter1d`).
3. Cut the smoothed reference to 4.6-6.3 V. Find the "clear" peaks there with scipy `find_peaks`. Clear means it stands out by at least 0.15 x (max minus min of the whole smoothed reference). Take the **lowest-voltage** one: that is the second resonance.
4. In the smoothed spot, take the highest point within 0.30 V of that peak.
5. Run `fer_fit` (reused) on each curve, centred on its own peak. It returns position, height and width.
6. shift = spot position minus reference position (negative = moved left). width_ratio = spot width / reference width.

`fit_ok = False` also if: no clear reference peak, the spot's highest point is at the very edge of its search range, or a width is 0 or less.

**Verdict keys:** `agent`, `fit_ok`, `ref_peak_eV`, `spot_peak_eV`, `shift_eV`, `ref_width_eV`, `spot_width_eV`, `width_ratio`, `reason`
(1 V on the voltage axis is read as 1 eV.) No Consistent/Distinct here: the Orchestrator owns those rules.

**Config** (new keys under the existing `spectroscopy:`)
```yaml
  smoothing_sigma_points: 2             # smoothing before finding and fitting peaks; 1 point = 0.01 V
  second_peak_window_V: [4.6, 6.3]      # where to look for the second resonance in the reference
  peak_min_prominence_fraction: 0.15    # how much a peak must stand out, as a fraction of the reference's height range
  spot_search_half_range_V: 0.30        # how far from the reference peak to look in the spot
  fit_half_window_V: 0.35               # passed to fer_fit (its default)
```

**Why these values** (chosen for stability, not for score)
- Smoothing 0 to 3: clean_pristine median shift size stays 0.0049-0.0053.
- Prominence 0.05 to 0.35 and three different peak windows: the chosen reference peak did not change.
- Search range 0.20 to 0.40: same results. Neighbouring peaks are about 0.75 V away.
- Fit half-window 0.25 to 0.50: clean and doped medians barely move.

**Why not copy the baseline's peak picking**
The baseline takes the tallest point between 4.6 and 6.3 V. In map "7c" the second peak is at 5.11 V and the third at 5.88 V (from the digitised tracks file). The baseline never lands near 5.1 V in any practice case; the new rule does in 67 cases. So on those the baseline measures the third peak.

**Tests** (`tests/test_spectroscopy.py`)
- Made-up curves with a known shift: recovered within 0.005.
- Identical curves: shift 0, ratio 1. A narrower made-up peak: ratio below 0.95.
- Three peaks with the third tallest: the second is still chosen.
- Flat reference, NaN, wrong shape, peak at the search edge: `fit_ok = False`.
- `spectrum=` is used; works on a case object that has no `key`; verdict keys and types.
- Done-when: first assert **every** case in both groups has `fit_ok`, then the two targets.

**Done when:** median |shift| on `clean_pristine` < 0.02 eV, and shift on `clean_doped` is negative.

**Evidence:** clean_pristine median |shift| 0.0050 (largest 0.014). clean_doped negative in 80 of 80 (median -0.135, range -0.235 to -0.083). The baseline-style method also meets both targets.
`fer_fit` was checked on 300 single, 300 averaged and 3900 line-scan spectra: 0 fit failures, 0 peak jumps, 0 cut-off widths.

**Weak spots**
- Width is much more sensitive to noise than position.
- Smoothing pulls the width ratio toward 1 (a made-up true 0.70 reads 0.73).
- 8 of 80 clean_doped have width ratio 0.95 or more, so they cannot meet the Distinct rule.
- The generator also uses `fer_fit`, so good agreement is partly built in.

### Step 3: `sample_agent(case, config=None)`

**Uses:** `case.xps_E`, `case.xps_I` only.

**Steps**
1. Signal window = 398.4 +/- 1.5 eV. Two background windows = 4.0 to 7.5 eV away on each side (390.9-394.4 and 402.4-405.9).
2. If the data do not reach from 390.9 to 405.9, or have NaN/infinity or mismatched lengths: `nitrogen_present = None`.
3. Fit a straight line to the background windows and subtract it.
4. noise = standard deviation of what is left in the background windows.
5. height = average of what is left in the signal window. score = height / max(noise, 1e-6).
6. `nitrogen_present` = score > 3.

Window edges are included (allow a 0.000001 rounding slack).
`None` means "could not look". `False` means "looked and found nothing".

**Verdict keys:** `agent`, `nitrogen_present`, `peak_height`, `noise_sigma`, `score`, `threshold_sigma`, `reason`

**Config**
```yaml
sample:
  xps_n1s_eV: 398.4                  # (already there)
  peak_over_noise_sigma: 3           # (already there)
  signal_half_width_eV: 1.5          # NEW. signal = peak +/- this (about the peak's half-height span)
  background_inner_offset_eV: 4.0    # NEW. background starts this far from the peak (tails are small there)
  background_outer_offset_eV: 7.5    # NEW. and ends this far
```
(The baseline types its windows straight into code and never uses `xps_n1s_eV`.)

**Tests** (`tests/test_sample.py`)
- Made-up straight background + bump + noise: True. No bump: False. Bump far away: False.
- NaN or data not covering the windows: None. Verdict keys and types.
- Changing the multiplier in the config changes the answer.
- Done-when: every clean_doped `is True` and every doped_missing_xps `is False`. (Use `is`, otherwise an agent that always returns None would pass the second half.)

**Done when:** all `clean_doped` report nitrogen present; `doped_missing_xps` do not.

**Evidence:** clean_doped 80 of 80 present (score 5.48 to 13.84). doped_missing_xps 0 of 30 (score -0.02 to 0.67). 27 variations of the window sizes (each +/-0.5 eV): no errors; lowest doped 4.54, highest missing 0.80.

**Weak spots**
- "3 sigma" here means the window **average** must beat 3 x the noise of **one point**. Say so in the docstring.
- One large spike can read as "present"; a bump at 397 or 400 eV also passes.
- The real background is S-shaped, not straight.
- All cases come from one XPS curve, so a perfect score says little about new samples.
- **Science limit (checked in the paper):** the 398.4 eV peak is *pyridinic* N (p. 8805). The left shift is caused by *graphitic* N (p. 8803), and the paper says graphitic N is too scarce for XPS to detect (p. 8805). The paper also says pyridinic N moves the work function the opposite way. So this test shows "the sample contains nitrogen", not "this spot has the nitrogen that causes the shift".

---

## c. Shared pieces (kept tiny)

`agents/common.py`
- Finds the project root from its own location (`Path(__file__).resolve().parents[1]`), so no typed-in absolute paths.
- Adds `src/dataset` to Python's search path and re-exports `Case`, `fer_fit`, `noise_sigma_estimate`.
- `load_config()` reads `configs/config.yaml` with `yaml.safe_load`.

`conftest.py` at the project root (one comment line): lets pytest import `agents...`.
`tests/test_common.py`: one small test that the config loads (every new function needs a test).
No base class, no verdict class, no `__init__.py` files.

**How to run, from the project root**
- Tests: `.venv/bin/python -m pytest tests`
- Later scripts: `.venv/bin/python -m tests.run_practice` (plain `python tests/run_practice.py` fails to import `agents`).

**Test safety rule:** tests open `cases/practice/*.json` only, read only `c.key["case_type"]`, and never read the manifest. Agents never read `key` or `case_id`.

---

## d. Build order

| Order | Who | Owns these files | Commit |
|---|---|---|---|
| 0 | one builder, alone | `agents/common.py`, `conftest.py`, `tests/test_common.py`, `configs/config.yaml` (all new keys) | "Batch A setup: shared loader and config keys" |
| 1 (parallel) | Quality builder | `agents/quality/quality.py`, `tests/test_quality.py` | "Step 1: quality agent" |
| 1 (parallel) | Spectroscopy builder | `agents/spectroscopy/spectroscopy.py`, `tests/test_spectroscopy.py` | "Step 2: spectroscopy agent" |
| 1 (parallel) | Sample builder | `agents/sample/sample.py`, `tests/test_sample.py` | "Step 3: sample agent" |

Then:
1. One fresh-eyes review (PLAYBOOK checklist).
2. Quality tests will fail until your piece is written. So either write it first, or commit Steps 2 and 3 first and Step 1 after it.
3. Run the whole test suite, update "Where we are" in PLAYBOOK.md.

Builders do not edit `config.yaml` or `common.py`, and do not commit.
**Git warning:** the repository starts one folder up (`Codes1/`) and holds your other projects. Add files by name; never `git add .` or `git add -A` from there.

---

## e. Your piece (in `quality.py`)

```python
def decide(snr, min_snr):
    """Return (passed, reason). The spectrum passes when snr is at least min_snr."""
    # TODO (you): 2-6 lines
```
- `passed` is `True` or `False`.
- `reason` is one sentence containing both numbers.
- `snr` is always a real number here; bad inputs are handled before this is called.
- Think about: should exactly 5.0 pass? (The baseline says yes.)

---

## What Steps 4-5 will need

- Measurement agent: averages the new spectra itself and passes them as `spectrum=`. For a line scan it calls the agent once per spectrum, 13 times.
- `Case` remembers its spent budget. Check `remeasures_left`; load a fresh `Case` for a fresh run.
- Orchestrator: check `fit_ok` before using `shift_eV`. Missing nitrogen (`False` or `None`) blocks Distinct only; it must not block Consistent.

**Can Step 5 reach its target?** A one-off rehearsal (throwaway code, practice only, config thresholds unchanged, and assuming "quality fail or fit failure means Inconclusive"):

| case type | expected | this plan C / D / I | baseline C / D / I |
|---|---|---|---|
| clean_pristine (55) | C | 55/0/0 | 55/0/0 |
| tip_offset_pristine (40) | C | 40/0/0 | 40/0/0 |
| clean_doped (80) | D | 0/72/8 | 0/68/12 |
| grey_zone_shift (35) | I | 0/0/35 | 7/0/28 |
| noisy_spectrum (30) | I | 0/0/30 | 0/0/30 |
| patch_edge_right (30) | I | 0/0/30 | 0/0/30 |
| doped_missing_xps (30) | I | 0/0/30 | 0/0/30 |
| **correct** | | **292/300** | **281/300** |

C = Consistent, D = Distinct, I = Inconclusive. This is a sign the target is reachable, not a result to quote. No setting was changed after seeing it.

---

## f. Questions for you (most important first)

1. **Second resonance, picked the new way?** On map 7c this means about 5.1 V, not what the baseline picks.
   CLAUDE.md says "match the baseline first, then improve"; this plan goes straight to the improvement.
   *Recommend: yes.* If you want to match first, use the baseline's picking with no re-centring (rehearsal gave exactly 281), commit, then change it.
2. **What does the XPS test mean in your story?** See the science limit under Step 3.
   *Recommend:* keep the rule as CLAUDE.md states it, word it as "the sample contains nitrogen", list the limit in the write-up, and raise it with your team or instructor.
3. **Keep `min_snr` 5 and smoothing 2?** Only 14 of 30 noisy cases pass even after two re-measures.
   *Recommend: yes for Batch A;* revisit at Step 6.
4. **If quality fails or the peak fit fails, is the label Inconclusive?** CLAUDE.md's rules do not say. Needed at Step 5, not now.
   *Recommend: yes.*
5. **What is `uncertainty_eV: 0.02` for?** No agent here uses it.
   *Recommend:* leave it unused until you decide.
6. **Unusable XPS returns `None` rather than stopping with an error?** *Recommend: `None`.*
7. **`agents/README.md` is missing** although CLAUDE.md points to it; `tests/README copy.md` is only a copy of the main README.
   *Recommend:* leave both for now; tidy separately if you like.

Open items 1, 2, 3, 6 and 7 in CLAUDE.md are not decided by this plan.

## Limits to repeat in any write-up
All spots come from 4 maps and 1 XPS curve with synthetic changes. This tests the method; it does not prove it works on a new lab's samples.
