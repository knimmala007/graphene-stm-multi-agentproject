"""Shared helpers for the agents: borrow code from the generator and load the config."""
import sys
from pathlib import Path

import numpy as np
import yaml

# The project root is one folder above agents/. Working it out here avoids typed-in absolute paths.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "dataset"))

from generate_dataset import Case, fer_fit, noise_sigma_estimate  # noqa: E402,F401


def load_config():
    """Read configs/config.yaml and return it as a dictionary."""
    with open(ROOT / "configs" / "config.yaml") as f:
        return yaml.safe_load(f)


def is_usable(values, length):
    """True when `values` is a flat list of exactly `length` ordinary numbers (no NaN or infinity)."""
    values = np.asarray(values, dtype=float)
    return values.shape == (length,) and bool(np.isfinite(values).all())
