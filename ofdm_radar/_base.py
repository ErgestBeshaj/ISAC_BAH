"""Algorithm base classes."""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from ._signal import (
    dsft,
    dsft_grid,
    leave_one_out_residual,
    refinement_grid,
    tone,
)
from ._types import C_LIGHT, RadarOutput, SystemParams


# Domain bounds of the normalized frequencies (paper §II, after eq. 17).
F_D_MIN, F_D_MAX = -0.5, 0.5
F_R_MIN, F_R_MAX = 0.0, 1.0


class RadarAlgorithm(ABC):
    """Common API. Children implement run()."""

    name: str = "base"

    def __init__(
        self,
        params: SystemParams,
        oversample_doppler: int = 2,
        oversample_range: int = 2,
    ) -> None:
        self.p = params
        self.LD = oversample_doppler
        self.Lr = oversample_range
        self.M0 = self.LD * params.M
        self.N0 = self.Lr * params.N

    def fr_to_range(self, Fr: float) -> float:
        return Fr * C_LIGHT / (2.0 * self.p.delta_f)

    def fd_to_velocity(self, FD: float) -> float:
        return FD * C_LIGHT / (2.0 * self.p.fc * self.p.Ts)

    def axes(self) -> tuple[np.ndarray, np.ndarray]:
        Fr = np.arange(self.N0) / self.N0
        FD = np.arange(self.M0) / self.M0 - 0.5
        return self.fr_to_range(Fr), self.fd_to_velocity(FD)

    @abstractmethod
    def run(self, H_hat: np.ndarray, K_est: int | None = None) -> RadarOutput:
        ...

    # -----------------------------------------------------------------
    # Shared refinement: eq. 30–36, Table 1.
    # -----------------------------------------------------------------
    def shrinking_refine(
        self,
        H_hat: np.ndarray,
        targets_norm: list[list],
        n_refine: int,
        M_tilde: int = 11,
        N_tilde: int = 11,
    ) -> list[list]:
        """CLEAN-style refinement (eq. 30–36).

        For each refinement iteration ``i = 1..n_refine`` and each target ``k``:
          - Build the leave-one-out residual using the latest estimates of the
            other targets (eq. 32).
          - Search the shrinking rectangular grid centered on the previous
            estimate (eq. 33–36, Table 1).
          - Update ``(F_Dk, F_rk, A_k)``.
        """
        if not targets_norm:
            return targets_norm

        M, N = H_hat.shape
        m_v, n_v = np.arange(M), np.arange(N)
        dD = 1.0 / self.M0
        dR = 1.0 / self.N0

        for i in range(1, n_refine + 1):
            for k in range(len(targets_norm)):
                FD_prev, Fr_prev, _ = targets_norm[k]
                H_res = leave_one_out_residual(H_hat, targets_norm, k, m_v, n_v)

                FD_grid = refinement_grid(FD_prev, F_D_MIN, F_D_MAX, dD, M_tilde, i)
                Fr_grid = refinement_grid(Fr_prev, F_R_MIN, F_R_MAX, dR, N_tilde, i)
                S = dsft_grid(H_res, FD_grid, Fr_grid)

                l, p = np.unravel_index(np.abs(S).argmax(), S.shape)
                targets_norm[k] = [
                    float(FD_grid[l]),
                    float(Fr_grid[p]),
                    complex(S[l, p]),
                ]
        return targets_norm


class _SerialCanceller(RadarAlgorithm):
    """Detect → cancel → refine scaffold shared by CLEAN, CSFDEC, MWL.

    Subclasses implement :meth:`_detect_and_estimate(H)` returning
    ``(FD, Fr, A)`` for the strongest residual target. The base class drives:

      1. Iterative detect-and-cancel up to ``max_targets`` (or threshold).
      2. ``n_refine`` refinement passes using the shrinking grid (eq. 30–36).
    """

    def __init__(
        self,
        params: SystemParams,
        *,
        oversample_doppler: int = 2,
        oversample_range: int = 2,
        max_targets: int = 10,
        threshold_ratio: float = 0.05,
        n_refine: int = 3,
        M_tilde: int = 11,
        N_tilde: int = 11,
    ) -> None:
        super().__init__(params, oversample_doppler, oversample_range)
        self.max_targets = max_targets
        self.threshold_ratio = threshold_ratio
        self.n_refine = n_refine
        self.M_tilde = M_tilde
        self.N_tilde = N_tilde

    @abstractmethod
    def _detect_and_estimate(self, H: np.ndarray) -> tuple[float, float, complex]:
        """Return (FD, Fr, A) of the strongest target in the residual matrix."""

    def run(self, H_hat: np.ndarray, K_est: int | None = None) -> RadarOutput:
        M, N = H_hat.shape
        m_v, n_v = np.arange(M), np.arange(N)
        H = H_hat.copy()

        # Absolute threshold T_CLEAN / T_MWL on |Â_k|, scaled to the data.
        # Initial reference: max DSFT magnitude of H_hat itself.
        threshold = self.threshold_ratio * np.abs(dsft(H_hat, self.M0, self.N0)).max()
        K_max = K_est if K_est is not None else self.max_targets

        targets_norm: list[list] = []
        for _ in range(K_max):
            FD, Fr, A = self._detect_and_estimate(H)
            if abs(A) < threshold:
                break
            H = H - A * tone(m_v, n_v, FD, Fr)
            targets_norm.append([FD, Fr, A])

        targets_norm = self.shrinking_refine(
            H_hat, targets_norm, self.n_refine, self.M_tilde, self.N_tilde
        )

        rd_map = np.abs(dsft(H_hat, self.M0, self.N0)) ** 2
        r_ax, v_ax = self.axes()
        targets = [
            (self.fr_to_range(Fr), self.fd_to_velocity(FD), A)
            for FD, Fr, A in targets_norm
        ]
        return RadarOutput(rd_map, r_ax, v_ax, targets, self.name)
