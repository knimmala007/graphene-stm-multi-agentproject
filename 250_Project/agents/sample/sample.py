"""Sample agent: does the SAMPLE contain nitrogen? Looks for the XPS N 1s peak above a straight-line background.

It says nothing about the measured spot or about which kind of nitrogen is present.
"""
import numpy as np

from agents.common import load_config

SLACK = 1e-6   # rounding slack so window edges like 390.9 are included


def make_windows(settings):
    """Return the signal window and the two background windows as (low, high) pairs in eV."""
    center = settings["xps_n1s_eV"]
    half = settings["signal_half_width_eV"]
    inner = settings["background_inner_offset_eV"]
    outer = settings["background_outer_offset_eV"]
    signal = (center - half, center + half)
    left = (center - outer, center - inner)
    right = (center + inner, center + outer)
    return signal, left, right


def in_window(energies, window):
    """True for each energy inside the window, edges included."""
    low, high = window
    return (energies >= low - SLACK) & (energies <= high + SLACK)


def check_data(energies, intensities, windows):
    """Return None if the XPS data can be used, otherwise a sentence saying why not."""
    if energies.ndim != 1 or energies.shape != intensities.shape:
        return "Cannot tell if the sample contains nitrogen: XPS energies and intensities have different lengths."
    if not (np.isfinite(energies).all() and np.isfinite(intensities).all()):
        return "Cannot tell if the sample contains nitrogen: XPS data contain NaN or infinity."
    lowest = min(w[0] for w in windows)
    highest = max(w[1] for w in windows)
    if energies.size == 0 or energies.min() > lowest + SLACK or energies.max() < highest - SLACK:
        return (f"Cannot tell if the sample contains nitrogen: XPS data do not cover "
                f"{lowest:.1f} to {highest:.1f} eV.")
    if any(not in_window(energies, w).any() for w in windows):
        return "Cannot tell if the sample contains nitrogen: a window has no XPS points in it."
    return None


def measure_peak(energies, intensities, windows):
    """Return (height, noise) of the N 1s peak above a straight-line background.

    The line is fitted only through the two background windows, then subtracted everywhere.
    noise  = spread (standard deviation) of what is left in the background windows
    height = average of what is left in the signal window
    """
    signal, left, right = windows
    background = in_window(energies, left) | in_window(energies, right)
    slope, intercept = np.polyfit(energies[background], intensities[background], 1)
    residual = intensities - (slope * energies + intercept)
    noise = float(np.std(residual[background]))
    height = float(np.mean(residual[in_window(energies, signal)]))
    return height, noise


def sample_agent(case, config=None):
    """Say whether the sample contains nitrogen, using only case.xps_E and case.xps_I.

    score = (AVERAGE of the background-subtracted signal window) / (noise of ONE point).
    Because a window average is much less noisy than one point, "score > 3" is an easier bar
    than a true 3-sigma test on the average. nitrogen_present is True when score beats
    peak_over_noise_sigma, False when it does not, and None when the data cannot be used.
    """
    config = config or load_config()
    settings = config["sample"]
    threshold = float(settings["peak_over_noise_sigma"])
    verdict = {"agent": "sample", "nitrogen_present": None, "peak_height": None,
               "noise_sigma": None, "score": None, "threshold_sigma": threshold, "reason": ""}

    energies = np.asarray(case.xps_E, dtype=float)
    intensities = np.asarray(case.xps_I, dtype=float)
    windows = make_windows(settings)
    problem = check_data(energies, intensities, windows)
    if problem:
        verdict["reason"] = problem
        return verdict

    height, noise = measure_peak(energies, intensities, windows)
    score = height / max(noise, 1e-6)          # 1e-6 only stops a divide-by-zero
    present = bool(score > threshold)
    peak_eV = settings["xps_n1s_eV"]
    if present:
        reason = f"Sample contains nitrogen: N 1s peak at {peak_eV} eV is {score:.1f}x the background noise"
    else:
        reason = (f"No nitrogen found in the sample: N 1s signal at {peak_eV} eV is only {score:.1f}x "
                  f"the background noise (needs more than {threshold:g}x)")
    verdict.update(nitrogen_present=present, peak_height=height, noise_sigma=noise,
                   score=float(score), reason=reason)
    return verdict
