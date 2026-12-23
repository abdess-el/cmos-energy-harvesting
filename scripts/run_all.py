#!/usr/bin/env python3
"""Reproduce every result: CSV tables, figures, summary.json and example netlists."""
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ehsim import device, optimize, pmu, spice, storage  # noqa: E402
from ehsim import rectifier as rect  # noqa: E402

OUT, NET = ROOT / "results", ROOT / "spice"


def save_csv(name, rows):
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def save_fig(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=140)
    plt.close(fig)


def devices():
    fig, ax = plt.subplots(1, 3, figsize=(14, 4))
    for kind in ("nmos", "pmos"):
        v, i = device.transfer(kind)
        ax[0].semilogy(v, i, label=kind.upper())
    ax[0].set(xlabel="|Vgs| [V]", ylabel="|Id| [A], W = 1 µm", title="Transfer, |Vds| = 1.1 V")
    for a, kind in zip(ax[1:], ("nmos", "pmos")):
        for vgs in (0.3, 0.5, 0.7, 0.9, 1.1):
            v, i = device.output(kind, vgs)
            a.plot(v, i * 1e6, label=f"{vgs} V")
        a.set(xlabel="|Vds| [V]", ylabel="|Id| [µA/µm]", title=f"{kind.upper()} output")
    for a in ax:
        a.legend()
        a.grid(True)
    save_fig(fig, "01_devices")
    rows = [device.metrics(k, t) for k in ("nmos", "pmos") for t in (-20, 27, 85)]
    save_csv("device_metrics", rows)
    return rows


def topologies():
    v = np.linspace(0.05, 0.75, 15)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    rows = []
    for top in rect.TOPOLOGIES:
        best = None
        for wn in (1e-6, 2e-6, 4e-6, 8e-6, 16e-6, 32e-6, 64e-6, 128e-6):  # each topology gets its own size
            base = rect.Design(topology=top, wn=wn, wp=4 * wn)
            res = [rect.simulate(base.with_(vout=float(x))) for x in v]
            p = np.array([max(r["pout_W"], 0) * 1e6 for r in res])
            if best is None or p.max() > best[1].max():
                best = (wn, p, res)
        wn, p, res = best
        ax[0].plot(v, p, "o-", label=top)
        ax[1].plot(v, [r["pce"] * 100 for r in res], "o-", label=top)
        k = int(p.argmax())
        rows.append({"topology": top, "wn_um": wn * 1e6, "best_vout_V": round(float(v[k]), 3),
                     "pout_uW": float(p[k]), "pce_pct": res[k]["pce"] * 100})
    ax[0].set(xlabel="Vout [V]", ylabel="Pout [µW]", title="Output power (A = 1 V)")
    ax[1].set(xlabel="Vout [V]", ylabel="PCE [%]", title="Port conversion efficiency")
    for a in ax:
        a.legend()
        a.grid(True)
    save_fig(fig, "02_topologies")
    save_csv("topologies", rows)
    return rows


def optimization():
    base = rect.Design()
    design, res, rows = optimize.size_cross_coupled(base)
    save_csv("sizing_grid", rows)
    widths = sorted({r["wn_um"] for r in rows})
    betas = sorted({r["beta"] for r in rows})
    z = np.array([[next(r["pout_uW"] for r in rows if r["wn_um"] == w and r["beta"] == b)
                   for w in widths] for b in betas])
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    cs = ax.contourf(widths, betas, np.clip(z, 0, None), 20)
    ax.plot(design.wn * 1e6, design.wp / design.wn, "r*", ms=15, label="optimum")
    ax.set(xscale="log", xlabel="Wn [µm]", ylabel="Wp / Wn", title="Pout [µW] at Vout = 0.6 V (negative shown as 0)")
    ax.legend()
    fig.colorbar(cs)
    save_fig(fig, "03_sizing")
    ref = rect.simulate(base)  # un-optimised starting design (40/80 um)
    summary = {"wn_um": design.wn * 1e6, "wp_um": design.wp * 1e6,
               "pout_uW": res["pout_W"] * 1e6, "pce_pct": res["pce"] * 100,
               "eta_avail_pct": res["eta_avail"] * 100,
               "reference_40_80um_pout_uW": ref["pout_W"] * 1e6}
    return design, summary


def validation(design):
    """Fit R_eff at A = 1.0 V, then predict other amplitudes without refitting."""
    v = np.linspace(0, 0.9, 19)
    fig, ax = plt.subplots(figsize=(6.5, 4))
    curves = {a: pmu.iv_curve(design.with_(amp=a), v)[1] for a in (1.0, 0.8, 1.2)}
    fwd = curves[1.0] > 0
    r_eff = rect.fit_r_eff(1.0, v[fwd], curves[1.0][fwd])
    rows, errors = [], {}
    for amp, i in curves.items():
        model = np.array([rect.ideal_switch_current(amp, x, r_eff) for x in v])
        m = i > 0
        errors[str(amp)] = float(100 * np.sqrt(np.mean((model[m] - i[m]) ** 2)) / i.max())
        line, = ax.plot(v[m], i[m] * 1e6, "o", label=f"ngspice, A = {amp} V")
        ax.plot(v[m], model[m] * 1e6, "--", color=line.get_color())
        rows += [{"amp_V": amp, "vout_V": float(a), "spice_uA": float(b) * 1e6,
                  "model_uA": float(c) * 1e6} for a, b, c in zip(v, i, model)]
    ax.set(xlabel="Vout [V]", ylabel="Iout [µA]",
           title=f"SPICE (points) vs model (dashed), R_eff = {r_eff:.0f} Ω")
    ax.legend()
    ax.grid(True)
    save_fig(fig, "04_model_vs_spice")
    save_csv("iv_validation", rows)
    return {"r_eff_ohm": r_eff, "rmse_pct_of_peak": errors}


