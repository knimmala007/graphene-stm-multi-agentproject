"""Guards the thresholds frozen before the exam (Step 6). If this test fails, a frozen value was changed.

CLAUDE.md: after the exam has been run, no threshold may change. These are the values the exam was run with.
"""
from agents.common import load_config

FROZEN = {
    ("quality", "min_snr"): 5.0,
    ("quality", "smoothing_sigma_points"): 2,
    ("quality", "max_flat_run_points"): 10,
    ("spectroscopy", "consistent_if_shift_below_eV"): 0.04,
    ("spectroscopy", "distinct_if_left_shift_at_least_eV"): 0.06,
    ("spectroscopy", "narrow_peak_width_ratio_below"): 0.95,
    ("spectroscopy", "strong_left_shift_eV"): 0.08,
    ("spectroscopy", "uncertainty_eV"): 0.02,
    ("spectroscopy", "smoothing_sigma_points"): 2,
    ("spectroscopy", "second_peak_window_V"): [4.6, 6.3],
    ("spectroscopy", "peak_min_prominence_fraction"): 0.15,
    ("spectroscopy", "spot_search_half_range_V"): 0.30,
    ("spectroscopy", "fit_half_window_V"): 0.35,
    ("spectroscopy", "odd_shape_prominence_fraction"): 0.2,
    ("sample", "xps_n1s_eV"): 398.4,
    ("sample", "peak_over_noise_sigma"): 3,
    ("sample", "signal_half_width_eV"): 1.5,
    ("sample", "background_inner_offset_eV"): 4.0,
    ("sample", "background_outer_offset_eV"): 7.5,
    ("measurement", "remeasure_budget"): 2,
    ("measurement", "line_scan_points"): 13,
    ("measurement", "line_scan_step_nm"): 0.25,
    ("measurement", "min_snr_after_remeasure"): 4.7,
    ("measurement", "min_shift_error_eV"): 0.005,
    ("measurement", "error_bar_z"): 1.0,
    ("orchestrator", "confidence_weights"): {"quality": 0.25, "spectroscopy": 0.5, "sample": 0.25},
    ("orchestrator", "width_ratio_uncertainty"): 0.03,
}


def test_every_frozen_value_is_unchanged():
    config = load_config()
    for (section, name), value in FROZEN.items():
        assert config[section][name] == value, f"{section}.{name} changed after the freeze"


def test_no_threshold_was_added_or_removed():
    config = load_config()
    present = {(s, n) for s, values in config.items() for n in values}
    assert present == set(FROZEN)
