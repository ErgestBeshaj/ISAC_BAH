"""2-D MUSIC with spatial smoothing (eq. 56–57)."""
from __future__ import annotations

import numpy as np

from .._base import RadarAlgorithm
from .._signal import find_local_maxima
from .._types import C_LIGHT, RadarOutput, SystemParams


class TwoDMUSIC(RadarAlgorithm):
    name = "2D-MUSIC"

    def __init__(
        self,
        params: SystemParams,
        *,
        M_sub: int | None = None,
        N_sub: int | None = None,
        n_grid_doppler: int = 256,
        n_grid_range: int = 1024,
        r_bounds: tuple[float, float] | None = None,
        v_bounds: tuple[float, float] | None = None,
    ) -> None:
        super().__init__(params, oversample_doppler=1, oversample_range=1)
        self.Mp = M_sub if M_sub else max(2, params.M // 2)
        self.Np = N_sub if N_sub else max(2, params.N // 4)
        self.n_grid_d = n_grid_doppler
        self.n_grid_r = n_grid_range
        self.M0 = n_grid_doppler
        self.N0 = n_grid_range
        # Optional physical-unit search-window restriction. When ``None`` the
        # full unambiguous interval is used.
        self.r_bounds = r_bounds
        self.v_bounds = v_bounds

    def _grid_bounds(self) -> tuple[float, float, float, float]:
        """Map optional (r, v) bounds in physical units to (F_D, F_r) limits."""
        if self.r_bounds is None:
            Fr_min, Fr_max = 0.0, 1.0
        else:
            r_lo, r_hi = self.r_bounds
            Fr_min = 2.0 * r_lo * self.p.delta_f / C_LIGHT
            Fr_max = 2.0 * r_hi * self.p.delta_f / C_LIGHT
        if self.v_bounds is None:
            FD_min, FD_max = -0.5, 0.5
        else:
            v_lo, v_hi = self.v_bounds
            FD_min = 2.0 * v_lo * self.p.fc * self.p.Ts / C_LIGHT
            FD_max = 2.0 * v_hi * self.p.fc * self.p.Ts / C_LIGHT
        return FD_min, FD_max, Fr_min, Fr_max

    def run(self, H_hat: np.ndarray, K_est: int | None = None) -> RadarOutput:
        M, N = H_hat.shape
        K = K_est if K_est is not None else 3
        Mp = min(self.Mp, M - 1)
        Np = min(self.Np, N - 1)
        if Mp * Np <= K:
            raise ValueError(
                f"Subarray ({Mp}×{Np}={Mp*Np}) must be larger than K={K}. "
                f"Reduce M_sub/N_sub or increase H_hat dimensions."
            )

        # Spatial smoothing snapshots (single-frame → rank-1 fix for eq. 56).
        n_snap = (M - Mp + 1) * (N - Np + 1)
        Y = np.empty((Mp * Np, n_snap), dtype=complex)
        col = 0
        for m0 in range(M - Mp + 1):
            for n0 in range(N - Np + 1):
                Y[:, col] = H_hat[m0:m0 + Mp, n0:n0 + Np].flatten(order="F")
                col += 1
        R = (Y @ Y.conj().T) / n_snap

        _, evecs = np.linalg.eigh(R)
        Qn = evecs[:, : Mp * Np - K]

        FD_min, FD_max, Fr_min, Fr_max = self._grid_bounds()
        FD_grid = np.linspace(FD_min, FD_max, self.n_grid_d, endpoint=False)
        Fr_grid = np.linspace(Fr_min, Fr_max, self.n_grid_r, endpoint=False)
        m_v, n_v = np.arange(Mp), np.arange(Np)

        # Steering vector consistent with the snapshot flatten('F').
        Am = np.exp(1j * 2 * np.pi * np.outer(m_v, FD_grid))   # Mp × Ld
        An = np.exp(-1j * 2 * np.pi * np.outer(n_v, Fr_grid))  # Np × Lr

        spectrum = np.zeros((self.n_grid_d, self.n_grid_r))
        for li in range(self.n_grid_d):
            am = Am[:, li]
            T = am[:, None, None] * An[None, :, :]
            a_kron = T.reshape(Mp * Np, self.n_grid_r, order="F")
            proj = Qn.conj().T @ a_kron
            denom = np.sum(np.abs(proj) ** 2, axis=0) + 1e-12
            spectrum[li, :] = 1.0 / denom

        r_ax = Fr_grid * C_LIGHT / (2 * self.p.delta_f)
        v_ax = FD_grid * C_LIGHT / (2 * self.p.fc * self.p.Ts)

        peaks = find_local_maxima(spectrum, K)
        targets = [(r_ax[p], v_ax[l], 1.0 + 0j) for (l, p) in peaks]
        return RadarOutput(spectrum, r_ax, v_ax, targets, self.name)
