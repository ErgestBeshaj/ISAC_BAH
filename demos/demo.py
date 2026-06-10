"""
Demo: 100 MHz CSI-RS-like OFDM radar with multiple targets.

Runs every algorithm in ofdm_radar.ALGORITHMS on the SAME H_hat matrix
and produces:
    - a 6-panel range-Doppler figure (one panel per algorithm)
    - a printed table of estimated vs true targets per algorithm
"""

import numpy as np
import matplotlib.pyplot as plt

from ofdm_radar import (
    SystemParams, Target, OFDMRadarSimulator, ALGORITHMS, run_all,
)


# ------------------------------------------------------------
# 1.  System  — paper parameters (Sec. IV, footnote 15)
#     N=32, M=32, Δf=250 kHz, fc=79 GHz, T_G=0.25 T
#     → R_bin = c/(2·N·Δf) ≈ 18.75 m,  v_bin ≈ 11.87 m/s
# ------------------------------------------------------------
params = SystemParams(
    fc        = 79e9,       # 79 GHz automotive
    bandwidth = 32 * 250e3, # N × Δf = 8 MHz
    N         = 32,
    M         = 32,
    cp_ratio  = 0.25,
)
print(params.summary())

# ------------------------------------------------------------
# 2.  Multi-target scene  (Paper Fig. 1 — Scenario S4)
#     4 targets, R̄ = v̄ = 1 (adjacent-bin spacing), all |A_k| = 1.
#     R_0 = 5 m ∈ [0,10],  v_0 ≈ 1.4 m/s ∈ [0,2.78].
# ------------------------------------------------------------
R_bin = params.range_resolution      # ≈ 18.75 m
v_bin = params.velocity_resolution   # ≈ 11.87 m/s
R_0   = 5.0    # m   — uniform on [0, 10]
v_0   = 1.4    # m/s — uniform on [0, 2.78]

targets = [
    Target(range_m=R_0 + k * R_bin, velocity_mps=v_0 + k * v_bin, amplitude=1.0 + 0j)
    for k in range(4)
]

# ------------------------------------------------------------
# 3.  Simulate channel and signal-strip
# ------------------------------------------------------------ 
sim = OFDMRadarSimulator(params, seed=2025)
H_hat, S = sim.simulate(targets, snr_db=0.0)
print(f"\nSimulated H_hat shape: {H_hat.shape}  (M x N = {params.M} x {params.N})")
print(f"True targets:")
for t in targets:
    print(f"   R={t.range_m:6.2f} m   v={t.velocity_mps:+5.2f} m/s   |A|={abs(t.amplitude):.2f}")

# ------------------------------------------------------------
# 4.  Run every algorithm on the SAME H_hat
# ------------------------------------------------------------
K_est = len(targets)
results = run_all(params, H_hat, K_est=K_est)

# ------------------------------------------------------------
# 5.  Pretty print the estimated targets
# ------------------------------------------------------------
print("\n" + "="*76)
print(f"{'Algorithm':<10} | {'k':<2} | {'R [m]':>8} | {'v [m/s]':>8} | {'|A|':>6}")
print("-"*76)
for name, out in results.items():
    sorted_t = sorted(out.targets, key=lambda x: x[0])
    for k, (R, v, A) in enumerate(sorted_t):
        print(f"{name:<10} | {k:<2} | {R:8.2f} | {v:8.2f} | {abs(A):6.3f}")
    print("-"*76)

# ------------------------------------------------------------
# 6.  Visualization  — 2x3 grid of range-Doppler maps
# ------------------------------------------------------------
fig, axs = plt.subplots(2, 3, figsize=(16, 9), constrained_layout=True)
fig.suptitle(
    f"OFDM-based Radar Sensing  —  fc={params.fc/1e9:.0f} GHz, "
    f"BW={params.bandwidth/1e6:.0f} MHz, "
    f"M={params.M}, N={params.N}, SNR=0 dB  (Paper Fig. 1 — Scenario S4)",
    fontsize=13
)