def mppt(design):
    v = np.linspace(0, 0.9, 37)
    rows = []
    for amp in (0.7, 0.8, 0.9, 1.0, 1.1, 1.2):
        _, i = pmu.iv_curve(design.with_(amp=amp), v)
        m = pmu.mpp(v, i)
        rows.append({"amp_V": amp, "voc_V": m["voc"], "vmpp_V": m["vmpp"],
                     "pmpp_uW": m["pmpp"] * 1e6,
                     "p_fixed_0v6_uW": max(float(np.interp(0.6, v, i)) * 0.6, 0) * 1e6,
                     "_i": i})
    k = float(np.mean([r["vmpp_V"] / r["voc_V"] for r in rows]))
    for r in rows:
        i = r.pop("_i")
        vf = k * r["voc_V"]
        r["focv_tracking_pct"] = 100 * vf * float(np.interp(vf, v, i)) * 1e6 / r["pmpp_uW"]
        r["fixed_tracking_pct"] = 100 * r["p_fixed_0v6_uW"] / r["pmpp_uW"]
    save_csv("mppt", rows)
    amps = [r["amp_V"] for r in rows]
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.plot(amps, [r["focv_tracking_pct"] for r in rows], "o-", label=f"FOCV, k = {k:.2f}")
    ax.plot(amps, [r["fixed_tracking_pct"] for r in rows], "s-", label="fixed 0.6 V")
    ax.set(xlabel="Source amplitude [V]", ylabel="Tracking efficiency [%]", title="MPPT strategy")
    ax.legend()
    ax.grid(True)
    save_fig(fig, "05_mppt")
    return k


def sensitivity(design):
    rows = []
    for temp in (-20, 27, 85):
        for dvth in (-0.05, 0.0, 0.05):
            r = rect.simulate(design.with_(temp=temp, dvth=dvth))
            rows.append({"temp_C": temp, "dVth_mV": dvth * 1000, "pout_uW": r["pout_W"] * 1e6,
                         "pce_pct": r["pce"] * 100})
    save_csv("sensitivity", rows)
    return rows


def ldo():
    rows = [pmu.ldo_dc(vin, il) for vin in (0.57, 0.60, 0.65, 0.70, 0.80, 0.90)
            for il in (1e-6, 50e-6, 150e-6)]
    save_csv("ldo_dc", rows)
    t, v, il = pmu.ldo_load_step(0.6)
    fig, ax = plt.subplots(2, 1, figsize=(7, 5), sharex=True)
    ax[0].plot(t * 1e3, il * 1e6)
    ax[0].set(ylabel="Iload [µA]", title="LDO load step, Vin = 0.6 V")
    ax[1].plot(t * 1e3, v)
    ax[1].set(xlabel="t [ms]", ylabel="Vout [V]")
    for a in ax:
        a.grid(True)
    save_fig(fig, "06_ldo_step")
    return rows


def system(design):
    v = np.linspace(0, 0.9, 37)
    iv = pmu.iv_curve(design, v)
    iv_leaky = pmu.iv_curve(design.with_(amp=0.0), v)
    sys_ = storage.System(t_active=20e-3)
    rf_on = lambda t: t < 10 or t >= 40  # 30 s RF outage
    runs = {"ideal blocking switch": storage.simulate(sys_, iv, 50, rf_on=rf_on),
            "no reverse blocking": storage.simulate(sys_, iv, 50, rf_on=rf_on, iv_off=iv_leaky)}
    fig, ax = plt.subplots(figsize=(8, 4))
    for name, r in runs.items():
        ax.plot(r["t"], r["v"], label=name)
    ax.axhline(sys_.v_on, ls=":", c="g")
    ax.axhline(sys_.v_off, ls=":", c="r")
    ax.axvspan(10, 40, alpha=0.1, color="gray")
    ax.set(xlabel="t [s]", ylabel="Vstore [V]", title="Charge / discharge (grey = RF off)")
    ax.legend()
    ax.grid(True)
    save_fig(fig, "07_storage")
    caps = []
    for c in (22e-6, 47e-6, 100e-6, 220e-6, 470e-6):
        s = storage.System(c_store=c, t_active=20e-3)
        r = storage.simulate(s, iv, 20)
        caps.append({"C_uF": c * 1e6, "t_start_s": r["t_start_s"], "bursts": r["bursts"],
                     "brownouts": r["brownouts"]})
    save_csv("capacitor_sweep", caps)
    return {"C_min_uF": storage.min_capacitance(sys_) * 1e6,
            "scenarios": {n: {"energy_uJ": {k: x * 1e6 for k, x in r["energy_J"].items()},
                              "bursts": r["bursts"], "brownouts": r["brownouts"],
                              "t_start_s": r["t_start_s"]} for n, r in runs.items()},
            "capacitor_sweep": caps}


def netlists(design):
    for top in rect.TOPOLOGIES:
        deck = rect.deck(design.with_(topology=top))
        deck = deck.replace(str(spice.MODEL), "../models/ptm65.lib")
        (NET / f"{top}.cir").write_text(deck)


def main():
    OUT.mkdir(exist_ok=True)
    NET.mkdir(exist_ok=True)
    print("devices");       dev = devices()
    print("topologies");    top = topologies()
    print("optimisation");  design, opt = optimization()
    print("validation");    val = validation(design)
    print("mppt");          k = mppt(design)
    print("sensitivity");   sens = sensitivity(design)
    print("ldo");           ldo_rows = ldo()
    print("system");        sysres = system(design)
    netlists(design)
    summary = {"devices": dev, "topologies": top, "optimum": opt, "focv_k": k, "model_validation": val,
               "sensitivity": sens, "ldo": ldo_rows, "system": sysres}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
