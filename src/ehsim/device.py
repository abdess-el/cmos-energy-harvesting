"""PTM 65 nm transistor characterisation."""
import numpy as np

from . import spice

L = 65e-9
VDD = 1.1


def _deck(kind: str, vg: str, vd: float, analysis: str, temp: float = 27.0) -> str:
    s = 1 if kind == "nmos" else -1
    body = f"""
Vg g 0 {vg}
Vd d 0 {s * vd}
M1 d g 0 0 {kind} W=1u L={L}
"""
    return spice.netlist(f"{kind} characterisation", body, analysis, ["i(Vd)"], temp)


def transfer(kind: str, vd: float = VDD, temp: float = 27.0):
    """|Id|-|Vgs| curve for W = 1 um."""
    s = 1 if kind == "nmos" else -1
    d = spice.run(_deck(kind, "0", vd, f"dc Vg 0 {s * VDD} {s * 0.005}", temp))
    return np.abs(d[:, 0]), np.abs(d[:, 1])


def output(kind: str, vgs: float):
    s = 1 if kind == "nmos" else -1
    d = spice.run(_deck(kind, f"{s * vgs}", 0, f"dc Vd 0 {s * VDD} {s * 0.01}"))
    return np.abs(d[:, 0]), np.abs(d[:, 1])


def metrics(kind: str, temp: float = 27.0) -> dict:
    """Vth (constant current, 100 nA * W/L), swing, Ion and Ioff."""
    v, i = transfer(kind, temp=temp)
    v_lin, i_lin = transfer(kind, vd=0.05, temp=temp)
    icrit = 100e-9 * 1e-6 / L
    vth = float(np.interp(icrit, i_lin, v_lin))
    sub = (v_lin > 0.05) & (v_lin < vth - 0.05)
    slope = np.polyfit(v_lin[sub], np.log10(i_lin[sub]), 1)[0]
    return {"device": kind, "temp_C": temp, "vth_V": vth, "ss_mV_dec": float(1000 / slope),
            "ion_uA_um": float(i[-1] * 1e6), "ioff_nA_um": float(i[0] * 1e9)}
