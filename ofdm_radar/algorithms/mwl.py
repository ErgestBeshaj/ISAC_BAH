"""MWL — modified Wax–Leshem (eq. 74–88).

Four sequential 1-D maximizations per target:
  1. Coarse Doppler from the autocorrelation cost ``a^H R a`` (eq. 74).
  2. Coarse delay from ``|a^H(-F_r) v̂_k|²`` (eq. 76–78).
  3. Fine Doppler from ``|a^H(F_D) B̂(F̂_rk)|²`` (eq. 79–81).
  4. Amplitude from ``Â = ||a||^{-2} a^H(F̂_Dk) B̂(F̂_rk)`` (eq. 82).

Cancellation + leakage-compensated refinement use the shared serial-canceller
scaffold with the shrinking grid of Table 1.
"""
from __future__ import annotations

import numpy as np

from .._base import _SerialCanceller


class MWL(_SerialCanceller):
    name = "MWL"

    def _detect_and_estimate(self, H: np.ndarray) -> tuple[float, float, complex]:
        M, N = H.shape
        m_v = np.arange(M)
        n_v = np.arange(N)

        # ---- 1) Coarse Doppler from autocorrelation (eq. 74) ----
        R = (H @ H.conj().T) / N                                  # M × M
        FD_grid = np.linspace(-0.5, 0.5, self.M0, endpoint=False)
        A_steer = np.exp(1j * 2 * np.pi * np.outer(m_v, FD_grid)) # M × M0
        # vals[i] = a^H(F_D[i]) R a(F_D[i])
        vals = np.einsum("mi,mn,ni->i", A_steer.conj(), R, A_steer).real
        FD_coarse = float(FD_grid[vals.argmax()])

        # ---- 2) Coarse delay from v̂_k peak (eq. 76–78) ----
        # v̂_k[n] = (1/M) Σ_m H_{m,n} exp(-j2π m F_D)
        a_d = np.exp(1j * 2 * np.pi * m_v * FD_coarse)
        v = (a_d.conj() @ H) / M                                  # N-vector
        # a^H(-F_r[p]) v = Σ_n v[n] exp(+j2π n F_r[p])  →  use ifft (no 1/N0)
        V = np.fft.ifft(v, n=self.N0) * self.N0
        p_hat = int(np.abs(V).argmax())
        Fr_hat = p_hat / self.N0

        # ---- 3) Fine Doppler from B̂(F̂_rk) (eq. 79–81) ----
        # B̂_m = (1/N) Σ_n H_{m,n} exp(+j2π n F̂_rk)  (Ĉ = N, eq. 81)
        b_r = np.exp(1j * 2 * np.pi * n_v * Fr_hat)
        B_hat = (H @ b_r) / N                                     # M-vector
        # |a^H(F_D[l]) B̂|² over an M0-bin oversampled DFT.
        W = np.fft.fft(B_hat, n=self.M0)
        W = np.fft.fftshift(W)                                    # bins ↔ F_D[l] = l/M0 - 1/2
        l_hat = int(np.abs(W).argmax())
        FD_hat = l_hat / self.M0 - 0.5

        # ---- 4) Amplitude from eq. 82 ----
        # Â = (1/M) Σ_m B̂_m exp(-j2π m F̂_Dk) = (1/MN) Σ_m,n H_{m,n} e^{-j2πmF_D} e^{+j2πnF_r}
        a_d_hat = np.exp(-1j * 2 * np.pi * m_v * FD_hat)
        A = complex((a_d_hat @ B_hat) / M)
        return FD_hat, Fr_hat, A
