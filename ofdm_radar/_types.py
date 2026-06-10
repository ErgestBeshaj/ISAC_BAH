"""System parameters, targets, and the algorithm output container."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

C_LIGHT: float = 2.99792458e8


@dataclass
class SystemParams:
    """OFDM-based ISAC system parameters.

    Defaults model an NR-realistic toy: μ=1, 273 PRB, 1-port CSI-RS-effective
    (1 RE per PRB → comb-12), observed over 32 OFDM symbol instances. The
    Sionna pipeline in ``sionna_csirs_radar.py`` constructs equivalent
    parameters from the actual CSI-RS resource map.
    """

    fc: float = 3.5e9              # carrier frequency [Hz] — FR1 n78
    bandwidth: float = 98.28e6     # 273 PRB × 12 SC × 30 kHz SCS [Hz]
    N: int = 273                   # CSI-RS-effective subcarriers
    M: int = 32                    # OFDM symbol observations
    cp_ratio: float = 0.07         # NR normal CP (≈ 288/4096)

    @property
    def delta_f(self) -> float:
        return self.bandwidth / self.N

    @property
    def T(self) -> float:
        return 1.0 / self.delta_f

    @property
    def Tcp(self) -> float:
        return self.cp_ratio * self.T

    @property
    def Ts(self) -> float:
        return self.T + self.Tcp

    @property
    def range_resolution(self) -> float:
        return C_LIGHT / (2.0 * self.bandwidth)

    @property
    def range_max(self) -> float:
        return C_LIGHT / (2.0 * self.delta_f)

    @property
    def velocity_resolution(self) -> float:
        return C_LIGHT / (2.0 * self.fc * self.M * self.Ts)

    @property
    def velocity_max(self) -> float:
        return C_LIGHT / (4.0 * self.fc * self.Ts)

    def summary(self) -> str:
        return (
            f"OFDM ISAC  fc={self.fc/1e9:.2f} GHz  BW={self.bandwidth/1e6:.0f} MHz"
            f"  N={self.N}  M={self.M}  Δf={self.delta_f/1e3:.1f} kHz\n"
            f"   range : res={self.range_resolution:.2f} m  max={self.range_max:.1f} m\n"
            f"   speed : res={self.velocity_resolution:.3f} m/s  max=±{self.velocity_max:.2f} m/s"
        )


@dataclass
class Target:
    range_m: float
    velocity_mps: float
    amplitude: complex = 1.0 + 0j


@dataclass
class RadarOutput:
    """Common output of every algorithm — feed straight into the plotting helper."""

    range_doppler_map: np.ndarray
    range_axis_m: np.ndarray
    velocity_axis_mps: np.ndarray
    targets: list[tuple[float, float, complex]]
    algorithm: str
    extra: dict[str, Any] = field(default_factory=dict)
