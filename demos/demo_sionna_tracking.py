"""
Tracking demo: 5G CSI-RS OFDM radar, 2D-FFT vs MWL on moving targets.

For each frame:
    1. Advance every target's range by v * dt_frame
    2. Run the full Sionna time-domain pipeline -> H_hat
    3. Run 2D-FFT and MWL on H_hat
    4. Plot truth (white circle) + detections (red x) + a fading trail of
       the last few detections per algorithm

Output: sionna_tracking.gif (Pillow writer, built into matplotlib).
"""
import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
import warnings
warnings.filterwarnings('ignore')

from collections import deque
from copy import deepcopy

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

from ofdm_radar import MWL, Target, TwoDFFT
from sionna_csirs_radar import Sionna5GRadarSimulator, default_radar_config


# ------------------------------------------------------------
# 1. Scene + animation parameters
# ------------------------------------------------------------
N_FRAMES   = 24          # GIF frame count
DT_FRAME   = 0.4         # seconds between frames (target motion per step)
SNR_DB     = 10.0
TRAIL_LEN  = 6           # how many past detections to fade behind current
SEED_BASE  = 2026

R_LIM = (0.0, 50.0)
V_LIM = (-10.0, 10.0)

initial_targets = [
    Target(range_m=10.0, velocity_mps=5.0, amplitude=1.0 + 0j),
    Target(range_m=12.0, velocity_mps=4.0, amplitude=1.0 + 0j),
    Target(range_m=13.0, velocity_mps=3.0, amplitude=1.0 + 0j),
    Target(range_m=15.0, velocity_mps=2.0, amplitude=1.0 + 0j),
    Target(range_m=17.0, velocity_mps=1.0, amplitude=1.0 + 0j),
    Target(range_m=19.0, velocity_mps=0.0, amplitude=1.0 + 0j),
]


# ------------------------------------------------------------
# 2. Radar configuration  (matches demo_sionna.py)
# ------------------------------------------------------------
num, cfg = default_radar_config(
    fc=3.5e9, mu=1, n_RB=273, n_slots=64, period_slots=1, n_ID=1,
)
sim = Sionna5GRadarSimulator(num, cfg, n_slots=64, seed=SEED_BASE)
sp  = sim.to_system_params()

twodfft_alg = TwoDFFT(sp)
mwl_alg     = MWL(sp)


# ------------------------------------------------------------
# 3. Per-frame radar processing
# ------------------------------------------------------------
def advance(targets_list, dt):
    """Return a new list with each target's range advanced by v*dt."""
    out = []
    for t in targets_list:
        out.append(Target(
            range_m=t.range_m + t.velocity_mps * dt,
            velocity_mps=t.velocity_mps,
            amplitude=t.amplitude,
        ))
    return out


def in_window(R, v):
    return R_LIM[0] <= R <= R_LIM[1] and V_LIM[0] <= v <= V_LIM[1]


def run_frame(targets_now, seed):
    sim.rng = np.random.default_rng(seed)  # re-seed AWGN per frame
    H_hat, _ = sim.simulate(targets_now, snr_db=SNR_DB)
    res_fft = twodfft_alg.run(H_hat, K_est=len(targets_now))
    res_mwl = mwl_alg.run(H_hat, K_est=len(targets_now))
    return res_fft.targets, res_mwl.targets


print(f"Running {N_FRAMES} Sionna frames...")
frames = []
truth_per_frame = []
targets_now = deepcopy(initial_targets)
for fi in range(N_FRAMES):
    fft_t, mwl_t = run_frame(targets_now, seed=SEED_BASE + fi)
    frames.append((fft_t, mwl_t))
    truth_per_frame.append(targets_now)
    print(f"  frame {fi+1:2d}/{N_FRAMES}  "
          f"R range=[{min(t.range_m for t in targets_now):.1f}, "
          f"{max(t.range_m for t in targets_now):.1f}] m")
    targets_now = advance(targets_now, DT_FRAME)


# ------------------------------------------------------------
# 4. Animation
# ------------------------------------------------------------
fig, (ax_fft, ax_mwl) = plt.subplots(1, 2, figsize=(13, 6),
                                     constrained_layout=True)
