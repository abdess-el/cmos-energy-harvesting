# Methodology

## Rectifier characterisation
The output is clamped by a DC source because the storage voltage is quasi-static compared
with 915 MHz. A 60-cycle transient (100 points per cycle) is run and the last 10 cycles averaged.

- `Pout = Vout * avg(Iout)`
- `Pin = avg(v_port * i_port)`, after the source resistance
- `PCE = Pout / Pin` (port efficiency)
- `eta_avail = Pout / (A^2 / (8 Rs))`

`settling_err` compares the last two averaging windows.

## Analytical model
`I = 2/(pi R) * (sqrt(A^2 - V^2) - V*acos(V/A))`. With `R = Rs` it is an upper bound.
`R_eff` is least-squares fitted at A = 1.0 V and reused at 0.8 V and 1.2 V.
Reverse conduction and capacitance are not captured.

## Optimisation
Objective: maximise DC output power at Vout = 0.6 V. Variables: Wn and Wp/Wn, L = 65 nm.
Grid search, then Nelder-Mead in log space.

## Storage
`C dV/dt = I_rect(V) - I_ldo - V/R_leak - I_supervisor`, explicit Euler, 1 ms step.
ESR loss is estimated but not fed back into the voltage.
Load: 1 µA sleep, 150 µA burst of 20 ms every second. Capacitance lower bound for one burst
with no harvest: `C_min = I*t / (V_on - V_off)`, about 38 µF.
