"""
Sionna 5G CSI-RS Radar Simulator
================================
Time-domain OFDM radar where the sounding signal is a 3GPP-compliant
NR CSI-RS resource (TS 38.211 §7.4.1.5).  The pipeline is:

    build resource grid (CSI-RS REs at standard locations)
        -> Sionna OFDMModulator      (time-domain IQ with CP)
        -> deterministic delay-Doppler channel
        -> AWGN
        -> Sionna OFDMDemodulator    (drop CP, FFT)
        -> signal-stripping at CSI-RS REs
        -> H_hat (M x N) compatible with the algorithms in the ofdm_radar package

What is implemented vs. spec
----------------------------
- TS 38.211 §5.2.1     length-31 Gold sequence
- TS 38.211 §7.4.1.5.2 CSI-RS QPSK sequence with c_init from (n_slot, l, n_ID)
- TS 38.211 Table 7.4.1.5.3-1 RE mapping for rows 1, 2, 3, 4
   row 1 : P=1, density=3, no CDM        <- recommended for radar
   row 2 : P=1, density={1, 0.5}, no CDM
   row 3 : P=2, density={1, 0.5}, FD-CDM2
   row 4 : P=4, density=1,        FD-CDM2
- 5G NR numerology (μ ∈ {0..3}), normal CP (uniform CP length approximation)

Multi-port note
---------------
For radar processing the existing algorithms in the ofdm_radar package are built around
a single complex channel coefficient per (symbol, subcarrier).  Multi-port
CSI-RS transmits orthogonal cover codes across ports; for radar use we
transmit only port 0 by convention (the OCC for port 0 is all-ones, so this
is electromagnetically equivalent to a single-port CSI-RS that follows the
row-3/row-4 frequency pattern).  Set n_ports=1 (rows 1 or 2) for the
clean, fully spec-compliant case.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple, Optional

import numpy as np

from ofdm_radar import C_LIGHT, SystemParams, Target


# ============================================================
#  5G NR numerology  (TS 38.211 §4.2)
# ============================================================
@dataclass
class Numerology:
    """5G NR numerology + frame layout."""
    mu: int = 1                   # 0..3 (FR1: 0,1; FR2: 2,3)
    n_RB: int = 51                # number of allocated RBs (≤ 273 for FR1)
    fft_size: int = 1024          # OFDM FFT size (power of 2)
    fc: float = 3.5e9             # carrier frequency [Hz]
    cp_len: Optional[int] = None  # uniform CP length (samples). Default ≈ 7% of FFT.

    @property
    def scs(self) -> float:
        return 15e3 * (2 ** self.mu)
    @property
    def fs(self) -> float:
        return self.fft_size * self.scs
    @property
    def n_subc_used(self) -> int:
        return 12 * self.n_RB
    @property
    def n_symb_slot(self) -> int:
        return 14
    @property
    def slot_duration(self) -> float:
        n = self.cp_len if self.cp_len is not None else self._default_cp()
        return self.n_symb_slot * (self.fft_size + n) / self.fs
    @property
    def cp(self) -> int:
        return self.cp_len if self.cp_len is not None else self._default_cp()
    def _default_cp(self) -> int:
        # Normal CP ≈ 144/2048 of FFT size (rounded), uniform across symbols.
        # This is an approximation: real 5G has a longer CP on the first symbol
        # of each half-subframe.  For radar processing the exact CP shape does
        # not matter as long as |τ_max| < CP duration.
        return int(round(144 * self.fft_size / 2048))

    def k_offset(self) -> int:
        """Centered placement of n_subc_used in fft_size, DC at fft_size//2."""
        return (self.fft_size - self.n_subc_used) // 2

    def summary(self) -> str:
        return (f"NR μ={self.mu}  SCS={self.scs/1e3:.0f} kHz  "
                f"N_RB={self.n_RB}  N_FFT={self.fft_size}  "
                f"fs={self.fs/1e6:.2f} MHz  CP={self.cp}\n"
                f"   slot dur={self.slot_duration*1e6:.2f} μs  "
                f"BW_used={self.n_subc_used*self.scs/1e6:.2f} MHz")


