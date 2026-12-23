"""System-level charge/storage simulation on millisecond-to-second time scales.

rectifier (SPICE I-V table) -> storage capacitor -> hysteretic supervisor -> LDO -> IoT load
The supervisor is behavioural (ideal comparator with a fixed quiescent current).
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class System:
    c_store: float = 100e-6      # storage capacitance [F]
    r_leak: float = 5e6          # capacitor leakage [ohm]
    esr: float = 0.2             # equivalent series resistance [ohm]
    v_on: float = 0.65           # load enabled above this voltage
    v_off: float = 0.57          # load disabled below this voltage
    i_sup: float = 50e-9         # supervisor quiescent current (assumed)
    iq_ldo: float = 300e-9       # LDO quiescent current (from SPICE)
    i_sleep: float = 1e-6        # load sleep current
    i_active: float = 150e-6     # load active current
    t_active: float = 5e-3       # active burst length [s]
    period: float = 1.0          # duty-cycle period [s]
    v_reg: float = 0.50


def simulate(sys: System, iv, t_end: float, dt: float = 1e-3, v0: float = 0.0,
             rf_on=lambda t: True, iv_off=None) -> dict:
    """Integrate C dV/dt = i_rect - i_load - i_leak. `iv` = (voltages, currents)."""
    n = int(round(t_end / dt))
    t = np.arange(n + 1) * dt
    v = np.empty(n + 1)
    enabled = np.zeros(n + 1, dtype=bool)
    v[0], on, t_start = v0, False, 0.0
    e = {"harvested": 0.0, "load": 0.0, "ldo": 0.0, "leak": 0.0, "esr": 0.0, "supervisor": 0.0}
    bursts = brownouts = 0
    steps_period, steps_active = int(round(sys.period / dt)), int(round(sys.t_active / dt))
    start_k = 0
    for k in range(n):
        vk = v[k]
        if not on and vk >= sys.v_on:
            on, start_k = True, k
            t_start = t_start or t[k]
        elif on and vk <= sys.v_off:
            on = False
            brownouts += 1
        table = iv if rf_on(t[k]) else (iv_off or (iv[0], np.zeros_like(iv[0])))
        i_h = float(np.interp(vk, table[0], table[1]))
        i_load = i_ldo = 0.0
        if on:
            phase = (k - start_k) % steps_period
            i_load = sys.i_active if phase < steps_active else sys.i_sleep
            i_ldo = i_load + sys.iq_ldo
            bursts += phase == steps_active - 1
        i_leak = vk / sys.r_leak
        i_sup = sys.i_sup if vk > 0 else 0.0
        i_net = i_h - i_ldo - i_leak - i_sup
        v[k + 1] = max(vk + i_net * dt / sys.c_store, 0.0)
        vm = 0.5 * (vk + v[k + 1])
        e["harvested"] += vm * i_h * dt
        e["load"] += sys.v_reg * i_load * dt
        e["ldo"] += (vm * i_ldo - sys.v_reg * i_load) * dt
        e["leak"] += vm * i_leak * dt
        e["supervisor"] += vm * i_sup * dt
        e["esr"] += (i_h - i_ldo) ** 2 * sys.esr * dt
        enabled[k + 1] = on
    e["stored_delta"] = 0.5 * sys.c_store * (v[-1] ** 2 - v0 ** 2)
    return {"t": t, "v": v, "enabled": enabled, "energy_J": e, "bursts": int(bursts),
            "brownouts": brownouts, "t_start_s": t_start or None}


def min_capacitance(sys: System) -> float:
    """Capacitance that lets one active burst fit inside the hysteresis window (no harvest)."""
    q = (sys.i_active + sys.iq_ldo + sys.i_sup) * sys.t_active
    return q / (sys.v_on - sys.v_off)
