"""Measurement agent: spends the follow-up budget when the first call is Inconclusive, and returns new evidence.

It does NOT decide the label (the Orchestrator does). What it does depends on WHY the first call was Inconclusive:

  quality_fail  Noisy spectra may hide the peak position. Re-measure twice and average the three curves:
                the noise shrinks by about sqrt(3), so the peak can come out of the noise.
  grey_zone     A 0.04-0.06 eV shift is too big to ignore and too small to trust. Re-measure twice: three
                shift readings give a mean and a standard error, so the estimate is tighter.
  not_narrow    Moved left with nitrogen present, but the width looked normal. Re-measure to check the width.
  right_shift   Near an island (patch) edge the answer depends on exactly where you measured. A line scan
                (13 points, 0.25 nm apart) shows how the shift changes with position.
  anything else Nothing to gain from more data (such as no nitrogen in the sample): spend nothing.
"""
import copy

import numpy as np

from agents.common import load_config
from agents.quality.quality import quality_agent
from agents.spectroscopy.spectroscopy import spectroscopy_agent

# Which follow-up each Inconclusive reason gets. This is a design choice, not a tuning number.
ACTIONS = {
    "quality_fail": "remeasure",
    "grey_zone": "remeasure",
    "not_narrow": "remeasure",
    "right_shift": "line_scan",
}


def average_spectra(spectra):
    """Average several spectra point by point. Equal noise in n curves shrinks by about sqrt(n)."""
    return np.mean(np.asarray(spectra, dtype=float), axis=0)


def shift_statistics(shifts):
    """Mean, spread (standard deviation) and standard error of a list of shifts, ignoring None.

    The standard error (spread / sqrt(n)) says how far the MEAN might be from the true shift.
    With fewer than 2 usable readings the spread and error are None.
    """
    good = [float(x) for x in shifts if x is not None]
    if not good:
        return None, None, None
    mean = float(np.mean(good))
    if len(good) < 2:
        return mean, None, None
    spread = float(np.std(good, ddof=1))
    return mean, spread, spread / np.sqrt(len(good))


def averaged_quality_config(config):
    """Config for judging the AVERAGED spectrum: same as config, but min_snr = measurement.min_snr_after_remeasure.

    Why a separate bar: averaging three curves raises the true SNR by about sqrt(3), but our SNR estimate reads
    low on averaged doped peaks. If that setting is missing, the normal quality.min_snr is used.
    """
    bar = config.get("measurement", {}).get("min_snr_after_remeasure")
    if bar is None:
        return config
    new = copy.deepcopy(config)
    new["quality"]["min_snr"] = bar
    return new


def remeasure_and_check(case, config):
    """Spend both re-measures. Return Quality and Spectroscopy on the average, plus the shift of each reading."""
    spectra = [np.asarray(case.spot, dtype=float)]
    while case.remeasures_left > 0:
        spectra.append(case.remeasure())
    single_shifts = [spectroscopy_agent(case, config, spectrum=s)["shift_eV"] for s in spectra]
    mean, spread, error = shift_statistics(single_shifts)
    avg = average_spectra(spectra)
    quality = quality_agent(case, averaged_quality_config(config), spectrum=avg)
    spectro = spectroscopy_agent(case, config, spectrum=avg)
    return {
        "action": "remeasure",
        "remeasures_used": len(spectra) - 1,
        "line_scan_used": 0,
        "quality": quality,
        "spectroscopy": spectro,
        "single_shifts_eV": single_shifts,
        "shift_mean_eV": mean,
        "shift_spread_eV": spread,
        "shift_error_eV": error,
    }


def line_scan_shifts(case, config):
    """Spend the line scan. Return the scan positions (nm) and the shift measured at each of the 13 points."""
    positions, spectra = case.line_scan()
    shifts = [spectroscopy_agent(case, config, spectrum=s)["shift_eV"] for s in spectra]
    return [float(p) for p in positions], shifts


def measurement_agent(case, trigger, config=None):
    """Gather follow-up evidence for one case whose first call was Inconclusive because of `trigger`.

    trigger is the Orchestrator's rule name. Returns a dict with 'action' ('remeasure', 'line_scan' or 'none'),
    the evidence for that action, how much budget was used, and a one-line reason. It never decides the label.
    """
    config = config or load_config()
    action = ACTIONS.get(trigger, "none")

    if action == "remeasure" and case.remeasures_left > 0:
        out = remeasure_and_check(case, config)
        q, s = out["quality"], out["spectroscopy"]
        shift_txt = f"{s['shift_eV']:+.3f} eV" if s["shift_eV"] is not None else "not measurable"
        error_txt = f" (readings agree to +/-{out['shift_error_eV']:.3f} eV)" if out["shift_error_eV"] else ""
        out["agent"] = "measurement"
        out["reason"] = (f"Re-measured {out['remeasures_used']}x and averaged: SNR {q['snr']:.1f}, "
                         f"shift {shift_txt}{error_txt}.")
        return out

    if action == "line_scan" and case.scans_left > 0:
        positions, shifts = line_scan_shifts(case, config)
        usable = [x for x in shifts if x is not None]
        lo, hi = (min(usable), max(usable)) if usable else (None, None)
        reason = (f"Line scan over {positions[-1] - positions[0]:.1f} nm: shift goes from {shifts[0]:+.3f} to "
                  f"{shifts[-1]:+.3f} eV, so the answer depends on where you measure."
                  if shifts[0] is not None and shifts[-1] is not None else "Line scan: an end could not be measured.")
        return {
            "agent": "measurement", "action": "line_scan", "remeasures_used": 0, "line_scan_used": 1,
            "scan_positions_nm": positions, "scan_shifts": shifts,
            "shift_range_eV": None if lo is None else float(hi - lo), "reason": reason,
        }

    return {"agent": "measurement", "action": "none", "remeasures_used": 0, "line_scan_used": 0,
            "reason": f"No follow-up helps for '{trigger}' (or the budget is used up)."}
