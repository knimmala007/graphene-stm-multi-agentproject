"""Spectroscopy agent: compares the second resonance in the spot with the one in the reference.

It reports where each peak sits, the shift between them (negative = moved left) and how much
narrower or wider the spot's peak is. It does NOT say Consistent or Distinct: the Orchestrator does.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks

from agents.common import fer_fit, is_usable, load_config


def empty_verdict(reason):
    """Return a verdict with fit_ok False, every number None, and the given reason."""
    return {
        "agent": "spectroscopy",
        "fit_ok": False,
        "ref_peak_eV": None,
        "spot_peak_eV": None,
        "shift_eV": None,
        "ref_width_eV": None,
        "spot_width_eV": None,
        "width_ratio": None,
        "extra_peaks": None,
        "odd_shape": None,
        "reason": reason,
    }


def count_extra_peaks(V, spot_smooth, spot_peak_V, half_window, prominence_fraction):
    """Count peaks other than the main one inside the fit window around the spot's peak.

    A second bump there (two peaks merged, e.g. on a boundary) makes the width meaningless.
    A bump counts when it stands out by prominence_fraction x the window's height range.
    """
    inside = np.abs(V - spot_peak_V) <= half_window
    window = spot_smooth[inside]
    height_range = float(np.max(window) - np.min(window))
    if height_range <= 0:
        return 0
    peaks, _ = find_peaks(window, prominence=prominence_fraction * height_range)
    return max(len(peaks) - 1, 0)


def find_reference_peak(V, ref_smooth, window, prominence_fraction):
    """Return the voltage of the lowest-voltage clear peak inside `window`, or None if there is none.

    "Clear" means the peak stands out by at least prominence_fraction x (max - min of the whole
    smoothed reference).
    """
    height_range = float(np.max(ref_smooth) - np.min(ref_smooth))
    if height_range <= 0:
        return None
    inside = (V >= window[0]) & (V <= window[1])
    peaks, _ = find_peaks(ref_smooth[inside], prominence=prominence_fraction * height_range)
    if len(peaks) == 0:
        return None
    # find_peaks lists peaks from left to right, so the first one has the lowest voltage.
    return float(V[inside][peaks[0]])


def find_spot_peak(V, spot_smooth, ref_peak_V, half_range):
    """Return the voltage of the spot's highest point within half_range of the reference peak.

    Returns None if that highest point sits on the edge of the search range (the real peak is
    probably outside it).
    """
    inside = (V >= ref_peak_V - half_range) & (V <= ref_peak_V + half_range)
    values = spot_smooth[inside]
    if len(values) == 0:
        return None
    i = int(np.argmax(values))
    if i == 0 or i == len(values) - 1:
        return None
    return float(V[inside][i])


def spectroscopy_agent(case, config=None, spectrum=None):
    """Measure the shift and width ratio of the second resonance: spot versus reference.

    spectrum=None means the case's own spot. Step 4 passes new spectra here instead.
    Returns a verdict dict with fit_ok (True/False), the numbers used, and a one-line reason.
    """
    if config is None:
        config = load_config()
    settings = config["spectroscopy"]
    if spectrum is None:
        spectrum = case.spot

    V = np.asarray(case.V, dtype=float)
    if not (is_usable(V, len(V)) and is_usable(spectrum, len(V)) and is_usable(case.reference, len(V))):
        return empty_verdict("Inputs are the wrong shape or contain NaN or infinity.")

    sigma = settings["smoothing_sigma_points"]
    ref_smooth = gaussian_filter1d(np.asarray(case.reference, dtype=float), sigma)
    spot_smooth = gaussian_filter1d(np.asarray(spectrum, dtype=float), sigma)

    ref_guess = find_reference_peak(V, ref_smooth, settings["second_peak_window_V"],
                                    settings["peak_min_prominence_fraction"])
    if ref_guess is None:
        return empty_verdict("No clear peak in the reference inside the second-peak window.")

    spot_guess = find_spot_peak(V, spot_smooth, ref_guess, settings["spot_search_half_range_V"])
    if spot_guess is None:
        return empty_verdict("The spot's highest point is at the edge of its search range.")

    half_window = settings["fit_half_window_V"]
    ref_peak, _, ref_width = fer_fit(V, ref_smooth, ref_guess, half_window)
    spot_peak, _, spot_width = fer_fit(V, spot_smooth, spot_guess, half_window)
    if ref_width <= 0 or spot_width <= 0:
        return empty_verdict("A fitted peak width is zero or less.")

    shift = spot_peak - ref_peak
    ratio = spot_width / max(ref_width, 1e-6)          # 1e-6 only stops a divide-by-zero
    extra = count_extra_peaks(V, spot_smooth, spot_guess, half_window,
                              settings["odd_shape_prominence_fraction"])
    shape = f"odd shape ({extra} extra peak{'s' if extra > 1 else ''} next to the main one)" if extra else "normal shape"
    return {
        "agent": "spectroscopy",
        "fit_ok": True,
        "ref_peak_eV": float(ref_peak),
        "spot_peak_eV": float(spot_peak),
        "shift_eV": float(shift),
        "ref_width_eV": float(ref_width),
        "spot_width_eV": float(spot_width),
        "width_ratio": float(ratio),
        "extra_peaks": int(extra),
        "odd_shape": bool(extra > 0),
        "reason": f"Peak shift {shift:+.3f} eV, width ratio {ratio:.2f}, {shape}.",
    }