algo_names = list(results.keys())
for ax, name in zip(axs.ravel(), algo_names):
    out = results[name]
    rd  = out.range_doppler_map
    rd_db = 10 * np.log10(rd / rd.max() + 1e-12)
    extent = [out.range_axis_m[0], out.range_axis_m[-1],
              out.velocity_axis_mps[0], out.velocity_axis_mps[-1]]
    im = ax.imshow(rd_db, aspect='auto', origin='lower',
                   extent=extent, vmin=-40, vmax=0, cmap='turbo')
    ax.set_xlabel('Range (m)')
    ax.set_ylabel('Velocity (m/s)')
    ax.set_title(f"{name}")
    # Truth markers (white circles) + estimates (red x)
    for t in targets:
        ax.scatter(t.range_m, t.velocity_mps, marker='o', s=110,
                   facecolors='none', edgecolors='white', linewidths=1.5)
    for (R, v, A) in out.targets:
        ax.scatter(R, v, marker='x', s=70, color='red', linewidths=2)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 70)
    fig.colorbar(im, ax=ax, label='Power (dB)', shrink=0.85)

plt.savefig('range_doppler_comparison.png', dpi=130)
print(f"\nSaved figure: range_doppler_comparison.png")
plt.close(fig)

# ------------------------------------------------------------
# 6b. Detected-targets-only plot  —  same layout, points only
# ------------------------------------------------------------
fig_pts, axs_pts = plt.subplots(2, 3, figsize=(16, 9), constrained_layout=True)
fig_pts.suptitle(
    f"Detected Targets per Algorithm  —  fc={params.fc/1e9:.0f} GHz, "
    f"BW={params.bandwidth/1e6:.0f} MHz, "
    f"M={params.M}, N={params.N}, SNR=0 dB",
    fontsize=13
)
for ax, name in zip(axs_pts.ravel(), algo_names):
    out = results[name]
    ax.set_xlabel('Range (m)')
    ax.set_ylabel('Velocity (m/s)')
    ax.set_title(f"{name}")
    for t in targets:
        ax.scatter(t.range_m, t.velocity_mps, marker='o', s=110,
                   facecolors='none', edgecolors='black', linewidths=1.5,
                   label='Truth' if t is targets[0] else None)
    for k, (R, v, A) in enumerate(out.targets):
        ax.scatter(R, v, marker='x', s=70, color='red', linewidths=2,
                   label='Estimate' if k == 0 else None)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 70)
    ax.grid(True, alpha=0.3)
    ax.legend(loc='upper right', fontsize=9)

plt.savefig('detected_targets_comparison.png', dpi=130)
print(f"Saved figure: detected_targets_comparison.png")
plt.close(fig_pts)

# ------------------------------------------------------------
# 7.  Bonus — close-target zoom of the two algorithms most expected to resolve them
# ------------------------------------------------------------
fig2, axs2 = plt.subplots(1, 3, figsize=(15, 4.5), constrained_layout=True)
zoom_algos = ["2D-FFT", "CSFDEC", "CLEAN"]
fig2.suptitle("Zoom on 1-bin-spaced targets T0 & T1  (R≈5 & 24 m, v≈1 & 13 m/s)", fontsize=12)
for ax, name in zip(axs2, zoom_algos):
    out = results[name]
    rd_db = 10 * np.log10(out.range_doppler_map / out.range_doppler_map.max() + 1e-12)
    extent = [out.range_axis_m[0], out.range_axis_m[-1],
              out.velocity_axis_mps[0], out.velocity_axis_mps[-1]]
    ax.imshow(rd_db, aspect='auto', origin='lower', extent=extent,
              vmin=-40, vmax=0, cmap='turbo')
    for t in targets:
        ax.scatter(t.range_m, t.velocity_mps, marker='o', s=110,
                   facecolors='none', edgecolors='white', linewidths=1.5)
    for (R, v, A) in out.targets:
        ax.scatter(R, v, marker='x', s=80, color='red', linewidths=2)
    ax.set_xlim(0, 40)
    ax.set_ylim(0, 20)
    ax.set_title(name); ax.set_xlabel('Range (m)'); ax.set_ylabel('Velocity (m/s)')
plt.savefig('zoom_close_targets.png', dpi=130)
print("Saved figure: zoom_close_targets.png")
plt.close(fig2)
