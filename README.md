# CMOS Energy Harvesting System Modeling and Optimization for Ultra-Low-Power IoT Devices

**Author:** EL OMARY ABDESSAMAD · [العربية](README_ar.md)

RF energy harvesting chain simulated with **ngspice** and **Python** using the public
**PTM 65 nm** predictive model.

> **Scope:** this is a simulation study. It does **not** use the TSMC 65 nm PDK or any
> foundry library. There is no layout, extraction or silicon measurement.

```
RF source (915 MHz, Rs) -> CMOS rectifier -> storage capacitor -> supervisor -> LDO -> IoT load
        SPICE                  SPICE           Python ODE        behavioural    SPICE   profile
```

## Quick start
```bash
sudo apt install ngspice        # tested with ngspice 42
pip install -r requirements.txt
make run                        # downloads the model card, regenerates results/
make test
```

## What is inside
| Task | Code | Output in `results/` |
|---|---|---|
| 65 nm device characteristics | `src/ehsim/device.py` | `01_devices.png`, `device_metrics.csv` |
| Rectifier modelling (3 topologies) | `src/ehsim/rectifier.py` | `02_topologies.png` |
| Conversion-efficiency optimisation | `src/ehsim/optimize.py` | `03_sizing.png`, `sizing_grid.csv` |
| Analytical model vs SPICE | `rectifier.py` | `04_model_vs_spice.png` |
| Maximum power point analysis | `src/ehsim/pmu.py` | `05_mppt.png`, `mppt.csv` |
| Power management (65 nm LDO) | `pmu.py` | `06_ldo_step.png`, `ldo_dc.csv` |
| Charging and storage | `src/ehsim/storage.py` | `07_storage.png`, `capacitor_sweep.csv` |
| Temperature / Vth sensitivity | `scripts/run_all.py` | `sensitivity.csv` |

Standalone netlists are in `spice/` (run `cd spice && ngspice -b cross_coupled.cir`).

## Key results
Conditions: 915 MHz, open-circuit amplitude 1.0 V, Rs = 1 kΩ (125 µW available), 27 °C.

**Topologies** (each sized separately, at its own best output voltage)

| Topology | Pout (µW) | Vout (V) | Port PCE (%) |
|---|---|---|---|
| Cross-coupled | 84 | 0.40 | 80 |
| Voltage doubler | 37 | 0.45 | 40 |
| Diode-connected bridge | 16 | 0.20 | 27 |

**Sizing for a 0.6 V storage node:** Wn = 1.5 µm, Wp = 6.1 µm gives 43 µW, port PCE 72 %,
35 % of available power. A 40/80 µm design *discharges* the storage node (-347 µW)
because of reverse conduction.

![topologies](results/02_topologies.png)

**Maximum power point:** Vmpp is about 0.63 x Voc. Fractional-Voc tracking reaches over 99 %
of the maximum in this model; a fixed 0.6 V reaches 0 to 89 % depending on amplitude.
This is an upper bound: the converter that would hold that voltage is not modelled.

**Reverse leakage:** with RF off, the cross-coupled rectifier drains the storage capacitor.
A reverse-blocking switch is needed.

![storage](results/07_storage.png)

**Analytical model:** one fitted resistance (2.3 kΩ) gives an RMS error of 13 % of peak current
at the fitted amplitude and 14 to 24 % at others. Use it for trends, not for design sign-off.

## Limitations
- PTM is predictive; absolute numbers will differ from any real process.
- No impedance-matching network, pad, package, layout parasitics or inductor/capacitor losses.
- The voltage source is ideal behind Rs; antenna behaviour is not modelled.
- LDO reference, bias current source and supervisor comparator are ideal/behavioural.
- The blocking switch in the system model is ideal.
- Vth shifts and temperature sweeps are sensitivity tests, **not** foundry corners or Monte Carlo.
- The LDO has no phase/gain margin analysis; stability is only checked by load-step transient.

## Future work
Matching network, self-compensated rectifier, real reverse-blocking switch, on-chip reference,
boost converter with closed-loop MPPT, layout with an open PDK.

## License and model source
Code: MIT. The PTM card ([Predictive Technology Model](https://mec.umn.edu/ptm)) is not
redistributed; see `models/README.md`. The download script uses a pinned third-party mirror
with a SHA-256 check.
