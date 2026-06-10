"""MAP-ML — Modified Alternating Projection Maximum Likelihood (eq. 61–72).

The cost function (eq. 61) is ``J_k = H̃^H P_k H̃`` where ``P_k`` is the
orthogonal projection onto the span of the ``K̂`` steering vectors with the
``k``-th one replaced by the trial value ``(F̃_Dk, F̃_rk)``. MAP-ML decouples
the 2-D maximization into two 1-D searches (eq. 69–70) over the shrinking
rectangular grid of Table 1 (eq. 33–36). Amplitudes from eq. 65.
"""
from __future__ import annotations

import numpy as np

from .._base import F_D_MIN, F_D_MAX, F_R_MIN, F_R_MAX, RadarAlgorithm
from .._signal import dsft, find_local_maxima, refinement_grid, steering_vec
from .._types import RadarOutput, SystemParams


class MAPML(RadarAlgorithm):
    name = "MAP-ML"

    def __init__(
        self,
        params: SystemParams,
        *,
        oversample_doppler: int = 2,
        oversample_range: int = 2,
        n_refine: int = 5,
        M_tilde: int = 9,
        N_tilde: int = 9,
    ) -> None:
        super().__init__(params, oversample_doppler, oversample_range)
        self.n_refine = n_refine
        self.M_tilde = M_tilde
        self.N_tilde = N_tilde

    @staticmethod
    def _J_k(M_others: np.ndarray | None, m_trial: np.ndarray, h: np.ndarray) -> float:
        """``J_k = ||P_k h||²`` with P_k projecting onto span([M_others | m_trial])."""
        if M_others is None or M_others.shape[1] == 0:
            M_full = m_trial.reshape(-1, 1)
        else:
            M_full = np.column_stack([M_others, m_trial])
        G = M_full.conj().T @ M_full
        b = M_full.conj().T @ h
        try:
            x = np.linalg.solve(G, b)
        except np.linalg.LinAlgError:
            x = np.linalg.lstsq(G, b, rcond=None)[0]
        return float(np.real(b.conj() @ x))

    def _initialize(self, H_hat: np.ndarray, K: int) -> tuple[np.ndarray, np.ndarray]:
        S0 = dsft(H_hat, self.M0, self.N0)
        peaks = find_local_maxima(np.abs(S0), K)
        FDs = np.array([(l / self.M0 - 0.5) for (l, _) in peaks], dtype=float)
        Frs = np.array([(p / self.N0) for (_, p) in peaks], dtype=float)
        if len(FDs) < K:
            FDs = np.r_[FDs, np.zeros(K - len(FDs))]
            Frs = np.r_[Frs, np.zeros(K - len(Frs))]
        return FDs, Frs

    def run(self, H_hat: np.ndarray, K_est: int | None = None) -> RadarOutput:
        M, N = H_hat.shape
        K = K_est if K_est is not None else 3
        h = H_hat.flatten(order="F")

        FDs, Frs = self._initialize(H_hat, K)
        steers = [steering_vec(M, N, FDs[k], Frs[k]) for k in range(K)]

        dD = 1.0 / self.M0
        dR = 1.0 / self.N0
        for i in range(1, self.n_refine + 1):
            for k in range(K):
                others = [steers[j] for j in range(K) if j != k]
                M_others = np.column_stack(others) if others else None

                # Eq. 69 — fix Doppler, search range over the shrinking grid.
                Fr_grid = refinement_grid(Frs[k], F_R_MIN, F_R_MAX, dR, self.N_tilde, i)
                best_J, best_Fr = -np.inf, Frs[k]
                for Fr in Fr_grid:
                    m_trial = steering_vec(M, N, FDs[k], Fr)
                    J = self._J_k(M_others, m_trial, h)
                    if J > best_J:
                        best_J, best_Fr = J, float(Fr)
                Frs[k] = best_Fr

                # Eq. 70 — fix updated range, search Doppler.
                FD_grid = refinement_grid(FDs[k], F_D_MIN, F_D_MAX, dD, self.M_tilde, i)
                best_J, best_FD = -np.inf, FDs[k]
                for FD in FD_grid:
                    m_trial = steering_vec(M, N, FD, Frs[k])
                    J = self._J_k(M_others, m_trial, h)
                    if J > best_J:
                        best_J, best_FD = J, float(FD)
                FDs[k] = best_FD

                steers[k] = steering_vec(M, N, FDs[k], Frs[k])

        # Eq. 65 — joint LS amplitude estimation.
        Msteer = np.column_stack(steers)
        A_vec, *_ = np.linalg.lstsq(Msteer, h, rcond=None)

        rd_map = np.abs(dsft(H_hat, self.M0, self.N0)) ** 2
        r_ax, v_ax = self.axes()
        targets = [
            (self.fr_to_range(Frs[k]), self.fd_to_velocity(FDs[k]), complex(A_vec[k]))
            for k in range(K)
        ]
        return RadarOutput(rd_map, r_ax, v_ax, targets, self.name)
