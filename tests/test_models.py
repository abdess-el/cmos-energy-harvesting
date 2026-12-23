import numpy as np
import pytest

from ehsim import device, pmu, spice, storage
from ehsim import rectifier as rect

needs_spice = pytest.mark.skipif(not spice.available(), reason="ngspice/model not available")


def test_ideal_model_limits():
    assert rect.ideal_switch_current(1.0, 1.0, 1000) == 0
    assert rect.ideal_switch_current(1.0, 0.0, 1000) == pytest.approx(2 / (np.pi * 1000))


def test_fit_recovers_resistance():
    v = np.linspace(0, 0.8, 9)
    i = [rect.ideal_switch_current(1.0, x, 1500) for x in v]
    assert rect.fit_r_eff(1.0, v, i) == pytest.approx(1500)


def test_mpp_of_linear_source():
    v = np.linspace(0, 1, 11)
    m = pmu.mpp(v, (1 - v) * 1e-3)
    assert m["vmpp"] == pytest.approx(0.5, abs=1e-2)
    assert m["voc"] == pytest.approx(1.0, abs=1e-2)


def test_storage_energy_balance():
    iv = (np.array([0.0, 1.0]), np.array([100e-6, 0.0]))
    r = storage.simulate(storage.System(), iv, 5)
    e = r["energy_J"]
    used = e["load"] + e["ldo"] + e["leak"] + e["supervisor"] + e["stored_delta"]
    assert e["harvested"] == pytest.approx(used, rel=0.01)


def test_no_source_no_start():
    iv = (np.array([0.0, 1.0]), np.array([0.0, 0.0]))
    r = storage.simulate(storage.System(), iv, 1)
    assert r["t_start_s"] is None and r["bursts"] == 0


@needs_spice
def test_device_metrics_plausible():
    m = device.metrics("nmos")
    assert 0.15 < m["vth_V"] < 0.5
    assert 60 < m["ss_mV_dec"] < 130


@needs_spice
def test_dvth_reduces_on_current():
    base = rect.Design(wn=2e-6, wp=6e-6, amp=0.7, vout=0.3)
    assert rect.simulate(base.with_(dvth=0.1))["iout_A"] < rect.simulate(base)["iout_A"]


@needs_spice
def test_rectifier_physics():
    r = rect.simulate(rect.Design(wn=2e-6, wp=6e-6))
    assert 0 < r["pce"] < 1
    assert 0 < r["eta_avail"] < 1
    assert r["settling_err"] < 0.02


@needs_spice
def test_ldo_regulates():
    assert pmu.ldo_dc(0.65, 150e-6)["vout"] == pytest.approx(0.5, abs=0.02)
