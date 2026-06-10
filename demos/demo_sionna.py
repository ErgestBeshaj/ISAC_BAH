"""
Demo: 5G CSI-RS OFDM radar via Sionna's time-domain pipeline.

Pipeline:
    Numerology + CSIRSConfig
        -> Sionna5GRadarSimulator
            -> build resource grid (3GPP-compliant CSI-RS sequence + RE map)
            -> Sionna OFDMModulator   (time-domain IQ with CP)
            -> deterministic delay/Doppler channel
            -> AWGN
            -> Sionna OFDMDemodulator (drop CP, FFT)
            -> signal stripping at CSI-RS REs
        -> H_hat (M x N) compatible with ofdm_radar.ALGORITHMS

Produces a 2x4 range-Doppler comparison figure across all 8 algorithms.
"""
import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
import warnings
warnings.filterwarnings('ignore')

import numpy as np
import matplotlib.pyplot as plt

from ofdm_radar import ALGORITHMS, C_LIGHT, Target, TwoDMUSIC
from ofdm_radar._signal import dsft, reconstruction_map
from sionna_csirs_radar import (
    Numerology, CSIRSConfig, Sionna5GRadarSimulator, default_radar_config,
)


def targets_to_normalized_with_A(sp, targets):
    """Convert ``(range_m, velocity_mps, A)`` to ``(F_D, F_r, A)`` triples."""
    out = []
    for (R, v, A) in targets:
        FD = 2.0 * v * sp.fc * sp.Ts / C_LIGHT
        Fr = 2.0 * R * sp.delta_f / C_LIGHT
        out.append((FD, Fr, A))
    return out


# ------------------------------------------------------------
# 1. CSI-RS configuration  (row 1: 1 port, density 3, no CDM — radar-friendly)
# ------------------------------------------------------------
num, cfg = default_radar_config(
    fc           = 3.5e9,   # FR1 mid-band
    mu           = 1,       # 30 kHz SCS
    n_RB         = 273,      
    n_slots      = 64,      # observation interval
    period_slots = 1,       # 1 - CSI-RS in every slot (max time density) - real 5G the legal values are {4, 5, 8, 10, 16, 20, 32, 40, 64, 80, 160, 320, 640} slots
    n_ID         = 1,
)
print(num.summary())
print(f"CSI-RS: row={cfg.row}  ports={cfg.n_ports}  density={cfg.density}  "
      f"period={cfg.period_slots} slot(s)  l_bar={cfg.l_bar}  n_ID={cfg.n_ID}")

sim = Sionna5GRadarSimulator(num, cfg, n_slots=64, seed=2026)
sp  = sim.to_system_params()
print()
print(sp.summary())
print(f"Active CSI-RS slots in window: {len(sim.active_slots())}")
print(f"CSI-RS subcarriers (port 0)  : {sim._n_csirs_subc()}  "
      f"(comb spacing = {sim._comb_subc_spacing()} subc)")

# ------------------------------------------------------------
# 2. Multi-target scene (well within R_max ≈ 1.25 km, |v| ≤ ±43 m/s)
# ------------------------------------------------------------
targets = [
    Target(range_m= 20.0, velocity_mps= 5.0, amplitude=1.00 + 0j),
    Target(range_m= 22, velocity_mps= 4.0, amplitude=1.00 + 0j),
    Target(range_m= 23, velocity_mps= 3.0, amplitude=1.00 + 0j), 
    Target(range_m= 25, velocity_mps= 2.0, amplitude=1.00 + 0j),
    Target(range_m= 27.0, velocity_mps= 1.0, amplitude=1.00 + 0j), 
    Target(range_m= 29, velocity_mps= 0.0, amplitude=1.00 + 0j), 
]

# ------------------------------------------------------------
# 3. End-to-end Sionna time-domain simulation
# ------------------------------------------------------------
print("\nRunning Sionna time-domain pipeline...")
H_hat, S = sim.simulate(targets, snr_db=10.0)
print(f"H_hat shape: {H_hat.shape}  (M x N = {sp.M} x {sp.N})")

print("\nTrue targets:")
for t in targets:
    print(f"   R={t.range_m:7.2f} m   v={t.velocity_mps:+6.2f} m/s   "
          f"|A|={abs(t.amplitude):.2f}")

