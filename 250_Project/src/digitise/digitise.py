"""Digitise line curves from a raster plot (Origin-style: black frame, outward ticks).

Calibration: every major tick is detected and a straight line is fitted, so one
mis-detected tick cannot hide. Curves are found by colour; the sub-pixel centre
of the curve in each pixel column is converted to data units.
"""
import numpy as np
from PIL import Image
from scipy.ndimage import label


def _runs(profile, thr):
    lab, n = label(profile > thr)
    out = []
    for k in range(1, n + 1):
        idx = np.where(lab == k)[0]
        w = profile[idx]
        out.append(float((idx * w).sum() / w.sum()))
    return out


def calibrate(dark, frame, xvals, yvals):
    """Fit pixel->value lines from major ticks. Returns (fx, fy, report)."""
    L, R, B, T = frame["L"], frame["R"], frame["B"], frame["T"]
    # long (major) ticks hang 8-10 px below the bottom axis
    xt = _runs(dark[B + 8:B + 11, L - 8:R + 9].mean(axis=0), 60)
    xt = np.array(xt) + L - 8
    # major ticks stick out 4-9 px to the left of the left axis
    yt = np.array(_runs(dark[T:B + 1, L - 9:L - 4].mean(axis=1), 60)) + T
    if len(xt) != len(xvals) or len(yt) != len(yvals):
        raise ValueError(f"tick count mismatch: x {len(xt)} vs {len(xvals)}, y {len(yt)} vs {len(yvals)}")
    px = np.polyfit(xt, xvals, 1)
    py = np.polyfit(yt, yvals[::-1], 1)   # pixel y grows downward, values listed bottom->top
    rx = np.polyval(px, xt) - xvals
    ry = np.polyval(py, yt) - yvals[::-1]
    # px/py map pixel -> value
    rep = dict(x_resid_max_px=float(np.abs(rx).max() / abs(px[0])),
               y_resid_max_px=float(np.abs(ry).max() / abs(py[0])),
               x_px_per_unit=float(1 / abs(px[0])), y_px_per_unit=float(1 / abs(py[0])),
               x_ticks_px=xt.tolist(), y_ticks_px=yt.tolist())
    return px, py, rep


def curve_weights(rgb, kind):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    if kind == "red":
        w = np.clip((r - np.maximum(g, b)) / 170.0, 0, 1)
        w[(r < 110)] = 0
    elif kind == "black":
        neutral = (rgb.max(axis=2) - rgb.min(axis=2)) < 45
        w = np.clip((200 - rgb.mean(axis=2)) / 150.0, 0, 1) * neutral
    else:
        raise ValueError(kind)
    return w


def trace(w, x0, x1, y0, y1, thr=0.25, max_jump=40):
    """Per-column sub-pixel centre of the curve inside the window. Returns (cols, ys)."""
    cols, ys, tops, bots = [], [], [], []
    prev = None
    for x in range(x0, x1 + 1):
        col = w[y0:y1 + 1, x]
        lab, n = label(col > thr)
        if n == 0:
            continue
        cands = []
        for k in range(1, n + 1):
            idx = np.where(lab == k)[0]
            ww = col[idx]
            cands.append((float((idx * ww).sum() / ww.sum()) + y0, float(ww.sum()), idx.min() + y0, idx.max() + y0))
        if prev is None:
            c = max(cands, key=lambda t: t[1])
        else:
            c = min(cands, key=lambda t: abs(t[0] - prev))
            # reject isolated specks far from the running curve
            if abs(c[0] - prev) > max_jump and c[1] < 1.5:
                continue
        prev = c[0]
        cols.append(x)
        ys.append(c[0])
        tops.append(c[2])
        bots.append(c[3])
    return np.array(cols, float), np.array(ys, float), np.array(tops, float), np.array(bots, float)


def apex_fix(ys, tops, bots, half_thickness, win=4, min_run=8):
    """A very sharp peak puts both of its flanks into one pixel column, so the column
    centre sits far below the true tip. In columns that are local peaks with a long
    run, use the top edge of the stroke plus half the line thickness instead."""
    ys = ys.copy()
    n = len(ys)
    fixed = 0
    for i in range(n):
        if bots[i] - tops[i] < min_run:
            continue
        lo, hi = max(0, i - win), min(n, i + win + 1)
        if tops[i] <= tops[lo:hi].min():
            ys[i] = tops[i] + half_thickness
            fixed += 1
    return ys, fixed


def flat_half_thickness(tops, bots):
    run = bots - tops + 1
    flat = run[run <= 6]
    return float(np.median(flat) / 2) if flat.size else 1.5


def digitise(path, frame, xvals, yvals, exclude, pad=3, curves=("black", "red"), apex=False):
    img = Image.open(path).convert("RGB")
    rgb = np.asarray(img).astype(float)
    dark = 255 - np.asarray(img.convert("L")).astype(float)
    px, py, rep = calibrate(dark, frame, np.array(xvals, float), np.array(yvals, float))
    out = {}
    for kind in curves:
        w = curve_weights(rgb, kind)
        w[:frame["T"] + pad, :] = 0
        w[frame["B"] - pad + 1:, :] = 0
        w[:, :frame["L"] + pad] = 0
        w[:, frame["R"] - pad + 1:] = 0
        for (ex0, ex1, ey0, ey1) in exclude:
            w[ey0:ey1 + 1, ex0:ex1 + 1] = 0
        cols, ys, tops, bots = trace(w, frame["L"] + pad, frame["R"] - pad, frame["T"] + pad, frame["B"] - pad)
        ht = flat_half_thickness(tops, bots)
        ys_fix, nfix = apex_fix(ys, tops, bots, ht) if apex else (ys, 0)
        out[kind] = dict(px=cols, py=ys_fix, x=np.polyval(px, cols), y=np.polyval(py, ys_fix),
                         y_raw=np.polyval(py, ys), apex_columns_fixed=nfix, half_thickness_px=ht)
    return out, rep, (px, py)
