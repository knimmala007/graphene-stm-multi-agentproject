#!/usr/bin/env python3
"""
Synthetic test set for the ENGR 250 project
"Multi-Agent Comparison of Candidate Sites with Pristine Graphene in STM Data".

What it makes
-------------
600 "cases" (300 practice + 300 exam by default). One case = one measured STM spot (dZ/dV spectrum), a
pristine-graphene reference spectrum measured with the same needle (tip), and the evidence the agents may ask
for. The answer is Consistent / Distinct / Inconclusive.

Where the physics comes from
----------------------------
Spectra are NOT drawn from a made-up formula. They are rows of the real dZ/dV maps digitised from the Nielsen
paper (J. Phys. Chem. C 2019, 123, 8802): Fig 4b, 5b, 5c (a line crossing graphitic-N dopants) and Fig 7c (a line
from an island edge to its interior). The N 1s X-ray photoelectron spectrum (XPS) comes from Fig 3.
Random changes are added on top (needle offset, gain, blur, baseline, noise) so that no two cases are identical.

The seven case types (the answer key says which one each case is)
-----------------------------------------------------------------
 1 clean_pristine      spot = pristine graphene                         -> Consistent
 2 tip_offset_pristine pristine, with a large needle offset (both spot  -> Consistent
                       and reference see the same offset)
 3 clean_doped         real N-doped rows: peaks 0.08 eV or more to the   -> Distinct
                       left, narrower, XPS shows N
 4 grey_zone_shift     pristine rows warped left by 0.04-0.06 eV         -> Inconclusive
 5 noisy_spectrum      pristine or doped, but too noisy for ONE          -> Inconclusive; after 2 re-measures
                       measurement (budget: 2 re-measures)                  it becomes the true label if the
                                                                           averaged SNR is high enough
 6 patch_edge_right    near an island edge: peaks moved RIGHT of the     -> Inconclusive; a line scan walks
                       reference                                           back to the reference (Consistent)
 7 doped_missing_xps   spectrum looks doped but XPS shows no N peak      -> Inconclusive (no follow-up helps)
 8 boundary (opt-in)   mixed site at a doped-patch edge: left shift      -> Inconclusive (no follow-up helps)
                       >= 0.06 eV but a BROADER peak, XPS shows N.
                       Only made with --boundary N, into cases/boundary/ (ids B0001...) with its own seeds;
                       uses every row of the maps (no practice/exam blocks), so practice and exam stay unchanged.

Each case stores two answers: `expected_label` (what ONE measurement supports) and
`expected_label_after_followup` (what the Measurement agent should reach after using its budget).

Practice vs exam
----------------
Each map's position axis is cut into 0.4 nm blocks. Practice spots come from even blocks, exam spots from odd
blocks, so the two sets do not share spot rows. (Line scans reach into neighbouring blocks, so a little
underlying data is shared. Say so in the report.)

Usage
-----
  python generate_dataset.py --templates /path/with/csvs --out dataset
  python generate_dataset.py --help

Needs: numpy, pandas, scipy. Reads these files from --templates:
  fig4b_dZdV_map.csv fig5b_dZdV_map.csv fig5c_dZdV_map.csv fig7c_dZdV_map.csv
  fig4b_5b_5c_7c_FER_tracks.csv fig3_xps_N1s.csv

Then, in your own code:
  from generate_dataset import Case
  c = Case("dataset/cases/practice/P0001.json")
  c.V, c.spot, c.reference, c.xps_E, c.xps_I      # what the agents see
  c.remeasure()                                    # at most 2 (BudgetError after that)
  c.line_scan()                                    # at most 1: 13 points, 0.25 nm apart
  c.key                                            # the answer key (keep it away from the agents)
"""
import argparse
import csv
import json
import os
import sys
import zipfile

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d

