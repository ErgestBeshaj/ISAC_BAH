"""Reference signal generator + multi-target channel + signal stripping."""
from __future__ import annotations

import numpy as np

from ._types import C_LIGHT, SystemParams, Target


class OFDMRadarSimulator:
    """End-to-end JCAS data path:

    - QPSK pseudo-random pilot grid s[m,n] (mimics density-1 fully-populated CSI-RS)
    - multi-target collocated radar return:
        Y[m,n] = Σ_k A_k · exp(+j2π m FD_k) · exp(-j2π n Fr_k) · s[m,n] + noise
        FD_k = 2 v_k fc Ts / c          (normalized Doppler)
        Fr_k = 2 R_k Δf  / c            (normalized delay)
    - signal-stripped estimate H_hat = Y / s, the input to all algorithms.
    """

    def __init__(self, params: SystemParams, seed: int = 0) -> None:
        self.p = params
        self.rng = np.random.default_rng(seed)

    def generate_csi_rs(self) -> np.ndarray:
        bits = self.rng.integers(0, 4, size=(self.p.M, self.p.N))
        const = np.array([1 + 1j, -1 + 1j, 1 - 1j, -1 - 1j]) / np.sqrt(2.0)
        return const[bits]

    def simulate(
        self, targets: list[Target], snr_db: float = 20.0
    ) -> tuple[np.ndarray, np.ndarray]:
        S = self.generate_csi_rs()
        m_idx = np.arange(self.p.M).reshape(-1, 1)
        n_idx = np.arange(self.p.N).reshape(1, -1)

        Y = np.zeros((self.p.M, self.p.N), dtype=complex)
        for t in targets:
            FD = 2.0 * t.velocity_mps * self.p.fc * self.p.Ts / C_LIGHT
            Fr = 2.0 * t.range_m * self.p.delta_f / C_LIGHT
            doppler = np.exp(1j * 2 * np.pi * m_idx * FD)
            delay = np.exp(-1j * 2 * np.pi * n_idx * Fr)
            Y += t.amplitude * doppler * delay * S

        sig_pw = np.mean(np.abs(Y) ** 2)
        noi_pw = sig_pw / 10.0 ** (snr_db / 10.0)
        noise = np.sqrt(noi_pw / 2) * (
            self.rng.standard_normal(Y.shape)
            + 1j * self.rng.standard_normal(Y.shape)
        )
        Y_noisy = Y + noise

        H_hat = Y_noisy / S
        return H_hat, S
