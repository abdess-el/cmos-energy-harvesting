"""Rectifier sizing: coarse grid followed by Nelder-Mead refinement in log space."""
import numpy as np
from scipy.optimize import minimize

from . import rectifier as rect

W_BOUNDS = (0.3e-6, 100e-6)
BETA_BOUNDS = (0.5, 6.0)


def size_cross_coupled(base: rect.Design, widths=None, betas=(1, 1.5, 2, 3, 4, 6)):
    """Maximise DC output power at base.vout. Returns (design, result, grid_rows)."""
    widths = np.geomspace(0.5e-6, 32e-6, 7) if widths is None else widths
    cache, rows = {}, []

    def evaluate(wn, beta):
        key = (round(wn, 9), round(beta, 3))
        if key not in cache:
            d = base.with_(topology="cross_coupled", wn=key[0], wp=key[0] * key[1])
            cache[key] = (d, rect.simulate(d))
        return cache[key]

    for w in widths:
        for b in betas:
            _, r = evaluate(w, b)
            rows.append({"wn_um": w * 1e6, "beta": b, "pout_uW": r["pout_W"] * 1e6,
                         "pce": r["pce"]})
    best = max(rows, key=lambda r: r["pout_uW"])

    def cost(x):
        wn, beta = np.exp(x)
        wn, beta = np.clip(wn, *W_BOUNDS), np.clip(beta, *BETA_BOUNDS)
        return -evaluate(float(wn), float(beta))[1]["pout_W"] * 1e6

    x0 = np.log([best["wn_um"] * 1e-6, best["beta"]])
    simplex = [x0, x0 + [0.3, 0], x0 + [0, 0.3]]
    minimize(cost, x0, method="Nelder-Mead",
             options={"initial_simplex": simplex, "xatol": 0.02, "fatol": 0.05, "maxiter": 60})
    design, result = max(cache.values(), key=lambda c: c[1]["pout_W"])
    return design, result, rows