V_OUT = np.round(np.arange(2.60, 6.9001, 0.01), 2)      # instrument voltage grid (V)
E_OUT = np.round(np.arange(388.0, 408.0001, 0.1), 1)    # XPS binding-energy grid (eV)
SCAN_N, SCAN_STEP = 13, 0.25                            # line scan: 13 points, 0.25 nm apart
REMEASURE_BUDGET, SCAN_BUDGET = 2, 1
BLOCK_NM = 0.4

CASE_TYPES = {
    #  name                 label          after-follow-up rule
    "clean_pristine":      "Consistent",
    "tip_offset_pristine": "Consistent",
    "clean_doped":         "Distinct",
    "grey_zone_shift":     "Inconclusive",
    "noisy_spectrum":      "Inconclusive",
    "patch_edge_right":    "Inconclusive",
    "doped_missing_xps":   "Inconclusive",
    "boundary":            "Inconclusive",   # opt-in only (--boundary N); NOT in DEFAULT_COUNTS
}
DEFAULT_COUNTS = {   # per split; sums to 300
    "clean_pristine": 55, "tip_offset_pristine": 40, "clean_doped": 80, "grey_zone_shift": 35,
    "noisy_spectrum": 30, "patch_edge_right": 30, "doped_missing_xps": 30,
}
SPLIT_CODES = {"practice": 0, "exam": 1, "boundary": 2}   # part of each case's random seed
ID_LETTER = {"practice": "P", "exam": "E", "boundary": "B"}
MANIFEST_FIELDS = ("case_id", "split", "case_type", "expected_label", "expected_label_after_followup",
                   "underlying_truth", "resolvable_by", "world_map", "spot_position_nm",
                   "true_second_resonance_shift_eV", "fwhm_ratio_spot_over_reference", "tip_id", "tip_offset_V",
                   "noise_sigma", "snr_single", "snr_after_two_remeasures", "xps_n_peak_amplitude", "seed")
# Boundary (mixed site) rows: second resonance moved left by at least this much, but the peak is NOT narrower
BOUNDARY_MAX_SHIFT = -0.06
BOUNDARY_MIN_FWHM_RATIO = 1.0


# ----------------------------------------------------------------------------- spectrum helpers
def fer_fit(V, y, centre, half_window=0.35):
    """Centre (centroid of the top half), height above the window floor and full width at half maximum of the
    resonance nearest `centre` (V). Returns (centre_V, height, fwhm_V)."""
    m = (V >= centre - half_window) & (V <= centre + half_window)
    v, s = V[m], y[m]
    i = int(np.argmax(s))
    floor = float(np.min(s))
    h = float(s[i] - floor)
    sel = (np.abs(v - v[i]) <= 0.15) & (s >= floor + 0.5 * h)
    w = s[sel] - floor
    cen = float((v[sel] * w).sum() / w.sum()) if w.sum() > 0 else float(v[i])
    half = floor + 0.5 * h
    lo = i
    while lo > 0 and s[lo] > half:
        lo -= 1
    hi = i
    while hi < len(s) - 1 and s[hi] > half:
        hi += 1
    xl = v[lo] + (half - s[lo]) / (s[lo + 1] - s[lo] + 1e-12) * (v[lo + 1] - v[lo]) if lo < i else v[lo]
    xr = v[hi - 1] + (half - s[hi - 1]) / (s[hi] - s[hi - 1] - 1e-12) * (v[hi] - v[hi - 1]) if hi > i else v[hi]
    return cen, h, float(xr - xl)


def noise_sigma_estimate(y):
    """Noise from the point-to-point differences (robust to the peaks)."""
    d = np.diff(y)
    return float(1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2))


