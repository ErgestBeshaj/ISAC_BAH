"""CSFDEC — frequency-domain cancellation with Newton refinement (eq. 39-55).

Cancellation is done in the time domain for clarity (algorithmically equivalent
to the frequency-domain form for a single tone). Each detected target is
refined by a local Newton search on |S(FD,Fr)|² in the spirit of the closed-form
coefficients in eq. 45–48.
"""
from __future__ import annotations

import numpy as np

from .._base import _SerialCanceller
from .._signal import dsft
from .._types import SystemParams


class CSFDEC(_SerialCanceller):
    name = "CSFDEC"

    def __init__(
        self,
        params: SystemParams,
        *,
        oversample_doppler: int = 2,
        oversample_range: int = 2,
        max_targets: int = 10,
        threshold_ratio: float = 0.05,
        newton_iters: int = 15,
        n_refine: int = 3,
    ) -> None:
        super().__init__(
            params,
            oversample_doppler=oversample_doppler,
            oversample_range=oversample_range,
            max_targets=max_targets,
            threshold_ratio=threshold_ratio,
            n_refine=n_refine,
        )
        self.newton_iters = newton_iters

    def _newton_refine(
        self, H: np.ndarray, FD0: float, Fr0: float
    ) -> tuple[float, float, complex]:
        M, N = H.shape
        m_v, n_v = np.arange(M), np.arange(N)
        FD, Fr = FD0, Fr0

        def S_at(fd: float, fr: float) -> complex:
            am = np.exp(-1j * 2 * np.pi * m_v * fd)
            an = np.exp(1j * 2 * np.pi * n_v * fr)
            return (am @ H @ an) / (M * N)

        eps_d, eps_r = 0.5 / self.M0, 0.5 / self.N0
        for _ in range(self.newton_iters):
            J = abs(S_at(FD, Fr)) ** 2
            Jdp = abs(S_at(FD + eps_d, Fr)) ** 2
            Jdm = abs(S_at(FD - eps_d, Fr)) ** 2
            Jrp = abs(S_at(FD, Fr + eps_r)) ** 2
            Jrm = abs(S_at(FD, Fr - eps_r)) ** 2

            g_d = (Jdp - Jdm) / (2 * eps_d)
            g_r = (Jrp - Jrm) / (2 * eps_r)
            h_d = (Jdp - 2 * J + Jdm) / (eps_d ** 2)
            h_r = (Jrp - 2 * J + Jrm) / (eps_r ** 2)
            # Newton step (concave maximum → Hessian should be negative).
            sd = -g_d / h_d if h_d < -1e-12 else g_d * eps_d
            sr = -g_r / h_r if h_r < -1e-12 else g_r * eps_r
            sd = float(np.clip(sd, -2 * eps_d, 2 * eps_d))
            sr = float(np.clip(sr, -2 * eps_r, 2 * eps_r))
            FD += sd
            Fr += sr
            if abs(sd) < 1e-9 and abs(sr) < 1e-9:
                break

        am = np.exp(-1j * 2 * np.pi * m_v * FD)
        an = np.exp(1j * 2 * np.pi * n_v * Fr)
        A = (am @ H @ an) / (M * N)
        return FD, Fr, A

    def _detect_and_estimate(self, H: np.ndarray) -> tuple[float, float, complex]:
        Y = dsft(H, self.M0, self.N0)
        l, p = np.unravel_index(np.abs(Y).argmax(), Y.shape)
        FDc, Frc = l / self.M0 - 0.5, p / self.N0
        return self._newton_refine(H, FDc, Frc)