# ============================================================
#  CSI-RS configuration  (TS 38.331 CSI-RS-Resource ⇄ TS 38.211 §7.4.1.5)
# ============================================================
@dataclass
class CSIRSConfig:
    """5G NR CSI-RS resource configuration.

    Periodicity follows TS 38.331 CSI-ResourcePeriodicityAndOffset:
    a CSI-RS instance is transmitted in slot n iff
        (n - offset_slots) % period_slots == 0  and  n >= offset_slots.
    """
    row: int = 1
    n_ports: int = 1
    density: float = 3.0
    k_bar: int = 0                # subcarrier offset within RB (depends on row)
    l_bar: int = 6                # OFDM symbol within slot (0..13)
    period_slots: int = 1
    offset_slots: int = 0
    n_ID: int = 0                 # CSI-RS-ScramblingID (0..1023)
    cdm_type: str = "noCDM"       # 'noCDM' or 'fd-CDM2'

    def validate(self) -> None:
        if self.row == 1:
            assert self.n_ports == 1 and self.density == 3.0
            assert self.cdm_type == "noCDM"
            assert 0 <= self.k_bar <= 3, "row 1: k_bar ∈ {0,1,2,3}"
        elif self.row == 2:
            assert self.n_ports == 1 and self.density in (0.5, 1.0)
            assert self.cdm_type == "noCDM"
            assert 0 <= self.k_bar <= 11
        elif self.row == 3:
            assert self.n_ports == 2 and self.density in (0.5, 1.0)
            assert self.cdm_type == "fd-CDM2"
            assert 0 <= self.k_bar <= 10 and self.k_bar % 1 == 0  # any of 0..10
        elif self.row == 4:
            assert self.n_ports == 4 and self.density == 1.0
            assert self.cdm_type == "fd-CDM2"
            assert 0 <= self.k_bar <= 8
        else:
            raise NotImplementedError(
                f"Row {self.row} is not implemented. "
                f"Supported rows: 1, 2, 3, 4. See TS 38.211 Table 7.4.1.5.3-1.")
        assert 0 <= self.l_bar <= 13
        assert 0 <= self.n_ID <= 1023
        assert self.period_slots >= 1
        assert 0 <= self.offset_slots < self.period_slots

    def is_active_in_slot(self, n_slot: int) -> bool:
        return (n_slot >= self.offset_slots and
                (n_slot - self.offset_slots) % self.period_slots == 0)

    def seq_length_per_slot(self, n_RB: int) -> int:
        """Number of CSI-RS sequence elements r(m) per active slot."""
        if self.row == 1:                              # ρ=3
            return 3 * n_RB
        if self.density == 0.5:                        # ρ=0.5: every other RB
            return (n_RB + 1) // 2
        return n_RB                                    # ρ=1


# ============================================================
#  Gold sequence  (TS 38.211 §5.2.1)
# ============================================================
def gold_sequence(c_init: int, length: int) -> np.ndarray:
    """Length-31 Gold sequence c(n), n=0..length-1, uint8 array of {0,1}."""
    Nc = 1600
    n_total = length + Nc
    x1 = np.zeros(n_total + 31, dtype=np.uint8)
    x2 = np.zeros(n_total + 31, dtype=np.uint8)
    x1[0] = 1
    init = int(c_init) & ((1 << 31) - 1)
    for i in range(31):
        x2[i] = (init >> i) & 1
    for n in range(n_total):
        x1[n + 31] = (x1[n + 3] + x1[n]) & 1
        x2[n + 31] = (x2[n + 3] + x2[n + 2] + x2[n + 1] + x2[n]) & 1
    return (x1[Nc:Nc + length] + x2[Nc:Nc + length]) & 1


