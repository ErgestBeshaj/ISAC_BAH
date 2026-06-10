"""MZML — Modified Zhang Maximum Likelihood (eq. 59–68).

Same cost function and projection matrix as MAP-ML (eq. 61–63) but the 2-D
maximization (eq. 64) is performed directly over the rectangular shrinking grid
``T_D^(i)(M_0) × T_r^(i)(N_0)`` of Table 1 — no alternating decomposition.
Amplitudes come from eq. 65.
"""
from __future__ import annotations

import numpy as np

from .._base import F_D_MIN, F_D_MAX, F_R_MIN, F_R_MAX, RadarAlgorithm
from .._signal import dsft, find_local_maxima, refinement_grid, steering_vec
from .._types import RadarOutput, SystemParams


class MZML(RadarAlgorithm):
    name = "MZML"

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

    def run(self, H_hat: np.ndarray, K_est: int | None = None) -> RadarOutput:
        M, N = H_hat.shape
        K = K_est if K_est is not None else 3
        h = H_hat.flatten(order="F")

        # Initialization from the 2-D FFT peaks (same as MAP-ML).
        S0 = dsft(H_hat, self.M0, self.N0)
        peaks = find_local_maxima(np.abs(S0), K)
        FDs = np.array([(l / self.M0 - 0.5) for (l, _) in peaks], dtype=float)
        Frs = np.array([(p / self.N0) for (_, p) in peaks], dtype=float)
        if len(FDs) < K:
            FDs = np.r_[FDs, np.zeros(K - len(FDs))]
            Frs = np.r_[Frs, np.zeros(K - len(Frs))]
        steers = [steering_vec(M, N, FDs[k], Frs[k]) for k in range(K)]

        dD = 1.0 / self.M0
        dR = 1.0 / self.N0
        for i in range(1, self.n_refine + 1):
            for k in range(K):
                others = [steers[j] for j in range(K) if j != k]
                M_others = np.column_stack(others) if others else None

                FD_grid = refinement_grid(FDs[k], F_D_MIN, F_D_MAX, dD, self.M_tilde, i)
                Fr_grid = refinement_grid(Frs[k], F_R_MIN, F_R_MAX, dR, self.N_tilde, i)

                best_J = -np.inf
                best_FD, best_Fr = FDs[k], Frs[k]
                for FD in FD_grid:
                    for Fr in Fr_grid:
                        m_trial = steering_vec(M, N, FD, Fr)
                        if M_others is None:
                            M_full = m_trial.reshape(-1, 1)
                        else:
                            M_full = np.column_stack([M_others, m_trial])
                        G = M_full.conj().T @ M_full
                        b = M_full.conj().T @ h
                        try:
                            x = np.linalg.solve(G, b)
                        except np.linalg.LinAlgError:
                            x = np.linalg.lstsq(G, b, rcond=None)[0]
                        J = float(np.real(b.conj() @ x))
                        if J > best_J:
                            best_J, best_FD, best_Fr = J, float(FD), float(Fr)
                FDs[k], Frs[k] = best_FD, best_Fr
                steers[k] = steering_vec(M, N, FDs[k], Frs[k])

        # Eq. 65 — joint LS amplitude.
        Msteer = np.column_stack(steers)
        A_vec, *_ = np.linalg.lstsq(Msteer, h, rcond=None)

        rd_map = np.abs(S0) ** 2
        r_ax, v_ax = self.axes()
        targets = [
            (self.fr_to_range(Frs[k]), self.fd_to_velocity(FDs[k]), complex(A_vec[k]))
            for k in range(K)
        ]
        return RadarOutput(rd_map, r_ax, v_ax, targets, self.name)