# ------------------------------------------------------------
# 4. Run every radar algorithm on the SAME H_hat
#    (MUSIC instantiated with display-window bounds for a useful resolution)
# ------------------------------------------------------------
results = {}
for name, cls in ALGORITHMS.items():
    if name == "2D-MUSIC":
        alg = TwoDMUSIC(
            sp,
            M_sub=80, N_sub=64, 
            r_bounds=(0.0, 50.0),
            v_bounds=(-10.0, 10.0),
            n_grid_doppler=200,
            n_grid_range=400,
        )
    else:
        alg = cls(sp)
    results[name] = alg.run(H_hat, K_est=len(targets))

# Algorithms to display in the figures (results dict still holds them all).
PLOT_ALGOS = [n for n in results.keys() if n not in {"MAP-ML", "MZML", "MZEM"}]

print("\n" + "=" * 76)
print(f"{'Algorithm':<10} | {'k':<2} | {'R [m]':>8} | {'v [m/s]':>8} | {'|A|':>6}")
print("-" * 76)
for name, out in results.items():
    sorted_t = sorted(out.targets, key=lambda x: x[0])
    for k, (R, v, A) in enumerate(sorted_t):
        print(f"{name:<10} | {k:<2} | {R:8.2f} | {v:8.2f} | {abs(A):6.3f}")
    print("-" * 76)

# ------------------------------------------------------------
# 5. 2x4 reconstructed range-Doppler maps. Each panel shows
#    |DSFT(Σ_k Â_k · tone_k)|² — the scene as the algorithm "sees" it,
#    using its OWN amplitudes. Differences in peak position/brightness
#    expose differences in algorithm output even when fits look similar.
#    2D-MUSIC has no amplitudes; we plot its pseudo-spectrum instead.
# ------------------------------------------------------------
ref_periodogram = np.abs(dsft(H_hat, 2 * sp.M, 2 * sp.N)) ** 2
ref_max = ref_periodogram.max()
r_ax_ref = np.arange(2 * sp.N) / (2 * sp.N) * C_LIGHT / (2.0 * sp.delta_f)
v_ax_ref = (np.arange(2 * sp.M) / (2 * sp.M) - 0.5) * C_LIGHT / (
    2.0 * sp.fc * sp.Ts
)

fig, axs = plt.subplots(2, 3, figsize=(16, 9), constrained_layout=True)
fig.suptitle(
    f"5G CSI-RS Radar (Sionna)  —  fc={num.fc/1e9:.2f} GHz, "
    f"SCS={num.scs/1e3:.0f} kHz, N_RB={num.n_RB}, "
    f"row {cfg.row} CSI-RS, M={sp.M} symbols   "
    f"(reconstructed |DSFT(Σ Â_k tone_k)|² ; dB re. periodogram peak)",
    fontsize=11,
)
for ax in axs.ravel()[len(PLOT_ALGOS):]:
    ax.set_visible(False)

for ax, name in zip(axs.ravel(), PLOT_ALGOS):
    out = results[name]
    if name == "2D-MUSIC":
        rd = out.range_doppler_map
        r_ax, v_ax = out.range_axis_m, out.velocity_axis_mps
        local_max = rd.max() if rd.max() > 0 else 1.0
        rd_db = 10 * np.log10(rd / local_max + 1e-12)
        title = f"{name}  (pseudo-spectrum)"
    else:
        targets_with_A = targets_to_normalized_with_A(sp, out.targets)
        rd = reconstruction_map(targets_with_A, sp.M, sp.N, 2 * sp.M, 2 * sp.N)
        r_ax, v_ax = r_ax_ref, v_ax_ref
        rd_db = 10 * np.log10(rd / ref_max + 1e-12)
        title = f"{name}  (reconstruction)"

    extent = [r_ax[0], r_ax[-1], v_ax[0], v_ax[-1]]
    im = ax.imshow(rd_db, aspect='auto', origin='lower',
                   extent=extent, vmin=-40, vmax=0, cmap='turbo')
    ax.set_xlabel('Range (m)')
    ax.set_ylabel('Velocity (m/s)')
    ax.set_title(title)
    ax.set_xlim(0, 50)
    ax.set_ylim(-10, 10)
    fig.colorbar(im, ax=ax, label='Power (dB)', shrink=0.85)

