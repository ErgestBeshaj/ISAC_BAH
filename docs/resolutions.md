# OFDM Radar Resolution and Ambiguity — Derivations

## Symbol glossary

Physical constants and target parameters:

| Symbol | Meaning | Units |
|--------|---------|-------|
| `c` | Speed of light (≈ 3 × 10⁸) | m/s |
| `f_c` | Carrier (centre) frequency | Hz |
| `R_k` | True range of target k | m |
| `v_k` | True radial velocity of target k (+ = receding) | m/s |
| `A_k` | Complex amplitude (reflectivity × path loss) of target k | — |

OFDM signal-structure parameters:

| Symbol | Meaning | Units |
|--------|---------|-------|
| `Δf` | Effective subcarrier spacing seen by the radar (pilot spacing in Hz; for CSI-RS row 1 density 3, equals `4 × SCS`) | Hz |
| `T_s` | Effective pilot-symbol period in time (`period_slots × slot_duration`) | s |
| `N` | Number of pilot subcarriers (columns of H_hat) | — |
| `M` | Number of pilot-bearing slots in the observation window (rows of H_hat) | — |
| `B_eff` | Effective sampled bandwidth `= N · Δf` | Hz |
| `T_obs` | Coherent observation time `= M · T_s` | s |

Normalised tones used inside the matrix model:

| Symbol | Meaning | Range |
|--------|---------|-------|
| `F_D` | Normalised Doppler frequency per slot | `[−1/2, 1/2)` before aliasing |
| `F_r` | Normalised range frequency per subcarrier | `[0, 1)` before aliasing |

Indexing:

| Symbol | Meaning |
|--------|---------|
| `m` | Slot index, `0..M−1` |
| `n` | Pilot-subcarrier index, `0..N−1` |
| `k` | Target index |

---

## Model

For a single-antenna OFDM radar with CSI-RS pilots, the measurement matrix is

$$
H[m, n] = \sum_k A_k \, e^{j 2\pi F_{D,k} m} \, e^{-j 2\pi F_{r,k} n}
$$

where `m = 0..M−1` indexes pilot-bearing slots in time, and `n = 0..N−1` indexes the pilot subcarriers in frequency. The normalised tones are

$$
F_{D,k} = \frac{2 v_k f_c T_s}{c}, \qquad F_{r,k} = \frac{2 R_k \Delta f}{c}.
$$

All four limits (resolution and unambiguous interval, in range and velocity) follow from the periodicities of these two tones.

---

## 1. Range resolution

The range tone `F_r = 2 R Δf / c` is sampled over `n = 0..N−1`. The DFT over this dimension resolves frequencies separated by `1/N`, which maps to range:

$$
\Delta R = \frac{c}{2 N \Delta f} = \frac{c}{2 B_{\text{eff}}}
$$

where `B_eff = N · Δf` is the **effective sampled bandwidth** seen by the radar.

For the current config:

| Symbol | Value |
|--------|-------|
| `N` (pilot subcarriers) | 819 |
| `Δf` (effective comb spacing) | 4 × 30 kHz = 120 kHz |
| `B_eff` | 98.28 MHz |
| **ΔR** | **1.526 m** |

Note: `Δf` here is the *effective* spacing of the pilots — for CSI-RS row 1 density 3, pilots are every 4 subcarriers, so the effective `Δf` is `4 × SCS`.

---

## 2. Maximum unambiguous range

The range phasor `exp(−j2π F_r n)` aliases when `F_r ≥ 1`, i.e. when consecutive frequency samples are separated by ≥ 2π of phase. Setting `F_r = 1` gives:

$$
R_{\max} = \frac{c}{2 \Delta f}
$$

This is independent of N — it depends only on the pilot frequency spacing. Denser pilots in frequency → larger unambiguous range, but at fixed bandwidth this is a tradeoff with resolution × ambiguity = constant.

For the current config:

$$
R_{\max} = \frac{3 \times 10^8}{2 \cdot 120 \times 10^3} = 1249.1 \text{ m}
$$

---

## 3. Velocity (Doppler) resolution

The Doppler tone `F_D = 2 v f_c T_s / c` is sampled over `m = 0..M−1`. By the same DFT argument:

$$
\Delta v = \frac{c}{2 f_c M T_s} = \frac{c}{2 f_c T_{\text{obs}}}
$$

where `T_obs = M · Ts` is the **coherent observation time** (the total time spanned by the M pilot-bearing slots).

For the current config:

| Symbol | Value |
|--------|-------|
| `f_c` | 3.5 GHz |
| `M` (active CSI-RS slots) | 64 |
| `T_s` (slot duration × period) | 499.48 μs |
| `T_obs` | 31.97 ms |
| **Δv** | **1.340 m/s** |

When `period_slots > 1`, `T_s` becomes `period_slots × slot_duration`, which *improves* resolution but reduces `M` and hurts ambiguity (see below).

---

## 4. Maximum unambiguous velocity

The Doppler phasor `exp(j2π F_D m)` aliases when `|F_D| ≥ 1/2`, i.e. when the per-sample phase exceeds π (Nyquist limit for a complex baseband signal):

$$
v_{\max} = \pm \frac{c}{4 f_c T_s}
$$

This depends only on the inter-pilot time `Ts` — denser pilots in time → wider unambiguous velocity range.

For the current config:

$$
v_{\max} = \pm \frac{3 \times 10^8}{4 \cdot 3.5 \times 10^9 \cdot 499.48 \times 10^{-6}} = \pm 42.87 \text{ m/s}
$$

With `period_slots = 4`, `T_s` quadruples → `v_max = ±10.72 m/s`.

---

## 5. Summary table

| Quantity | Formula | Depends on | Current value |
|----------|---------|-----------|---------------|
| Range resolution | `c / (2 N Δf)` | total bandwidth | 1.53 m |
| Max range | `c / (2 Δf)` | pilot freq. spacing | 1249.1 m |
| Velocity resolution | `c / (2 f_c M T_s)` | observation time | 1.34 m/s |
| Max velocity | `c / (4 f_c T_s)` | pilot time spacing | ±42.87 m/s |

Two product invariants worth remembering:

- `ΔR · R_max = c² / (4 Δf² · N) × N = N · ΔR²` → constant ratio for fixed `Δf`
- `Δv · v_max = c² / (8 f_c² T_s² · M) × M = M · Δv²` → constant ratio for fixed `T_s`

In short: the **bandwidth axis** (`N`, `Δf`) controls range, and the **time axis** (`M`, `T_s`) controls velocity. Within each axis there's a tradeoff between resolution and ambiguity, governed by the sampling theorem.
