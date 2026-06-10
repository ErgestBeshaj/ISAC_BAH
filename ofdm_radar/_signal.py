"""Signal-processing primitives shared by all algorithms."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter


def dsft(H: np.ndarray, M0: int, N0: int) -> np.ndarray:
    """Discrete symplectic Fourier transform on the (M0 x N0) oversampled grid.

        S[l,p] = (1/MN) Σ_m Σ_n H[m,n] e^{-j2π m FD[l]} e^{+j2π n Fr[p]}

    with ``FD[l] = l/M0 - 1/2`` and ``Fr[p] = p/N0``.
    """
    M, N = H.shape
    X = np.fft.fft(H, n=M0, axis=0)
    X = np.fft.fftshift(X, axes=0)
    X = np.fft.ifft(X, n=N0, axis=1) * N0
    return X / (M * N)


def dsft_at(H: np.ndarray, FD: float, Fr: float) -> complex:
    """Off-grid DSFT evaluation (eq. 19) at a single frequency pair."""
    M, N = H.shape
    m_v = np.arange(M)
    n_v = np.arange(N)
    am = np.exp(-1j * 2 * np.pi * m_v * FD)
    an = np.exp(1j * 2 * np.pi * n_v * Fr)
    return (am @ H @ an) / (M * N)


def dsft_grid(
    H: np.ndarray, FD_grid: np.ndarray, Fr_grid: np.ndarray
) -> np.ndarray:
    """Off-grid DSFT (eq. 19) on a rectangular trial grid.

    Returns ``S[l,p]`` for every ``(FD_grid[l], Fr_grid[p])``.
    """
    M, N = H.shape
    m_v = np.arange(M)
    n_v = np.arange(N)
    A = np.exp(-1j * 2 * np.pi * np.outer(FD_grid, m_v))   # (Ld, M)
    B = np.exp(1j * 2 * np.pi * np.outer(n_v, Fr_grid))    # (N, Lr)
    return (A @ H @ B) / (M * N)


def weighted_dsft_at(
    H: np.ndarray, k1: int, k2: int, FD: float, Fr: float
) -> complex:
    """``Ỹ_{k1,k2}(FD, Fr)`` (eq. 41, 52) — DSFT of m^k1 n^k2 H[m,n]."""
    M, N = H.shape
    m_v = np.arange(M)
    n_v = np.arange(N)
    am = (m_v ** k1) * np.exp(-1j * 2 * np.pi * m_v * FD)
    an = (n_v ** k2) * np.exp(1j * 2 * np.pi * n_v * Fr)
    return (am @ H @ an) / (M * N)


def refinement_grid(
    F_hat: float,
    F_min: float,
    F_max: float,
    delta_X: float,
    M_tilde: int,
    i: int,
) -> np.ndarray:
    """Table 1 shrinking rectangular grid (eq. 33–35).

    Returns ``M_tilde`` trial values centered (or edge-anchored) on ``F_hat``
    with step ``delta_X / i``. ``delta_X = 1/M_0`` or ``1/N_0`` for the two axes.
    """
    Q0 = M_tilde - 1
    z = np.arange(M_tilde, dtype=float)
    step = delta_X / i
    if F_hat < F_min + delta_X:
        return F_min + (z / Q0) * step
    if F_hat > F_max - delta_X:
        return F_max + ((z / Q0) - 1.0) * step
    return F_hat + ((z / Q0) - 0.5) * step


def find_local_maxima(
    rd_map: np.ndarray, K: int, neighborhood: int = 5
) -> list[tuple[int, int]]:
    """Return list of (i, j) coordinates sorted by descending peak value."""
    mask = rd_map == maximum_filter(rd_map, size=neighborhood)
    coords = np.argwhere(mask)
    vals = rd_map[mask]
    order = np.argsort(vals)[::-1][:K]
    return [(int(coords[o][0]), int(coords[o][1])) for o in order]


def tone(m_v: np.ndarray, n_v: np.ndarray, FD: float, Fr: float) -> np.ndarray:
    """Rank-1 single-target steering matrix (without amplitude).

        T[m,n] = exp(+j2π m FD) · exp(-j2π n Fr)
    """
    return np.outer(
        np.exp(1j * 2 * np.pi * m_v * FD),
        np.exp(-1j * 2 * np.pi * n_v * Fr),
    )


def steering_vec(M: int, N: int, FD: float, Fr: float) -> np.ndarray:
    """Column-major flattened M̃_k steering vector (matches order='F').

        vec[m + M*n] = exp(+j2π m FD) · exp(-j2π n Fr)
    """
    return tone(np.arange(M), np.arange(N), FD, Fr).flatten(order="F")


def reconstruction_map(
    targets_norm_with_A: list[tuple[float, float, complex]],
    M: int,
    N: int,
    M0: int,
    N0: int,
) -> np.ndarray:
    """``|DSFT(Σ_k Â_k · tone(F_Dk, F_rk))|²`` — the algorithm's reconstructed scene.

    Each peak is a sinc-like main lobe (DSFT of a finite tone) whose height
    scales with ``|Â_k|`` and whose position is the algorithm's estimate.
    Spurious detections show up as bright peaks at wrong locations; missed
    targets simply leave a dark hole at the true position.
    """
    m_v = np.arange(M)
    n_v = np.arange(N)
    H_model = np.zeros((M, N), dtype=complex)
    for (FD, Fr, A) in targets_norm_with_A:
        H_model += A * tone(m_v, n_v, FD, Fr)
    return np.abs(dsft(H_model, M0, N0)) ** 2


def ls_residual_map(
    H_hat: np.ndarray,
    targets_norm: list[tuple[float, float]],
    M0: int,
    N0: int,
) -> np.ndarray:
    """``|DSFT(H_hat − Σ_k Â_k tone_k)|²`` with ``Â_k`` from joint LS.

    Given the algorithm's detected normalized frequencies ``(F_D, F_r)``, fit
    target amplitudes by joint least-squares against ``H_hat`` and return the
    range-Doppler periodogram of the residual. Makes 2D-FFT / cancellation /
    ML algorithms visually comparable: a good fit leaves only noise behind.
    """
    M, N = H_hat.shape
    if not targets_norm:
        return np.abs(dsft(H_hat, M0, N0)) ** 2

    m_v = np.arange(M)
    n_v = np.arange(N)
    h = H_hat.flatten(order="F")
    cols = [steering_vec(M, N, FD, Fr) for (FD, Fr) in targets_norm]
    Mat = np.column_stack(cols)
    A_LS, *_ = np.linalg.lstsq(Mat, h, rcond=None)

    H_res = H_hat.copy()
    for (FD, Fr), A in zip(targets_norm, A_LS):
        H_res -= A * tone(m_v, n_v, FD, Fr)
    return np.abs(dsft(H_res, M0, N0)) ** 2


def leave_one_out_residual(
    H_hat: np.ndarray,
    targets_norm: list[list],
    k: int,
    m_v: np.ndarray,
    n_v: np.ndarray,
) -> np.ndarray:
    """H_hat with every target except the k-th cancelled out."""
    H_res = H_hat.copy()
    for j, (FDj, Frj, Aj) in enumerate(targets_norm):
        if j == k:
            continue
        H_res -= Aj * tone(m_v, n_v, FDj, Frj)
    return H_res