out_path = 'sionna_range_doppler.png'
plt.savefig(out_path, dpi=130)
print(f"\nSaved figure: {out_path}")
plt.close(fig)

# ------------------------------------------------------------
# 6. Contour plot version of the same range-Doppler maps
# ------------------------------------------------------------
levels = np.linspace(-40, 0, 21)

fig2, axs2 = plt.subplots(2, 3, figsize=(16, 9), constrained_layout=True)
fig2.suptitle(
    f"5G CSI-RS Radar (Sionna)  —  fc={num.fc/1e9:.2f} GHz, "
    f"SCS={num.scs/1e3:.0f} kHz, N_RB={num.n_RB}, "
    f"row {cfg.row} CSI-RS, M={sp.M} symbols   "
    f"(contour |DSFT(Σ Â_k tone_k)|² ; dB re. periodogram peak)",
    fontsize=11,
)
for ax in axs2.ravel()[len(PLOT_ALGOS):]:
    ax.set_visible(False)

for ax, name in zip(axs2.ravel(), PLOT_ALGOS):
    out = results[name]
    if name == "2D-MUSIC":
        rd = out.range_doppler_map
        r_ax, v_ax = out.range_axis_m, out.velocity_axis_mps
        local_max = rd.max() if rd.max() > 0 else 1.0
        rd_db = 10 * np.log10(rd / local_max + 1e-12)
        title = f"{name}  (pseudo-spectrum)"
    else:
        targets_with_A = targets_to_normalized_with_A(sp, out.targets)
        rd = reconstruction_map(targets_with_A, sp.M, sp.N, 2 * sp.M, 2 * sp.N)
        r_ax, v_ax = r_ax_ref, v_ax_ref
        rd_db = 10 * np.log10(rd / ref_max + 1e-12)
        title = f"{name}  (reconstruction)"

    R_grid, V_grid = np.meshgrid(r_ax, v_ax)
    cf = ax.contourf(R_grid, V_grid, rd_db, levels=levels, cmap='turbo', extend = 'max')
    ax.contour(R_grid, V_grid, rd_db, levels=levels[::4], colors='k',
               linewidths=0.4, alpha=0.4, extend = 'max')
    ax.set_xlabel('Range (m)')
    ax.set_ylabel('Velocity (m/s)')
    ax.set_title(title)
    ax.set_xlim(0, 50)
    ax.set_ylim(-10, 10)
    fig2.colorbar(cf, ax=ax, label='Power (dB)', shrink=0.85)

out_path2 = 'sionna_range_doppler_contour.png'
plt.savefig(out_path2, dpi=130)
print(f"Saved figure: {out_path2}")
plt.close(fig2)

# ------------------------------------------------------------
# 7. Detected-targets-only plot  —  same layout, points only
# ------------------------------------------------------------
fig3, axs3 = plt.subplots(2, 3, figsize=(16, 9), constrained_layout=True)
fig3.suptitle(
    f"5G CSI-RS Radar (Sionna)  —  Detected Targets per Algorithm   "
    f"fc={num.fc/1e9:.2f} GHz, SCS={num.scs/1e3:.0f} kHz, "
    f"N_RB={num.n_RB}, M={sp.M} symbols",
    fontsize=11,
)
for ax in axs3.ravel()[len(PLOT_ALGOS):]:
    ax.set_visible(False)
for ax, name in zip(axs3.ravel(), PLOT_ALGOS):
    out = results[name]
    for i, t in enumerate(targets):
        ax.scatter(t.range_m, t.velocity_mps, marker='o', s=110,
                   facecolors='none', edgecolors='black', linewidths=1.5,
                   label='Truth' if i == 0 else None)
    for k, (R, v, A) in enumerate(out.targets):
        ax.scatter(R, v, marker='x', s=70, color='red', linewidths=2,
                   label='Estimate' if k == 0 else None)
    ax.set_xlabel('Range (m)')
    ax.set_ylabel('Velocity (m/s)')
    ax.set_title(name)
    ax.set_xlim(0, 50)
    ax.set_ylim(-10, 10)
    ax.grid(True, alpha=0.3)
    ax.legend(loc='upper right', fontsize=9)

out_path3 = 'sionna_detected_targets.png'
plt.savefig(out_path3, dpi=130)
print(f"Saved figure: {out_path3}")
plt.close(fig3)
