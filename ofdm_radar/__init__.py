"""OFDM-Based Radar Sensing — Deterministic Algorithms Library.

Reference: M. Mirabella et al., "Deterministic Signal Processing Techniques
for OFDM-Based Radar Sensing: An Overview," IEEE Access 2023.

All algorithms share the same interface::

    out = Algorithm(params).run(H_hat, K_est=...)

where ``H_hat`` is the (M × N) estimated channel matrix produced by signal
stripping (``H_hat[m,n] = Y[m,n] / s[m,n]``) and the output is a
:class:`RadarOutput` holding a 2-D range-Doppler map plus the list of
``(range, velocity, amplitude)`` target estimates.

Implemented (all 8 from the paper):
    TwoDFFT     — 2-D periodogram (baseline)              eq. 18–26
    CLEAN       — iterative time-domain cancellation      eq. 27–37
    CSFDEC      — closed-form CSFDE + cancellation        eq. 39–55
    TwoDMUSIC   — subspace + spatial smoothing            eq. 56–57
    MAPML       — alternating-projection ML               eq. 61–72
    MWL         — modified Wax–Leshem (4 × 1-D)           eq. 74–88
    MZML        — modified Zhang full 2-D ML              eq. 59–68
    MZEM        — EM refinement (init from 2-D FFT)       eq. 90–93
"""
from ._base import RadarAlgorithm
from ._registry import ALGORITHMS, run_all
from ._signal import dsft, find_local_maxima
from ._simulator import OFDMRadarSimulator
from ._types import C_LIGHT, RadarOutput, SystemParams, Target
from .algorithms import CLEAN, CSFDEC, MAPML, MWL, MZEM, MZML, TwoDFFT, TwoDMUSIC

__all__ = [
    "C_LIGHT",
    "SystemParams",
    "Target",
    "RadarOutput",
    "OFDMRadarSimulator",
    "RadarAlgorithm",
    "TwoDFFT",
    "CLEAN",
    "CSFDEC",
    "TwoDMUSIC",
    "MWL",
    "MAPML",
    "MZML",
    "MZEM",
    "ALGORITHMS",
    "run_all",
    "dsft",
    "find_local_maxima",
]
