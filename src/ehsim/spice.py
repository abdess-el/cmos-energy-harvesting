"""Thin ngspice batch-mode wrapper."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "models" / "ptm65.lib"
NGSPICE = os.environ.get("NGSPICE", "ngspice")


class SpiceError(RuntimeError):
    pass


def available() -> bool:
    return shutil.which(NGSPICE) is not None and MODEL.exists()


def netlist(title: str, body: str, analysis: str, vectors: list[str], temp: float = 27.0) -> str:
    """Assemble a complete deck that writes `vectors` to out.txt."""
    return (f"* {title}\n.include \"{MODEL}\"\n.temp {temp}\n{body.strip()}\n"
            f".control\nset wr_singlescale\nset wr_vecnames\n{analysis}\n"
            f"wrdata out.txt {' '.join(vectors)}\nquit\n.endc\n.end\n")


def run(deck: str, timeout: int = 120) -> np.ndarray:
    """Run a deck and return [sweep, vec1, vec2, ...] as a 2-D array."""
    if not available():
        raise SpiceError("ngspice or models/ptm65.lib missing (run scripts/fetch_models.py)")
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "deck.cir").write_text(deck)
        proc = subprocess.run([NGSPICE, "-b", "deck.cir"], cwd=tmp, capture_output=True,
                              text=True, timeout=timeout)
        out = Path(tmp, "out.txt")
        if not out.exists():
            raise SpiceError(proc.stdout[-2000:] + proc.stderr[-2000:])
        return np.loadtxt(out, skiprows=1, ndmin=2)


def time_average(t: np.ndarray, y: np.ndarray, t0: float, t1: float) -> float:
    """Time average over [t0, t1] with interpolated end points (non-uniform t)."""
    inside = (t > t0) & (t < t1)
    tt = np.concatenate(([t0], t[inside], [t1]))
    yy = np.concatenate(([np.interp(t0, t, y)], y[inside], [np.interp(t1, t, y)]))
    return float(np.trapezoid(yy, tt) / (t1 - t0))
