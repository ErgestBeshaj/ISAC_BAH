"""2-D FFT periodogram (eq. 18–26)."""
from __future__ import annotations

import numpy as np

from .._base import RadarAlgorithm
from .._signal import dsft, find_local_maxima
from .._types import RadarOutput


class TwoDFFT(RadarAlgorithm):
    name = "2D-FFT"

    def run(self, H_hat: np.ndarray, K_est: int | None = None) -> RadarOutput:
        S = dsft(H_hat, self.M0, self.N0)
        rd_map = np.abs(S) ** 2
        r_ax, v_ax = self.axes()

        K = K_est if K_est is not None else 5
        peaks = find_local_maxima(rd_map, K)
        # Eq. 25: Â = L_D · L_r · S[l̂, p̂].
        scale = self.LD * self.Lr
        targets = [(r_ax[p], v_ax[l], scale * S[l, p]) for (l, p) in peaks]
        return RadarOutput(rd_map, r_ax, v_ax, targets, self.name)
