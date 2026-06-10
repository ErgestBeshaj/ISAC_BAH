"""MZEM — Modified Zhang Expectation-Maximization (eq. 90–93).

Initialized from the 2-D FFT. Each refinement iteration runs, per target ``k``:

* **E-step** — reconstruct the per-target channel ``H_k^(i)`` from the previous
  estimates and a mixing coefficient ``β_k`` (eq. 91); the paper uses
  ``β_k = 1`` in its simulations.
* **M-step** — maximize ``J_EM_k = (1/MN) |M̃_k^H H_k^(i)|²`` over the
  rectangular shrinking grid of Table 1 (eq. 90, 92); this is the peak of the
  DSFT of ``H_k^(i)``.
* **Amplitude** — ``Â_k^(i)`` from eq. 93 = DSFT at the new estimate.
"""
from __future__ import annotations

import numpy as np

from .._base import F_D_MIN, F_D_MAX, F_R_MIN, F_R_MAX, RadarAlgorithm
from .._signal import (
    dsft,
    dsft_grid,
    find_local_maxima,
    refinement_grid,
    tone,
)
from .._types import RadarOutput, SystemParams


class MZEM(RadarAlgorithm):
    name = "MZEM"

    def __init__(
        self,
        params: SystemParams,
        *,
        oversample_doppler: int = 2,
        oversample_range: int = 2,
        n_refine: int = 5,
        M_tilde: int = 9,
        N_tilde: int = 9,
        beta: float = 1.0,
    ) -> None:
        super().__init__(params, oversample_doppler, oversample_range)
        self.n_refine = n_refine
        self.M_tilde = M_tilde
        self.N_tilde = N_tilde
        self.beta = beta

    def run(self, H_hat: np.ndarray, K_est: int | None = None) -> RadarOutput:
        M, N = H_hat.shape
        m_v = np.arange(M)
        n_v = np.arange(N)
        K = K_est if K_est is not None else 3

        # 2-D FFT initialization.
        S0 = dsft(H_hat, self.M0, self.N0)
        peaks = find_local_maxima(np.abs(S0), K)
        FDs, Frs, As = [], [], []
        for (l, p) in peaks:
            FDs.append(l / self.M0 - 0.5)
            Frs.append(p / self.N0)
            # Use the bare DSFT value (= Â_k at the exact bin) so that
            # H_targets[k] = Â_k · tone() actually models target k's
            # contribution to H̃. The L_D·L_r factor of eq. 25 would
            # over-cancel inside the E-step (eq. 91).
            As.append(complex(S0[l, p]))
        while len(FDs) < K:
            FDs.append(0.0)
            Frs.append(0.0)
            As.append(0.0 + 0j)
        FDs = np.array(FDs, dtype=float)
        Frs = np.array(Frs, dtype=float)
        As = np.array(As, dtype=complex)

        # Per-target contribution matrices Ĥ_k = Â_k · tone(F_Dk, F_rk).
        H_targets = [As[k] * tone(m_v, n_v, FDs[k], Frs[k]) for k in range(K)]

        dD = 1.0 / self.M0
        dR = 1.0 / self.N0
        for i in range(1, self.n_refine + 1):
            for k in range(K):
                # E-step (eq. 91).
                model_sum = sum(H_targets)
                H_k = H_targets[k] + self.beta * (H_hat - model_sum)

                # M-step (eq. 90, 92) — peak of |DSFT(H_k)|² on shrinking grid.
                FD_grid = refinement_grid(FDs[k], F_D_MIN, F_D_MAX, dD, self.M_tilde, i)
                Fr_grid = refinement_grid(Frs[k], F_R_MIN, F_R_MAX, dR, self.N_tilde, i)
                S = dsft_grid(H_k, FD_grid, Fr_grid)
                l, p = np.unravel_index(np.abs(S).argmax(), S.shape)
                FDs[k] = float(FD_grid[l])
                Frs[k] = float(Fr_grid[p])
                As[k] = complex(S[l, p])  # eq. 93

                # Update the k-th model contribution for the next E-step.
                H_targets[k] = As[k] * tone(m_v, n_v, FDs[k], Frs[k])

        rd_map = np.abs(S0) ** 2
        r_ax, v_ax = self.axes()
        targets = [
            (self.fr_to_range(Frs[k]), self.fd_to_velocity(FDs[k]), As[k])
            for k in range(K)
        ]
        return RadarOutput(rd_map, r_ax, v_ax, targets, self.name)