def csirs_sequence(n_slot: int, l: int, n_ID: int, length: int,
                   N_symb_slot: int = 14) -> np.ndarray:
    """
    Length-`length` complex CSI-RS sequence r_{l, n_s, μ}(m), TS 38.211 §7.4.1.5.2:
        c_init = (2^10 (Nsymb_slot n_slot + l + 1)(2 n_ID + 1) + 2 n_ID) mod 2^31
        r(m)   = (1-2c(2m))/√2 + j (1-2c(2m+1))/√2
    """
    c_init = ((1 << 10) * (N_symb_slot * n_slot + l + 1) * (2 * n_ID + 1)
              + 2 * n_ID) & ((1 << 31) - 1)
    c = gold_sequence(c_init, 2 * length).astype(np.float32)
    r = ((1.0 - 2.0 * c[0::2]) + 1j * (1.0 - 2.0 * c[1::2])) / np.sqrt(2.0)
    return r.astype(np.complex64)


# ============================================================
#  CSI-RS RE mapping  (TS 38.211 Table 7.4.1.5.3-1, rows 1..4)
# ============================================================
def csirs_re_locations(cfg: CSIRSConfig, n_RB: int
                       ) -> List[Tuple[int, int, int, int, complex]]:
    """
    For one CSI-RS-bearing slot, return tuples
        (port_index, k_active, l_in_slot, m_seq_index, w_factor)
    where
        port_index : 0 .. n_ports-1
        k_active   : subcarrier index in 0 .. 12*n_RB-1   (within allocated BW)
        l_in_slot  : OFDM symbol index 0..13
        m_seq_index: index into r(m) returned by csirs_sequence()
        w_factor   : OCC code (no-CDM=1; FD-CDM2=±1 along k')
    """
    cfg.validate()
    out: List[Tuple[int, int, int, int, complex]] = []
    L = cfg.l_bar

    if cfg.row == 1:
        # 1 port, ρ=3, no CDM. Δk_within_RB = {0, 4, 8} → uniform 4-subcarrier comb.
        for nrb in range(n_RB):
            for j, dk in enumerate((0, 4, 8)):
                k = 12 * nrb + cfg.k_bar + dk
                m = 3 * nrb + j
                out.append((0, k, L, m, 1.0 + 0j))

    elif cfg.row == 2:
        rbs = list(range(n_RB)) if cfg.density == 1.0 else list(range(0, n_RB, 2))
        for j, nrb in enumerate(rbs):
            k = 12 * nrb + cfg.k_bar
            out.append((0, k, L, j, 1.0 + 0j))

    elif cfg.row == 3:
        # 2 ports, FD-CDM2 over (k_bar, k_bar+1).
        # OCC: port-0 = (+1,+1), port-1 = (+1,-1) along k' ∈ {0,1}.
        rbs = list(range(n_RB)) if cfg.density == 1.0 else list(range(0, n_RB, 2))
        wf = {0: (1, 1), 1: (1, -1)}
        for j, nrb in enumerate(rbs):
            for kp in (0, 1):
                k = 12 * nrb + cfg.k_bar + kp
                for p in range(2):
                    out.append((p, k, L, j, complex(wf[p][kp])))

    elif cfg.row == 4:
        # 4 ports, ρ=1, FD-CDM2.  Two CDM groups per RB at (k_bar, k_bar+1)
        # and (k_bar+2, k_bar+3). Ports 0,1 share the first group; 2,3 share the second.
        wf = (1, 1)
        wf_alt = (1, -1)
        groups = {0: (0, wf), 1: (0, wf_alt), 2: (2, wf), 3: (2, wf_alt)}
        for nrb in range(n_RB):
            for p in range(4):
                kbase, w_kp = groups[p]
                for kp in (0, 1):
                    k = 12 * nrb + cfg.k_bar + kbase + kp
                    out.append((p, k, L, nrb, complex(w_kp[kp])))

    return out


