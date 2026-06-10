"""CLEAN — iterative time-domain cancellation (eq. 27–32)."""
from __future__ import annotations

import numpy as np

from .._base import _SerialCanceller
from .._signal import dsft


class CLEAN(_SerialCanceller):
    name = "CLEAN"

    def _detect_and_estimate(self, H: np.ndarray) -> tuple[float, float, complex]:
        S = dsft(H, self.M0, self.N0)
        l, p = np.unravel_index(np.abs(S).argmax(), S.shape)
        FD = l / self.M0 - 0.5
        Fr = p / self.N0
        return FD, Fr, S[l, p]