# ----------------------------------------------------------------------------- templates (the real maps)
class World:
    """One digitised map: rows of dZ/dV spectra along a line."""

    def __init__(self, name, path, tracks):
        df = pd.read_csv(path, index_col=0)
        self.name = name
        V = df.columns.astype(float).values
        P = df.index.values.astype(float)
        A = df.values.astype(float)
        for i in range(A.shape[0]):
            bad = np.isnan(A[i])
            if bad.any() and (~bad).sum() > 2:
                A[i, bad] = np.interp(V[bad], V[~bad], A[i, ~bad])
        o = np.argsort(P)
        self.P, self.V, self.A = P[o], V, A[o]
        t = tracks[(tracks["map"] == name) & (tracks["FER"] == 2)].sort_values("position_nm")
        self.fer2 = np.interp(self.P, t.position_nm.values, t.peak_V.values)   # second resonance, per row
        if name == "7c":    # edge (low position) -> interior (high position)
            self.ref_mask = self.P >= 3.4
            self.fer2_ref = float(np.median(self.fer2[self.ref_mask]))
        else:               # far from the dopants = the highest second-resonance position
            q = np.quantile(self.fer2, 0.9)
            self.ref_mask = self.fer2 >= q - 0.012
            self.fer2_ref = float(np.median(self.fer2[self.ref_mask]))
        self.shift = self.fer2 - self.fer2_ref          # per-row shift of the second resonance (V = eV)
        self.block = (self.P // BLOCK_NM).astype(int)
        # width of the second resonance per row, relative to the reference: real doped rows are narrower, but rows
        # on a boundary show two overlapping peaks (the paper notes this) and come out broader
        ref_mean = self.A[self.ref_mask].mean(axis=0)
        _, _, fw_ref = fer_fit(self.V, ref_mean, self.fer2_ref)
        self.fwhm_ratio = np.array([fer_fit(self.V, self.A[i], self.fer2[i], 0.30)[2] for i in range(len(self.P))]) / fw_ref

    def rows(self, cond, split):
        """Row numbers that meet `cond`, away from the map ends. Practice uses even 0.4 nm blocks, exam odd blocks;
        the opt-in "boundary" split uses every block (it is a new case type on the same maps, not new maps)."""
        if split == "boundary":
            keep = cond
        else:
            parity = 0 if split == "practice" else 1
            keep = cond & (self.block % 2 == parity)
        lo, hi = self.P.min() + 1.5, self.P.max() - 1.5      # leave room for the +-1.5 nm line scan
        inner = keep & (self.P >= lo) & (self.P <= hi)
        return np.where(inner if inner.any() else keep)[0]

    def boundary_mask(self):
        """True for rows on a doped-patch edge (a mixed site): moved left a lot, yet the peak is broader, not
        narrower, because two overlapping peaks are seen at once."""
        return (self.shift <= BOUNDARY_MAX_SHIFT) & (self.fwhm_ratio >= BOUNDARY_MIN_FWHM_RATIO)

    def spectrum_at(self, pos):
        """Clean dZ/dV spectrum (on the map's own V grid) at a position, interpolating between rows."""
        pos = float(np.clip(pos, self.P[0], self.P[-1]))
        i = int(np.clip(np.searchsorted(self.P, pos), 1, len(self.P) - 1))
        t = (pos - self.P[i - 1]) / (self.P[i] - self.P[i - 1] + 1e-12)
        return (1 - t) * self.A[i - 1] + t * self.A[i]

    def reference_spectrum(self, rng, n=30):
        idx = rng.choice(np.where(self.ref_mask)[0], size=min(n, int(self.ref_mask.sum())), replace=False)
        return self.A[idx].mean(axis=0)


class Xps:
    """N 1s spectrum template from Fig 3 (fit minus background = the N peak)."""

    def __init__(self, path):
        d = pd.read_csv(path)
        E = d.binding_energy_eV.values
        bg = d.background_norm.values
        fit = d.pyridinic_N_fit_norm.values
        raw = d.raw_data_norm.values
        okb = ~np.isnan(bg)
        self.bg = np.interp(E_OUT, E[okb], bg[okb])
        okf = ~np.isnan(fit) & okb
        net = np.zeros_like(E)
        net[okf] = fit[okf] - bg[okf]
        net[~okf] = 0.0
        self.net = np.interp(E_OUT, E, net)
        self.net[(E_OUT < 393.5) | (E_OUT > 403.5)] = 0.0
        resid = raw[okf] - fit[okf]
        self.sigma = float(np.nanstd(resid))

    def make(self, amp, rng):
        s = self.sigma * rng.uniform(0.8, 1.2)
        return self.bg + amp * self.net + rng.normal(0, s, E_OUT.size)


# ----------------------------------------------------------------------------- case builder
class Common:
    """Settings shared by spot, reference, re-measures and scan: same needle, same session."""

    def __init__(self, rng, tip_offsets, force_big_offset=False):
        self.tip_id = int(rng.integers(len(tip_offsets)))
        d = tip_offsets[self.tip_id]
        if force_big_offset:
            d = float(rng.choice([-1, 1]) * rng.uniform(0.05, 0.08))
        self.tip_d = float(d)
        self.gain = float(rng.uniform(0.8, 1.2))
        self.blur = float(rng.choice([0.0, 0.004, 0.008]))        # extra broadening (V)
        self.b0 = float(rng.normal(0, 0.03))
        self.b1 = float(rng.normal(0, 0.015))                     # baseline slope per V

    def apply(self, world, spec_src, warp=None):
        s = np.interp(V_OUT - self.tip_d, world.V, spec_src)
        if warp is not None:
            s = warp_left(s, warp)
        if self.blur > 0:
            s = gaussian_filter1d(s, self.blur / 0.01, mode="nearest")
        return self.gain * s + self.b0 + self.b1 * (V_OUT - 4.5)


def warp_left(spec, delta2):
    """Move the whole spectrum by delta2 at the second resonance (negative = left); the first resonance moves
    1.35x as much and the third 0.6x (the paper: the shift gets smaller with resonance order)."""
    f = np.interp(V_OUT, [4.2, 5.5, 6.9], [1.35, 1.0, 0.6])
    return np.interp(V_OUT - delta2 * f, V_OUT, spec)


def second_resonance_shift(spot_clean, ref_clean, centre):
    cs, _, _ = fer_fit(V_OUT, spot_clean, centre)
    cr, _, _ = fer_fit(V_OUT, ref_clean, centre)
    return cs - cr


def round_list(a, nd=3):
    return [round(float(x), nd) for x in a]


def build_case(worlds, xps, ctype, split, idx, master_seed, cfg):
    seq = np.random.SeedSequence([master_seed, SPLIT_CODES[split], idx])
    rng = np.random.default_rng(seq)
    case_seed = int(seq.generate_state(1)[0])
    tip_rng = np.random.default_rng([master_seed, 777])
    tip_offsets = tip_rng.uniform(-0.08, 0.08, cfg["n_tips"])           # same needles in every case

    # --- choose world, row, truth ------------------------------------------------
    doped_truth = False
    warp = None
    xps_amp = 0.0
    if ctype in ("clean_pristine", "tip_offset_pristine", "grey_zone_shift", "noisy_spectrum"):
        pool = [w for w in worlds.values()]
    if ctype == "patch_edge_right":
        w = worlds["7c"]
    if ctype in ("clean_doped", "doped_missing_xps"):
        pool = [w for w in worlds.values() if w.name != "7c"]

    if ctype in ("clean_pristine", "tip_offset_pristine", "grey_zone_shift"):
        w, rows = None, np.array([], int)
        while rows.size == 0:
            w = pool[int(rng.integers(len(pool)))]
            rows = w.rows(w.ref_mask & (np.abs(w.shift) <= 0.012), split)
        r = int(rng.choice(rows))
        pos = float(w.P[r])
        if ctype == "grey_zone_shift":
            target = -float(rng.uniform(0.042, 0.058))   # kept inside 0.04-0.06; the warp is tuned below
            warp = target
        underlying = "Consistent"
        xps_amp = float(rng.uniform(0.8, 1.3)) if rng.random() < 0.5 else 0.0   # sample-level, not decisive
    elif ctype == "patch_edge_right":
        rows = w.rows((w.P >= 0.8) & (w.P <= 2.0) & (w.shift >= 0.07), split)
        r = int(rng.choice(rows))
        pos = float(w.P[r])
        underlying = "Consistent"
        xps_amp = float(rng.uniform(0.8, 1.3)) if rng.random() < 0.5 else 0.0
    elif ctype in ("clean_doped", "doped_missing_xps", "noisy_spectrum"):
        want_doped = True if ctype != "noisy_spectrum" else bool(rng.random() < 0.5)
        if want_doped:
            w, rows = None, np.array([], int)
            dp = [x for x in worlds.values() if x.name != "7c"]
            while rows.size == 0:
                w = dp[int(rng.integers(len(dp)))]
                rows = w.rows((w.shift <= -0.08) & (w.fwhm_ratio < 0.95), split)
            r = int(rng.choice(rows))
            pos = float(w.P[r])
            doped_truth = True
            underlying = "Distinct"
            xps_amp = 0.0 if ctype == "doped_missing_xps" else float(rng.uniform(0.8, 1.3))
        else:
            w, rows = None, np.array([], int)
            while rows.size == 0:
                w = pool[int(rng.integers(len(pool)))]
                rows = w.rows(w.ref_mask & (np.abs(w.shift) <= 0.012), split)
            r = int(rng.choice(rows))
            pos = float(w.P[r])
            underlying = "Consistent"
            xps_amp = float(rng.uniform(0.8, 1.3)) if rng.random() < 0.5 else 0.0
    elif ctype == "boundary":   # mixed site at a doped-patch edge: big left shift but a BROADER peak, N present
        w, rows = None, np.array([], int)
        dp = [x for x in worlds.values() if x.name != "7c"]      # 7c has no left-shifted rows
        while rows.size == 0:
            w = dp[int(rng.integers(len(dp)))]
            rows = w.rows(w.boundary_mask(), split)
        r = int(rng.choice(rows))
        pos = float(w.P[r])
        underlying = "Mixed"
        xps_amp = float(rng.uniform(0.8, 1.3))
    else:
        raise ValueError(ctype)

    # --- spectra -----------------------------------------------------------------
    com = Common(rng, tip_offsets, force_big_offset=(ctype == "tip_offset_pristine"))
    ref_src = w.reference_spectrum(rng)
    ref_clean = com.apply(w, ref_src)
    spot_clean = com.apply(w, w.spectrum_at(pos), warp=warp)
    centre = w.fer2_ref + com.tip_d
    true_shift = second_resonance_shift(spot_clean / com.gain, ref_clean / com.gain, centre)
    if ctype == "grey_zone_shift":   # tune the warp so the measured shift of the clean spectra hits the target
        for _ in range(4):
            if abs(true_shift - target) < 0.002:
                break
            warp = warp + (target - true_shift)
            spot_clean = com.apply(w, w.spectrum_at(pos), warp=warp)
            true_shift = second_resonance_shift(spot_clean / com.gain, ref_clean / com.gain, centre)
    _, h_spot, fw_spot = fer_fit(V_OUT, spot_clean, centre)
    _, h_ref, fw_ref = fer_fit(V_OUT, ref_clean, centre)
    amp = float(np.max(spot_clean) - np.median(spot_clean))

    if ctype == "noisy_spectrum":
        snr_single = float(rng.uniform(2.8, 4.2))
        sigma = amp / snr_single
    else:
        sigma = float(rng.uniform(0.03, 0.10))
        snr_single = amp / sigma
    sigma_ref = 0.04

    spot = spot_clean + rng.normal(0, sigma, V_OUT.size)
    reference = ref_clean + rng.normal(0, sigma_ref, V_OUT.size)

    # re-measures: tip drifts a little (0.05 nm rms), fresh noise
    remeasures = []
    for _ in range(REMEASURE_BUDGET):
        p2 = pos + rng.normal(0, cfg["drift_nm"])
        s2 = com.apply(w, w.spectrum_at(p2), warp=warp)
        remeasures.append(s2 + rng.normal(0, sigma, V_OUT.size))

    # line scan: 13 points, 0.25 nm apart, centred on the spot; positions beyond the map end repeat the end row
    rel = (np.arange(SCAN_N) - SCAN_N // 2) * SCAN_STEP
    scan, scan_shift = [], []
    for dx in rel:
        sp = com.apply(w, w.spectrum_at(pos + dx), warp=warp)
        scan_shift.append(second_resonance_shift(sp / com.gain, ref_clean / com.gain, centre))
        scan.append(sp + rng.normal(0, sigma, V_OUT.size))
    n_clipped = int(np.sum((pos + rel < w.P[0]) | (pos + rel > w.P[-1])))

    xps_I = xps.make(xps_amp, rng)

    # --- labels --------------------------------------------------------------------
    label = CASE_TYPES[ctype]
    snr3 = snr_single * np.sqrt(1 + REMEASURE_BUDGET)
    resolvable = "none"
    after = label
    if ctype == "noisy_spectrum":
        if snr3 >= cfg["snr_threshold"]:
            after, resolvable = underlying, "remeasure"
    elif ctype == "patch_edge_right":
        far = [abs(x) for x in (scan_shift[-1], scan_shift[0])]
        if min(far) < 0.04 and n_clipped < SCAN_N // 2:
            after, resolvable = "Consistent", "line_scan"
    cid = ID_LETTER[split] + f"{idx + 1:04d}"
    key = dict(
        case_id=cid, split=split, case_type=ctype, seed=case_seed,
        expected_label=label, expected_label_after_followup=after, underlying_truth=underlying,
        resolvable_by=resolvable, world_map=w.name, spot_position_nm=round(pos, 3),
        true_second_resonance_shift_eV=round(float(true_shift), 4),
        fwhm_ratio_spot_over_reference=round(float(fw_spot / fw_ref), 3),
        tip_id=com.tip_id, tip_offset_V=round(com.tip_d, 4), gain=round(com.gain, 3),
        noise_sigma=round(float(sigma), 4), snr_single=round(float(snr_single), 2),
        snr_after_two_remeasures=round(float(snr3), 2), xps_n_peak_amplitude=round(xps_amp, 3),
        warp_applied_eV=None if warp is None else round(warp, 4),
        line_scan_shift_eV=round_list(scan_shift, 4), line_scan_clipped_points=n_clipped,
    )
    inputs = dict(
        V=round_list(V_OUT, 2), spot=round_list(spot), reference=round_list(reference),
        xps={"E_eV": round_list(E_OUT, 1), "intensity": round_list(xps_I, 4)},
        followups=dict(
            remeasure=[round_list(s) for s in remeasures],
            line_scan=dict(relative_position_nm=round_list(rel, 3), spectra=[round_list(s) for s in scan]),
        ),
        budgets=dict(remeasure=REMEASURE_BUDGET, line_scan=SCAN_BUDGET),
    )
    return dict(case_id=cid, inputs=inputs, answer_key=key)


# ----------------------------------------------------------------------------- reading a case
class BudgetError(RuntimeError):
    pass


class Case:
    """Load one case. The agents get the attributes; the follow-ups cost budget; `key` is the answer."""

    def __init__(self, path):
        with open(path) as f:
            d = json.load(f)
        self.case_id = d["case_id"]
        i = d["inputs"]
        self.V = np.array(i["V"])
        self.spot = np.array(i["spot"])
        self.reference = np.array(i["reference"])
        self.xps_E = np.array(i["xps"]["E_eV"])
        self.xps_I = np.array(i["xps"]["intensity"])
        self._rem = [np.array(x) for x in i["followups"]["remeasure"]]
        self._scan = i["followups"]["line_scan"]
        self.remeasures_left = i["budgets"]["remeasure"]
        self.scans_left = i["budgets"]["line_scan"]
        self._n_rem = 0
        self.key = d["answer_key"]

    def remeasure(self):
        if self.remeasures_left <= 0:
            raise BudgetError("no re-measures left")
        self.remeasures_left -= 1
        s = self._rem[self._n_rem]
        self._n_rem += 1
        return s.copy()

    def line_scan(self):
        if self.scans_left <= 0:
            raise BudgetError("the line scan was already used")
        self.scans_left -= 1
        return np.array(self._scan["relative_position_nm"]), np.array(self._scan["spectra"])


# ----------------------------------------------------------------------------- a plain rule-based reference
def baseline_label(c, snr_threshold=5.0, shift_consistent=0.04, shift_distinct=0.06, narrow_ratio=0.95,
                   use_followups=False):
    """A deliberately simple stand-in for the agents, only to show the set can be solved and is not trivial.
    Quality: SNR. Spectroscopy: shift and width of the second resonance. Sample: N 1s peak above background."""
    spot = c.spot.copy()
    if use_followups and c.remeasures_left >= REMEASURE_BUDGET:
        spot = np.mean([spot, c.remeasure(), c.remeasure()], axis=0)
    sig = noise_sigma_estimate(spot)
    snr = (np.max(gaussian_filter1d(spot, 2)) - np.median(spot)) / max(sig, 1e-6)
    if snr < snr_threshold:
        return "Inconclusive"
    sm, rf = gaussian_filter1d(spot, 2), gaussian_filter1d(c.reference, 2)
    # second resonance = second tallest well-separated peak: take the highest point in 4.6-6.3 V on the reference
    m = (c.V >= 4.6) & (c.V <= 6.3)
    centre = float(c.V[m][np.argmax(rf[m])])
    cs, _, fws = fer_fit(c.V, sm, centre)
    cr, _, fwr = fer_fit(c.V, rf, centre)
    shift = cs - cr
    # peak-above-background test at 398.4 eV: straight-line background through the flanks
    xm = (c.xps_E >= 397.0) & (c.xps_E <= 400.0)
    fl = ((c.xps_E >= 391.0) & (c.xps_E <= 394.5)) | ((c.xps_E >= 402.0) & (c.xps_E <= 406.0))
    line = np.polyfit(c.xps_E[fl], c.xps_I[fl], 1)
    resid = c.xps_I[fl] - np.polyval(line, c.xps_E[fl])
    xps_sig = max(np.std(resid), 1e-6)
    has_n = np.mean(c.xps_I[xm] - np.polyval(line, c.xps_E[xm])) > 3 * xps_sig
    if abs(shift) < shift_consistent:
        return "Consistent"
    if shift <= -shift_distinct and (fws / fwr) < narrow_ratio and has_n:
        return "Distinct"
    if use_followups and shift >= shift_consistent and c.scans_left > 0:
        # peaks moved RIGHT: maybe an island edge. Walk the line scan and see whether one end matches the reference.
        _, spectra = c.line_scan()
        ends = []
        for s in (spectra[0], spectra[-1]):
            ce, _, _ = fer_fit(c.V, gaussian_filter1d(s, 2), centre)
            ends.append(abs(ce - cr))
        if min(ends) < shift_consistent:
            return "Consistent"
    return "Inconclusive"


# ----------------------------------------------------------------------------- main
def write_cases(worlds, xps, order, split, out, seed, cfg):
    """Build one case per entry of `order` (a list of case-type names), save each as <out>/cases/<split>/<id>.json
    and return one manifest row (a dict) per case."""
    d = os.path.join(out, "cases", split)
    os.makedirs(d, exist_ok=True)
    rows = []
    for i, ctype in enumerate(order):
        case = build_case(worlds, xps, ctype, split, i, seed, cfg)
        with open(os.path.join(d, case["case_id"] + ".json"), "w") as f:
            json.dump(case, f, separators=(",", ":"))
        k = case["answer_key"]
        rows.append({c: k[c] for c in MANIFEST_FIELDS})
    return rows


def write_manifest(rows, path):
    """Save manifest rows as a CSV file with one column per field in MANIFEST_FIELDS."""
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--templates", default=".", help="folder with the digitised CSV files")
    ap.add_argument("--out", default="dataset", help="output folder")
    ap.add_argument("--seed", type=int, default=250, help="master seed (changes every case)")
    ap.add_argument("--scale", type=float, default=1.0, help="multiply every case-type count (1.0 = 300 per split)")
    ap.add_argument("--n-tips", type=int, default=8, help="how many different needles (tips) are simulated. "
                    "ASSUMPTION - set this to the number your simulator used")
    ap.add_argument("--snr-threshold", type=float, default=5.0, help="Quality agent's minimum SNR (assumed 5)")
    ap.add_argument("--drift-nm", type=float, default=0.05, help="tip drift between re-measures (nm, rms)")
    ap.add_argument("--no-zip", action="store_true")
    ap.add_argument("--boundary", type=int, default=0, help="ALSO write this many Boundary (mixed-site) cases to "
                    "<out>/cases/boundary/ (ids B0001...) and <out>/manifest_boundary.csv. 0 = off (default); the "
                    "practice and exam cases are the same either way")
    ap.add_argument("--boundary-only", action="store_true", help="write only the Boundary cases (skip practice, "
                    "exam, manifest.csv, settings.json and the zip)")
    a = ap.parse_args()

    tracks = pd.read_csv(os.path.join(a.templates, "fig4b_5b_5c_7c_FER_tracks.csv"))
    worlds = {n: World(n, os.path.join(a.templates, f"fig{n}_dZdV_map.csv"), tracks) for n in ("4b", "5b", "5c", "7c")}
    xps = Xps(os.path.join(a.templates, "fig3_xps_N1s.csv"))
    cfg = dict(n_tips=a.n_tips, snr_threshold=a.snr_threshold, drift_nm=a.drift_nm)
    counts = {k: max(1, int(round(v * a.scale))) for k, v in DEFAULT_COUNTS.items()}

    if a.boundary > 0:   # separate batch with its own seeds (split code 2), so practice/exam are untouched
        brows = write_cases(worlds, xps, ["boundary"] * a.boundary, "boundary", a.out, a.seed, cfg)
        write_manifest(brows, os.path.join(a.out, "manifest_boundary.csv"))
        print(f"wrote {len(brows)} boundary cases to {a.out}/ (manifest_boundary.csv, cases/boundary/)")
    if a.boundary_only:
        return

    rows = []
    for split in ("practice", "exam"):
        order = [t for t, n in counts.items() for _ in range(n)]
        rng = np.random.default_rng([a.seed, 99, 0 if split == "practice" else 1])
        rng.shuffle(order)
        rows += write_cases(worlds, xps, order, split, a.out, a.seed, cfg)
    write_manifest(rows, os.path.join(a.out, "manifest.csv"))
    settings = vars(a).copy()
    if not a.boundary:   # keep settings.json exactly as before when the boundary batch is off
        del settings["boundary"], settings["boundary_only"]
    with open(os.path.join(a.out, "settings.json"), "w") as f:
        json.dump(dict(settings, counts=counts, V_grid=[float(V_OUT[0]), float(V_OUT[-1]), 0.01]), f, indent=1)
    if not a.no_zip:
        zp = os.path.join(a.out, "cases.zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            for split in ("practice", "exam"):
                dd = os.path.join(a.out, "cases", split)
                for fn in sorted(os.listdir(dd)):
                    z.write(os.path.join(dd, fn), f"cases/{split}/{fn}")
    print(f"wrote {len(rows)} cases to {a.out}/ (manifest.csv, cases/, settings.json)")


if __name__ == "__main__":
    sys.exit(main())