# ============================================================
#  Sionna OFDM modulator / demodulator wrappers
# ============================================================
def _make_ofdm_modulator(cp_len: int):
    """Return a callable (numpy array in -> numpy array out) for OFDM modulation."""
    import tensorflow as tf
    from sionna.phy.ofdm import OFDMModulator
    mod = OFDMModulator(cyclic_prefix_length=cp_len)

    def modulate(grid: np.ndarray) -> np.ndarray:
        # grid: (n_symbols, fft_size) freq-domain (centered: bin 0 = -fs/2)
        # Sionna's OFDMModulator does ifft and prepends CP per symbol.
        # It expects input ordered with DC at index fft_size//2 (i.e., shifted),
        # and applies internal ifftshift.  Verify shape conventions at runtime.
        x = tf.constant(np.fft.ifftshift(grid, axes=-1)[None, ...],
                        dtype=tf.complex64)
        y = mod(x).numpy()[0]
        return y.astype(np.complex64)

    return modulate


def _make_ofdm_demodulator(fft_size: int, cp_len: int):
    """Return a callable (numpy time samples -> numpy (n_symbols, fft_size) grid)."""
    import tensorflow as tf
    from sionna.phy.ofdm import OFDMDemodulator
    demod = OFDMDemodulator(fft_size=fft_size,
                            l_min=0,
                            cyclic_prefix_length=cp_len)

    def demodulate(x_t: np.ndarray) -> np.ndarray:
        x = tf.constant(x_t[None, ...], dtype=tf.complex64)
        y = demod(x).numpy()[0]                                # (n_symbols, fft_size)
        return np.fft.fftshift(y, axes=-1).astype(np.complex64)

    return demodulate


# ============================================================
#  Time-domain delay/Doppler channel
# ============================================================
def apply_targets_time_domain(x_t: np.ndarray,
                              targets: List[Target],
                              fs: float,
                              fc: float) -> np.ndarray:
    """
    Apply Σ_k α_k · x(t - τ_k) · exp(j 2π f_d,k t) in the time domain.

    τ_k     = 2 R_k / c        (round-trip delay)
    f_d,k   = 2 v_k f_c / c    (radar Doppler, positive = approaching)

    Fractional delays implemented via FFT phase ramp (no aliasing as long as
    |τ_max| < CP duration; consistent with OFDM radar assumptions).
    """
    N = len(x_t)
    if N == 0:
        return x_t
    t = np.arange(N) / fs
    f = np.fft.fftfreq(N, d=1.0 / fs)
    X = np.fft.fft(x_t)
    y = np.zeros(N, dtype=np.complex64)
    for tgt in targets:
        tau = 2.0 * tgt.range_m / C_LIGHT
        fd = 2.0 * tgt.velocity_mps * fc / C_LIGHT
        x_delayed = np.fft.ifft(X * np.exp(-1j * 2 * np.pi * f * tau))
        y += (tgt.amplitude * x_delayed *
              np.exp(1j * 2 * np.pi * fd * t)).astype(np.complex64)
    return y