fig.suptitle(
    f"5G CSI-RS Radar tracking  —  fc={num.fc/1e9:.2f} GHz, "
    f"N_RB={num.n_RB}, M={sp.M} symbols, dt={DT_FRAME:g}s, "
    f"SNR={SNR_DB:g} dB",
    fontsize=11,
)

for ax, title in [(ax_fft, "2D-FFT"), (ax_mwl, "MWL")]:
    ax.set_xlabel("Range (m)")
    ax.set_ylabel("Velocity (m/s)")
    ax.set_xlim(*R_LIM)
    ax.set_ylim(*V_LIM)
    ax.set_title(title)
    ax.grid(True, alpha=0.3)

frame_text = fig.text(0.5, 0.02, "", ha="center", fontsize=10)

trail_fft = deque(maxlen=TRAIL_LEN)
trail_mwl = deque(maxlen=TRAIL_LEN)


def draw_frame(fi):
    ax_fft.cla()
    ax_mwl.cla()
    for ax, title in [(ax_fft, "2D-FFT"), (ax_mwl, "MWL")]:
        ax.set_xlabel("Range (m)")
        ax.set_ylabel("Velocity (m/s)")
        ax.set_xlim(*R_LIM)
        ax.set_ylim(*V_LIM)
        ax.set_title(title)
        ax.grid(True, alpha=0.3)

    fft_t, mwl_t = frames[fi]
    truth = truth_per_frame[fi]

    trail_fft.append(fft_t)
    trail_mwl.append(mwl_t)

    # Trails: oldest faintest.
    n_trail_fft = len(trail_fft)
    for i, ts in enumerate(trail_fft):
        alpha = 0.15 + 0.55 * (i / max(1, n_trail_fft - 1))
        for (R, v, _A) in ts:
            if in_window(R, v):
                ax_fft.scatter(R, v, marker='x', s=40, color='red',
                               linewidths=1.3, alpha=alpha)
    n_trail_mwl = len(trail_mwl)
    for i, ts in enumerate(trail_mwl):
        alpha = 0.15 + 0.55 * (i / max(1, n_trail_mwl - 1))
        for (R, v, _A) in ts:
            if in_window(R, v):
                ax_mwl.scatter(R, v, marker='x', s=40, color='red',
                               linewidths=1.3, alpha=alpha)

    # Current truth + estimates (bright, on top).
    for t in truth:
        if in_window(t.range_m, t.velocity_mps):
            ax_fft.scatter(t.range_m, t.velocity_mps, marker='o', s=110,
                           facecolors='none', edgecolors='black',
                           linewidths=1.5, label='Truth')
            ax_mwl.scatter(t.range_m, t.velocity_mps, marker='o', s=110,
                           facecolors='none', edgecolors='black',
                           linewidths=1.5, label='Truth')
    for (R, v, _A) in fft_t:
        if in_window(R, v):
            ax_fft.scatter(R, v, marker='x', s=85, color='red',
                           linewidths=2, label='Estimate')
    for (R, v, _A) in mwl_t:
        if in_window(R, v):
            ax_mwl.scatter(R, v, marker='x', s=85, color='red',
                           linewidths=2, label='Estimate')

    # Single legend per axis (deduped).
    for ax in (ax_fft, ax_mwl):
        handles, labels = ax.get_legend_handles_labels()
        seen = {}
        for h, l in zip(handles, labels):
            seen.setdefault(l, h)
        ax.legend(seen.values(), seen.keys(), loc='upper right', fontsize=9)

    frame_text.set_text(f"frame {fi+1}/{N_FRAMES}    t = {fi*DT_FRAME:.2f} s")


ani = FuncAnimation(fig, draw_frame, frames=N_FRAMES,
                    interval=300, repeat=True)

out_path = 'sionna_tracking.gif'
print(f"\nWriting {out_path} ...")
ani.save(out_path, writer=PillowWriter(fps=4), dpi=110)
print(f"Saved: {out_path}")
plt.close(fig)
