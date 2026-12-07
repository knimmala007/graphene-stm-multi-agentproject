"""Second-stage helpers: digitise with a caller-supplied calibration (px, py linear fits)."""
import numpy as np
from PIL import Image
from scipy.ndimage import label
from digitise import curve_weights, trace, apex_fix, flat_half_thickness


def runs(profile, thr):
    lab, n = label(profile > thr)
    out = []
    for k in range(1, n + 1):
        idx = np.where(lab == k)[0]
        w = profile[idx]
        out.append(float((idx * w).sum() / w.sum()))
    return np.array(out)


def fit_axes(xt_px, xvals, yt_px, yvals):
    """Linear pixel->value fits. yvals are given in the same order as yt_px (top to bottom)."""
    px = np.polyfit(xt_px, xvals, 1)
    py = np.polyfit(yt_px, yvals, 1)
    rx = np.polyval(px, xt_px) - np.asarray(xvals)
    ry = np.polyval(py, yt_px) - np.asarray(yvals)
    xr = 1 / abs(px[0]); yr = 1 / abs(py[0])
    rep = dict(x_resid_max_px=float(np.abs(rx).max() / abs(px[0])), y_resid_max_px=float(np.abs(ry).max() / abs(py[0])),
               x_px_per_unit=float(abs(px[0]) ** -1), y_px_per_unit=float(abs(py[0]) ** -1))
    return px, py, rep


def trace_curves(rgb, frame, px, py, exclude, kinds=("black", "red"), pad=3, apex=False, weight_fn=None, **kw):
    out = {}
    for kind in kinds:
        w = (weight_fn or curve_weights)(rgb, kind)
        w = w.copy()
        w[:frame["T"] + pad, :] = 0
        w[frame["B"] - pad + 1:, :] = 0
        w[:, :frame["L"] + pad] = 0
        w[:, frame["R"] - pad + 1:] = 0
        for (ex0, ex1, ey0, ey1) in exclude:
            w[ey0:ey1 + 1, ex0:ex1 + 1] = 0
        cols, ys, tops, bots = trace(w, frame["L"] + pad, frame["R"] - pad, frame["T"] + pad, frame["B"] - pad, **kw)
        ht = flat_half_thickness(tops, bots)
        ys_fix, nfix = apex_fix(ys, tops, bots, ht) if apex else (ys, 0)
        out[kind] = dict(px=cols, py=ys_fix, x=np.polyval(px, cols), y=np.polyval(py, ys_fix),
                         apex_columns_fixed=nfix, half_thickness_px=ht)
    return out


def resample(x, y, grid, maxgap):
    """Interpolate onto grid; leave NaN where the nearest source samples are further than maxgap apart."""
    o = np.argsort(x)
    x, y = x[o], y[o]
    yi = np.interp(grid, x, y, left=np.nan, right=np.nan)
    idx = np.searchsorted(x, grid)
    lo = np.clip(idx - 1, 0, len(x) - 1)
    hi = np.clip(idx, 0, len(x) - 1)
    gap = x[hi] - x[lo]
    yi[gap > maxgap] = np.nan
    return yi


def fill(y):
    ok = ~np.isnan(y)
    g = np.arange(len(y))
    return np.interp(g, g[ok], y[ok]), ~ok