# ============================================================
#  Top-level simulator
# ============================================================
class Sionna5GRadarSimulator:
    """
    End-to-end CSI-RS-based OFDM radar simulator.

    Build → modulate → channel → demod → strip → H_hat (M, N) compatible
    with TwoDFFT, CLEAN, CSFDEC, ... in the ofdm_radar package.

    Notes
    -----
    * For radar processing the existing algorithms expect a *uniform* comb of
      CSI-RS subcarriers in frequency and a *uniform* spacing in time.  Rows
      1 (4-subc comb) and 2 (12- or 24-subc comb) satisfy this directly.
      Rows 3 and 4 produce non-uniform combs (CSI-RS REs are paired) — those
      are still simulated correctly, but the H_hat returned to the algorithms
      is built from the port-0 RE *pattern* and the algorithm interprets the
      paired REs as a "sub-comb"; for high-fidelity radar, prefer rows 1/2.
    """
    def __init__(self, num: Numerology, cfg: CSIRSConfig,
                 n_slots: int = 16, seed: int = 0):
        self.num = num
        self.cfg = cfg
        self.n_slots = n_slots
        self.rng = np.random.default_rng(seed)
        cfg.validate()
        if cfg.k_bar + 8 + 1 > 12:
            # row 1 with k_bar in {0..3} keeps k_bar+8 <= 11 — OK
            pass

    # ------------------------------------------------------------
    #  Active-slot bookkeeping
    # ------------------------------------------------------------
    def active_slots(self) -> List[int]:
        return [s for s in range(self.n_slots) if self.cfg.is_active_in_slot(s)]

    @property
    def n_csirs_symbols(self) -> int:
        return len(self.active_slots())

    # ------------------------------------------------------------
    #  Resource grid
    # ------------------------------------------------------------
    def build_resource_grid(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Returns
        -------
        grid : (n_total_symbols, fft_size) complex64 — freq-domain TX grid
                (DC at fft_size//2; allocated subcarriers centered).
        s_grid : (M_csirs, N_csirs) complex64 — transmitted symbols ON the
                CSI-RS REs only (port 0), used for signal stripping.
        re_pos : (N_csirs,) int — k_active indices of CSI-RS REs (port 0)
        """
        N_sym = self.n_slots * self.num.n_symb_slot
        grid = np.zeros((N_sym, self.num.fft_size), dtype=np.complex64)
        k_off = self.num.k_offset()

        # First pass: figure out which (k_active, port=0) positions exist.
        port0 = [(k, m, w) for (p, k, _, m, w)
                 in csirs_re_locations(self.cfg, self.num.n_RB) if p == 0]
        port0.sort(key=lambda t: t[0])
        re_pos = np.array([k for (k, _, _) in port0], dtype=np.int64)

        active = self.active_slots()
        M_csirs = len(active)
        N_csirs = len(port0)
        s_grid = np.zeros((M_csirs, N_csirs), dtype=np.complex64)

        for mi, n_slot in enumerate(active):
            seq_len = self.cfg.seq_length_per_slot(self.num.n_RB)
            r = csirs_sequence(n_slot, self.cfg.l_bar, self.cfg.n_ID, seq_len)

            for (k_active, m_idx, w) in port0:
                k_fft = k_off + k_active
                t_idx = n_slot * self.num.n_symb_slot + self.cfg.l_bar
                val = (w * r[m_idx]).astype(np.complex64)
                grid[t_idx, k_fft] = val

            # Reorder the per-slot port-0 symbols into the (k_active-sorted)
            # column ordering of s_grid for clean signal-stripping later.
            for ni, (k_active, m_idx, w) in enumerate(port0):
                s_grid[mi, ni] = (w * r[m_idx]).astype(np.complex64)

        return grid, s_grid, re_pos

    # ------------------------------------------------------------
    #  Effective SystemParams for the ofdm_radar package algorithms
    # ------------------------------------------------------------
    def to_system_params(self) -> SystemParams:
        """
        Build a SystemParams whose `delta_f` and `Ts` match the CSI-RS comb:

            delta_f_eff = subcarrier spacing of the CSI-RS comb (Hz)
            Ts_eff      = inter-CSI-RS-symbol period (s)
                        = period_slots * slot_duration

        We achieve this with the existing dataclass by picking
            bandwidth = N * delta_f_eff,        cp_ratio = Ts_eff/T - 1
        (since SystemParams.Ts = (1+cp_ratio)/delta_f).
        """
        spacing = self._comb_subc_spacing()
        delta_f_eff = self.num.scs * spacing
        T_eff = 1.0 / delta_f_eff
        Ts_eff = self.cfg.period_slots * self.num.slot_duration
        cp_ratio_eff = Ts_eff / T_eff - 1.0
        N_eff = self._n_csirs_subc()
        M_eff = self.n_csirs_symbols
        bw_eff = N_eff * delta_f_eff
        return SystemParams(fc=self.num.fc, bandwidth=bw_eff,
                            N=N_eff, M=M_eff, cp_ratio=cp_ratio_eff)

    def _comb_subc_spacing(self) -> int:
        """Effective uniform subcarrier spacing of the port-0 CSI-RS comb."""
        if self.cfg.row == 1:
            return 4
        if self.cfg.row == 2 and self.cfg.density == 1.0:
            return 12
        if self.cfg.row == 2 and self.cfg.density == 0.5:
            return 24
        if self.cfg.row == 3 and self.cfg.density == 1.0:
            return 12        # paired (k_bar, k_bar+1) — radar interprets as sub-comb
        if self.cfg.row == 3 and self.cfg.density == 0.5:
            return 24
        if self.cfg.row == 4:
            return 12
        raise ValueError("Unsupported row/density for spacing.")

    def _n_csirs_subc(self) -> int:
        return len(set(k for (p, k, _, _, _)
                       in csirs_re_locations(self.cfg, self.num.n_RB) if p == 0))

    # ------------------------------------------------------------
    #  End-to-end simulation
    # ------------------------------------------------------------
    def simulate(self, targets: List[Target], snr_db: float = 20.0
                 ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Returns (H_hat, s_grid) of shape (M_csirs, N_csirs) — the same
        contract as OFDMRadarSimulator.simulate() in the ofdm_radar package.
        """
        grid, s_grid, re_pos = self.build_resource_grid()

        modulate = _make_ofdm_modulator(self.num.cp)
        demodulate = _make_ofdm_demodulator(self.num.fft_size, self.num.cp)

        x_t = modulate(grid)                                   # time-domain TX
        y_t = apply_targets_time_domain(x_t, targets,
                                        self.num.fs, self.num.fc)
        Y = demodulate(y_t)                                    # (n_total_sym, fft_size)

        # Extract CSI-RS REs (port-0 pattern only) into a (M_csirs, N_csirs) grid.
        k_off = self.num.k_offset()
        active = self.active_slots()
        M_csirs = len(active)
        N_csirs = len(re_pos)
        Y_csirs = np.zeros((M_csirs, N_csirs), dtype=np.complex64)
        for mi, n_slot in enumerate(active):
            t_idx = n_slot * self.num.n_symb_slot + self.cfg.l_bar
            for ni, k_active in enumerate(re_pos):
                Y_csirs[mi, ni] = Y[t_idx, k_off + k_active]

        # AWGN sized to give the requested SNR per CSI-RS RE — matches the
        # convention used by OFDMRadarSimulator in the ofdm_radar package.
        sig_pw = float(np.mean(np.abs(Y_csirs) ** 2))
        if sig_pw <= 0:
            sig_pw = 1e-12
        noi_pw = sig_pw / 10.0 ** (snr_db / 10.0)
        noise = (np.sqrt(noi_pw / 2.0) *
                 (self.rng.standard_normal(Y_csirs.shape) +
                  1j * self.rng.standard_normal(Y_csirs.shape))).astype(np.complex64)
        Y_csirs = Y_csirs + noise

        # Signal stripping (collocated TX+RX)
        H_hat = Y_csirs / s_grid
        return H_hat, s_grid


# ============================================================
#  Convenience: default "tracking-friendly" config
# ============================================================
def default_radar_config(fc: float = 3.5e9, mu: int = 1,
                         n_RB: int = 51, n_slots: int = 32,
                         period_slots: int = 1,
                         n_ID: int = 1) -> Tuple[Numerology, CSIRSConfig]:
    """Row-1, density-3, single-port, period-1 — the cleanest radar config."""
    num = Numerology(mu=mu, n_RB=n_RB,
                     fft_size=_next_pow2(12 * n_RB + 32),
                     fc=fc)
    cfg = CSIRSConfig(row=1, n_ports=1, density=3.0, k_bar=0, l_bar=6,
                      period_slots=period_slots, offset_slots=0,
                      n_ID=n_ID, cdm_type="noCDM")
    return num, cfg


def _next_pow2(x: int) -> int:
    return 1 << int(np.ceil(np.log2(x)))
