"""RF rectifiers at 65 nm, characterised in periodic steady state.

The output node is clamped by a DC source (the storage capacitor is quasi-static
on RF time scales), so one short transient gives I_out(V_out) and port power.
The excitation is a Thevenin source with open-circuit differential amplitude `amp`
and resistance `rs`. No impedance-matching network is modelled.
"""
from dataclasses import dataclass, replace

import numpy as np

from . import spice

L = 65e-9
TOPOLOGIES = ("cross_coupled", "diode_bridge", "voltage_doubler")


@dataclass(frozen=True)
class Design:
    topology: str = "cross_coupled"
    wn: float = 40e-6
    wp: float = 80e-6
    amp: float = 1.0      # open-circuit peak amplitude [V]
    vout: float = 0.60    # clamped output voltage [V]
    freq: float = 915e6
    rs: float = 1000.0
    temp: float = 27.0
    dvth: float = 0.0     # |Vth| shift applied to all devices [V] (sensitivity only)

    def with_(self, **kw) -> "Design":
        return replace(self, **kw)


def _mos(name, d, g, s, b, kind, w, dvth):
    fingers = max(1, int(round(w / 2e-6)))
    shift = dvth if kind == "nmos" else -dvth
    return f"{name} {d} {g} {s} {b} {kind} W={w / fingers:.4g} L={L} M={fingers} delvto={shift}"


def circuit(p: Design) -> str:
    src = [f"Vs src rfn SIN(0 {p.amp} {p.freq})", f"Rs src rfp {p.rs}",
           f"Vout out 0 {p.vout}", "Cp rfp 0 5f", "Cn rfn 0 5f"]
    if p.topology == "cross_coupled":
        dev = [_mos("M1", "rfp", "rfn", "0", "0", "nmos", p.wn, p.dvth),
               _mos("M2", "rfn", "rfp", "0", "0", "nmos", p.wn, p.dvth),
               _mos("M3", "rfp", "rfn", "out", "out", "pmos", p.wp, p.dvth),
               _mos("M4", "rfn", "rfp", "out", "out", "pmos", p.wp, p.dvth)]
    elif p.topology == "diode_bridge":
        # diode-connected NMOS (gate = drain): conducts drain -> source only
        dev = [_mos("M1", "rfp", "rfp", "out", "0", "nmos", p.wn, p.dvth),
               _mos("M2", "rfn", "rfn", "out", "0", "nmos", p.wn, p.dvth),
               _mos("M3", "0", "0", "rfp", "0", "nmos", p.wn, p.dvth),
               _mos("M4", "0", "0", "rfn", "0", "nmos", p.wn, p.dvth)]
    elif p.topology == "voltage_doubler":
        src = [f"Vs src 0 SIN(0 {p.amp} {p.freq})", f"Rs src rfp {p.rs}",
               "Vn rfn 0 0", f"Vout out 0 {p.vout}", "Cc rfp mid 5p", "Rleak mid 0 10meg"]
        dev = [_mos("M1", "0", "0", "mid", "0", "nmos", p.wn, p.dvth),
               _mos("M2", "mid", "mid", "out", "0", "nmos", p.wn, p.dvth)]
    else:
        raise ValueError(f"unknown topology {p.topology}")
    return "\n".join(src + dev)


def deck(p: Design, cycles: int = 60) -> str:
    step = 1 / p.freq / 100
    return spice.netlist(f"{p.topology} rectifier", circuit(p),
                         f"tran {step:.4g} {cycles / p.freq:.6g} 0 {step:.4g}",
                         ["v(src)", "v(rfp)", "v(rfn)", "i(Vout)", "i(Vs)"], p.temp)


def simulate(p: Design, cycles: int = 60, window: int = 10) -> dict:
    """Return DC output current, power, port PCE and available-power efficiency."""
    d = spice.run(deck(p, cycles))
    t, _, vp, vn, iout, isrc = d.T
    t1 = cycles / p.freq
    avg = lambda y, end: spice.time_average(t, y, end - window / p.freq, end)
    i_o = avg(iout, t1)                      # >0: current flows into the clamp
    vport = vp - (0 if p.topology == "voltage_doubler" else vn)
    pin = avg(vport * -isrc, t1)
    pout = p.vout * i_o
    pavail = p.amp ** 2 / (8 * p.rs)
    prev = avg(iout, t1 - window / p.freq)
    return {"iout_A": i_o, "pin_W": pin, "pout_W": pout,
            "pce": pout / pin if pin > 0 and pout > 0 else 0.0,
            "eta_avail": max(pout, 0.0) / pavail if pavail > 0 else 0.0,
            "settling_err": abs(i_o - prev) / max(abs(i_o), 1e-7)}


def ideal_switch_current(amp: float, vout: float, r_total: float) -> float:
    """First-order model: full-wave synchronous rectifier with series resistance.

    Switches conduct only while |v_s| > vout (no reverse current, no capacitance):
    I = 2 / (pi R) * (sqrt(A^2 - V^2) - V * acos(V / A))
    With R = Rs this is a true upper bound; a larger R_eff can be fitted to SPICE.
    """
    if vout >= amp:
        return 0.0
    return float(2 / (np.pi * r_total)
                 * (np.sqrt(amp**2 - vout**2) - vout * np.arccos(vout / amp)))


def fit_r_eff(amp: float, voltages, currents) -> float:
    """Least-squares effective resistance (linear in 1/R)."""
    basis = np.array([ideal_switch_current(amp, v, 1.0) for v in voltages])
    return float(basis @ basis / (basis @ np.asarray(currents)))
