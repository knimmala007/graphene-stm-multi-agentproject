"""Quality agent: is this spectrum clean enough to trust? Measures the signal-to-noise ratio (SNR)."""
import numpy as np
from scipy.ndimage import gaussian_filter1d

from agents.common import is_usable, load_config, noise_sigma_estimate


def decide(snr, min_snr):
    """Return (passed, reason). The spectrum passes when snr is at least min_snr (exactly equal passes)."""
    passed = bool(snr >= min_snr)
    if passed:
        reason = f"SNR {snr:.2f} meets the minimum of {min_snr:g}: clean enough to use."
    else:
        reason = f"SNR {snr:.2f} is below the minimum of {min_snr:g}: too noisy to judge."
    return passed, reason


def measure_snr(spectrum, smoothing_points):
    """Return (snr, noise, height) for one spectrum.

    noise  = how much neighbouring points jump around (reused from the generator)
    height = highest point of the lightly smoothed curve, minus the curve's middle (median) value
    """
    noise = noise_sigma_estimate(spectrum)
    height = float(np.max(gaussian_filter1d(spectrum, smoothing_points)) - np.median(spectrum))
    snr = height / max(noise, 1e-6)          # 1e-6 only stops a divide-by-zero
    return snr, noise, height


def quality_agent(case, config=None, spectrum=None):
    """Check one spectrum's SNR against min_snr from the config.

    spectrum=None means the case's own spot. Step 4 passes averaged re-measures here instead.
    Returns a verdict dict: passed (True/False), the numbers used, and a one-line reason.
    """
    config = config or load_config()
    settings = config["quality"]
    spectrum = case.spot if spectrum is None else spectrum
    verdict = {"agent": "quality", "passed": False, "snr": None, "noise_sigma": None,
               "peak_height": None, "min_snr": float(settings["min_snr"]), "reason": ""}

    if not is_usable(spectrum, len(case.V)):
        verdict["reason"] = "Spectrum is unusable: wrong length, or contains NaN or infinity."
        return verdict

    snr, noise, height = measure_snr(np.asarray(spectrum, dtype=float), settings["smoothing_sigma_points"])
    passed, reason = decide(snr, settings["min_snr"])
    verdict.update(passed=bool(passed), snr=float(snr), noise_sigma=float(noise),
                   peak_height=float(height), reason=reason)
    return verdict
