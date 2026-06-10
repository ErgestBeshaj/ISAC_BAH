"""Algorithm registry and convenience runner."""
from __future__ import annotations

import numpy as np

from ._base import RadarAlgorithm
from ._types import RadarOutput, SystemParams
from .algorithms import CLEAN, CSFDEC, MAPML, MWL, MZEM, MZML, TwoDFFT, TwoDMUSIC

ALGORITHMS: dict[str, type[RadarAlgorithm]] = {
    "2D-FFT": TwoDFFT,
    "CLEAN": CLEAN,
    "CSFDEC": CSFDEC,
    "2D-MUSIC": TwoDMUSIC,
    "MWL": MWL,
    "MAP-ML": MAPML,
    "MZML": MZML,
    "MZEM": MZEM,
}


def run_all(
    params: SystemParams,
    H_hat: np.ndarray,
    K_est: int | None = None,
) -> dict[str, RadarOutput]:
    """Run every algorithm with the same input and return their RadarOutputs."""
    return {name: cls(params).run(H_hat, K_est=K_est) for name, cls in ALGORITHMS.items()}
