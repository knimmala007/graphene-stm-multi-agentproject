"""v2 Measurement agent: the v1 agent plus one optional extra (change 2), and a fairer SNR bar setting (change 1).

Everything v1 does is reused from agents.measurement.measurement. Only two things are new:

  change 1  The SNR of the AVERAGED spectrum can use its own smoothing (v2.averaged_snr_smoothing_points).
            Why: averaging 3 curves already cuts the noise, and heavy smoothing flattens the top of the
            narrower doped peak, so the SNR reads low on exactly the spots we want to call Distinct.
  change 2  After a quality failure, if the averaged spectrum STILL fails quality and the line scan is unused,
            spend the line scan and add its middle points (v2.line_scan_middle_half_points each side) to the
            average. Why: the middle line-scan point is the same spot measured again, and its neighbours lie
            within about 0.5 nm, so they are nearly extra re-measures. v1 never used the line scan after a
            quality failure.

With both switched off this agent hands the case straight to the v1 agent, so the result is identical.
"""
import copy

from agents.measurement import measurement as v1
from agents.quality.quality import quality_agent
from agents.spectroscopy.spectroscopy import spectroscopy_agent


def v2_settings(config):
    """The v2 section of the config ({} when it is missing, so a v1 config means 'all v2 changes off')."""
    return config.get("v2") or {}


def averaged_quality_config_v2(config):
    """Config for judging an AVERAGED spectrum: v1's version (min_snr = min_snr_after_remeasure), plus
    change 1: quality.smoothing_sigma_points = v2.averaged_snr_smoothing_points when that is set."""
    new = v1.averaged_quality_config(config)
    smoothing = v2_settings(config).get("averaged_snr_smoothing_points")
    if smoothing is None:
        return new
    new = copy.deepcopy(new)
    new["quality"]["smoothing_sigma_points"] = smoothing
    return new


def middle_points(spectra, half):
    """The middle spectrum of a list plus `half` neighbours on each side (2 * half + 1 spectra in all)."""
    mid = len(spectra) // 2
    return list(spectra[max(mid - half, 0): mid + half + 1])


def check_average(case, spectra, config):
    """Average several spectra of the same spot and judge the average, like v1's remeasure_and_check does.

    Returns Quality (with the v2 averaged-spectrum config) and Spectroscopy on the average, and the shift
    statistics of the single readings (mean, spread, standard error), using v1's helpers.
    """
    single_shifts = [spectroscopy_agent(case, config, spectrum=s)["shift_eV"] for s in spectra]
    mean, spread, error = v1.shift_statistics(single_shifts)
    avg = v1.average_spectra(spectra)
    return {
        "action": "remeasure",
        "quality": quality_agent(case, averaged_quality_config_v2(config), spectrum=avg),
        "spectroscopy": spectroscopy_agent(case, config, spectrum=avg),
        "single_shifts_eV": single_shifts,
        "shift_mean_eV": mean,
        "shift_spread_eV": spread,
        "shift_error_eV": error,
    }


def measurement_agent_v2(case, trigger, config):
    """Gather follow-up evidence for one Inconclusive case (same inputs and output shape as v1's agent).

    Re-measure triggers: average the spot and both re-measures (change 1 sets the SNR smoothing). For a
    quality_fail trigger, change 2 may then add the middle line-scan points. Every other trigger, and any
    run with both changes off, goes to the v1 agent unchanged.
    """
    settings = v2_settings(config)
    use_scan = bool(settings.get("line_scan_after_quality_fail"))
    changed = use_scan or settings.get("averaged_snr_smoothing_points") is not None
    if not changed or v1.ACTIONS.get(trigger) != "remeasure" or case.remeasures_left <= 0:
        return v1.measurement_agent(case, trigger, config)

    spectra = [case.spot]
    while case.remeasures_left > 0:
        spectra.append(case.remeasure())
    n_remeasures = len(spectra) - 1
    out = check_average(case, spectra, config)
    scan_points = 0
    if use_scan and trigger == "quality_fail" and not out["quality"]["passed"] and case.scans_left > 0:
        _, scan = case.line_scan()
        extra = middle_points(scan, int(settings["line_scan_middle_half_points"]))
        scan_points = len(extra)
        out = check_average(case, spectra + extra, config)

    q, s = out["quality"], out["spectroscopy"]
    shift_txt = f"{s['shift_eV']:+.3f} eV" if s["shift_eV"] is not None else "not measurable"
    scan_txt = f" plus the middle {scan_points} line-scan points" if scan_points else ""
    out.update(agent="measurement", remeasures_used=n_remeasures, line_scan_used=int(scan_points > 0),
               scan_points_averaged=scan_points,
               reason=f"Re-measured {n_remeasures}x{scan_txt} and averaged: SNR {q['snr']:.1f}, shift {shift_txt}.")
    return out
