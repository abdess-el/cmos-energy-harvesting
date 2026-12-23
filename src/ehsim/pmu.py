"""Power management: 65 nm LDO (SPICE) and maximum-power-point analysis."""
import numpy as np

from . import rectifier as rect
from . import spice

VREF = 0.50
CL = 100e-9


def _ldo_body(vin: str, load: str) -> str:
    return f"""
Vin vin 0 {vin}
Vref ref 0 {VREF}
* bias mirror (ideal 100 nA reference)
Ib vin nb 100n
Mb nb nb 0 0 nmos W=1u L=500n
Mt tail nb 0 0 nmos W=2u L=500n
* five-transistor error amplifier
M1 x out tail 0 nmos W=4u L=500n
M2 g ref tail 0 nmos W=4u L=500n
M3 x x vin vin pmos W=2u L=500n
M4 g x vin vin pmos W=2u L=500n
* PMOS pass device and output capacitor
Mp out g vin vin pmos W=2u L=100n M=60
CL out 0 {CL}
{load}
"""


def ldo_dc(vin: float, iload: float) -> dict:
    """Operating point: output voltage, quiescent current and efficiency."""
    deck = spice.netlist("LDO operating point", _ldo_body(f"{vin}", f"Bload out 0 I={iload}*tanh(max(v(out),0)/0.02)"),
                         f"dc Vin {vin} {vin + 0.001} 0.001", ["v(out)", "i(Vin)"])
    row = spice.run(deck)[0]
    vout, iin = float(row[1]), float(-row[2])
    return {"vin": vin, "iload": iload, "vout": vout, "iin": iin, "iq": iin - iload,
            "efficiency": vout * iload / (vin * iin)}


def ldo_load_step(vin: float = 0.7, low: float = 1e-6, high: float = 150e-6):
    """Transient response to a 1 ms current burst. Returns (t, vout, iload_nominal)."""
    load = (f"Vctl ctl 0 PULSE({low} {high} 2m 1u 1u 1m 10)\n"
            "Bload out 0 I=v(ctl)*tanh(max(v(out),0)/0.02)")
    deck = spice.netlist("LDO load step", _ldo_body(f"{vin}", load),
                         "tran 1u 5m 0 1u", ["v(out)"])
    d = spice.run(deck)
    il = np.where((d[:, 0] >= 2e-3) & (d[:, 0] < 3.001e-3), high, low)
    return d[:, 0], d[:, 1], il


def iv_curve(design: rect.Design, voltages) -> tuple[np.ndarray, np.ndarray]:
    """Rectifier DC output current as a function of the clamped output voltage."""
    res = [rect.simulate(design.with_(vout=float(v))) for v in voltages]
    return np.asarray(voltages, float), np.array([r["iout_A"] for r in res])


def mpp(voltages: np.ndarray, currents: np.ndarray) -> dict:
    """Maximum power point and open-circuit voltage from an I-V table."""
    v = np.linspace(voltages[0], voltages[-1], 2000)
    i = np.interp(v, voltages, currents)
    k = int(np.argmax(v * i))
    neg = np.flatnonzero(i <= 0)
    voc = float(v[neg[0]]) if neg.size else float("nan")
    return {"vmpp": float(v[k]), "pmpp": float(v[k] * i[k]), "voc": voc}
