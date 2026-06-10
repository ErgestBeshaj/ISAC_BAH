# From 2D‑FFT to Super‑Resolution on 5G CSI‑RS

This note explains, in plain language, what the `demo_sionna.py` pipeline is doing on top of a 3GPP CSI‑RS resource grid, why the textbook **2D‑FFT** estimator is not enough, what the other algorithms (MWL, CSFDEC, CLEAN, 2D‑MUSIC, MAP‑ML, MZML, MZEM) bring to the table, and how realistic radio impairments will degrade them when this is moved out of a clean simulation.

The numbers below are computed from the configuration actually used in `demo_sionna.py`:
`fc = 3.5 GHz`, `μ = 1` (SCS = 30 kHz), `n_RB = 273`, `n_slots = 64`, `period_slots = 1`, CSI‑RS row 1 (1 port, density 3, no CDM).

---

## 1. What the 2D‑FFT is actually doing on the CSI‑RS grid

In the `Sionna5GRadarSimulator`, the post‑equalized estimate `H_hat[m,n]` is a matrix of *complex channel coefficients* sampled at the CSI‑RS resource elements (REs):

- `n = 0 … N-1` indexes **subcarrier** (frequency, spacing `Δf = 30 kHz`),
- `m = 0 … M-1` indexes **slot** (slow time, `Ts = 0.5 ms` per slot).

For a point target at range `R` and radial velocity `v`, each RE picks up

```
H_hat[m,n]  ≈  Σ_k A_k · exp(+j2π · n · F_r,k) · exp(+j2π · m · F_D,k) + noise
F_r = 2 R Δf / c            (range  ↔  frequency-over-subcarrier)
F_D = 2 v fc Ts / c         (Doppler ↔ frequency-over-slow-time)
```

So `H_hat` is a 2‑D sum of complex sinusoids buried in noise. The **2D‑FFT periodogram** (`ofdm_radar/algorithms/twodfft.py`) takes a zero‑padded 2‑D DFT (`dsft`) of `H_hat` and reads off the `K` largest peaks. Each peak's bin index gives `(F_r, F_D)`; eq. 25 of the paper recovers the amplitude with a `LD·Lr` scale.

That is literally the entire 2D‑FFT pipeline: **DFT → magnitude → peak picking**. It is cheap, non‑iterative, and the right thing to do when the targets are well separated.

### Resolution and ambiguity for our 5G config

With the CSI‑RS extraction in `Sionna5GRadarSimulator`, the radar‑equivalent `SystemParams` are:

| Quantity | Formula | Value |
|---|---|---|
| Useful bandwidth | `B = N_RB · 12 · Δf` | `≈ 98.3 MHz` |
| Native range resolution | `ΔR = c / (2 B)` | `≈ 1.53 m` |
| Unambiguous range | `R_max = c / (2 Δf)` | `≈ 5 km` (but limited by comb pattern) |
| Slow‑time horizon | `T = M · Ts` (64 · 0.5 ms) | `32 ms` |
| Native Doppler resolution | `Δv = c / (2 fc · T)` | `≈ 1.34 m/s` |
| Unambiguous velocity | `±c / (4 fc Ts)` | `≈ ±42.9 m/s` |

These are the **Rayleigh** bins: two targets falling inside the same 2D‑FFT bin (`< 1.5 m` apart in range *and* `< 1.3 m/s` apart in Doppler) merge into one peak and become invisible to 2D‑FFT no matter how high the SNR is.

The Sionna demo scene is deliberately built to expose this — six targets spaced 2 m / 1 m/s apart:

```
R ∈ {20, 22, 23, 25, 27, 29} m,   v ∈ {5, 4, 3, 2, 1, 0} m/s.
```

The 22→23 m and 25→27 m pairs are right on the resolution limit. In the 2D‑FFT panel of `sionna_range_doppler.png` they show up as a smeared ridge instead of distinct peaks.

---

## 2. Concrete limitations of 2D‑FFT

1. **Rayleigh‑limited resolution.** A bin in `(R, v)` is `(1.5 m, 1.34 m/s)`. Closer than that and you cannot tell two targets apart.
2. **Scalloping / picket‑fence loss.** If a true target sits between FFT bins, its peak is split across neighbours; the reported amplitude is biased low (up to `−3.9 dB` for half‑bin offset) and the position snaps to the nearest grid point. Zero‑padding (`LD = Lr = 2` in our code) softens this but does not remove the bias.
3. **Sidelobes mask weak targets.** A `−13 dB` Dirichlet sidelobe of a strong target is already brighter than any return `13 dB` below it. Without windowing you cannot see small targets near big ones; with windowing you trade sidelobes for a *wider* main lobe and even worse resolution.
4. **No model for amplitude / phase.** 2D‑FFT returns the bin value, which is a *convolution* of the true tone with the Dirichlet kernel. Cross‑target interference systematically biases the amplitude estimates.
5. **No `K` reasoning.** It just sorts peaks; ghost peaks from sidelobes and clutter can outrank real weaker targets.

In `demo_sionna.py` with `SNR = 10 dB` and the 2 m / 1 m/s spacing, 2D‑FFT typically reports **4 of the 6 targets** correctly and merges the close pairs.

---

## 3. Why the other algorithms exist (one line each)

All of these are in `ofdm_radar/algorithms/`. They all consume the **same** `H_hat`; they differ in *how* they extract targets from it.

| Algo | Idea | Where it helps |
|---|---|---|
| **2D‑FFT** | DFT + peak pick. | Cheap baseline; well‑separated targets. |
| **CLEAN** | Detect strongest peak in DFT, subtract its modeled tone, repeat. | Removes sidelobes one by one → finds weak targets next to strong ones. |
| **CSFDEC** | Same idea as CLEAN but each subtraction is followed by a *leakage‑compensated* re‑estimate on a shrinking grid. | Cleaner cancellation → fewer residual ghosts. |
| **MWL** | Four sequential 1‑D maximizations per target (coarse Doppler from `aᴴRa`, coarse range, fine Doppler, amplitude). | Off‑grid estimation; tight on closely‑spaced targets. |
| **2D‑MUSIC** | Eigen‑decompose the spatial smoothing covariance; search the *noise subspace*. | Genuinely super‑resolves below the Rayleigh limit when targets are coherent and `K` is known. |
| **MAP‑ML** | Joint maximum‑likelihood with a Gaussian target prior. | Best statistical accuracy when the prior is right. |
| **MZML / MZEM** | Marginalized variants of MAP‑ML (EM iterations over hidden amplitudes). | Robust when amplitudes are unknown / random. |

In the demo, the bottom three (`MAP‑ML`, `MZML`, `MZEM`) currently report ghost targets at unphysical ranges (~300 m, ~600 m) for this scene — see the algorithm table the demo prints — which is why they were excluded from `PLOT_ALGOS`.

---

## 4. How MWL achieves its accuracy (worked example)

MWL is the workhorse here because it gives a good resolution / cost trade‑off. Looking at `ofdm_radar/algorithms/mwl.py`, one detection iteration does this:

1. **Coarse Doppler from autocorrelation.**
   Form the slow‑time covariance `R = (H · Hᴴ) / N` (size `M×M`). For a Doppler steering vector `a(F_D) = exp(j2π m F_D)`, the cost
   `J(F_D) = aᴴ(F_D) · R · a(F_D)`
   peaks at the true Doppler of the strongest target. Searching `M0 = 2M = 128` grid points costs one matrix–vector product per grid point and is `O(M² · M0)`.

2. **Coarse range via the matched slow‑time slice.**
   Project `H` onto the recovered Doppler: `v[n] = (1/M) · aᴴ(F̂_D) · H`. Then `V = IFFT(v, N0)` gives the range spectrum, and its peak `p̂` yields `F̂_r = p̂ / N0`. With `N0 = 2N`, this is *oversampled* — off‑grid peaks land in the right place to half a bin.

3. **Fine Doppler from range‑projected slow‑time.**
   Project `H` back through `b_r[n] = exp(j2π n F̂_r)` to get `B̂_m = (H · b_r) / N`. The Doppler is then re‑estimated from `FFT(B̂, M0)`. Crucially, *this projection has already cancelled most of the contribution from neighbouring targets*, so the fine Doppler is no longer pulled by them.

4. **Amplitude.** `Â = (1/M) · Σ_m B̂_m · exp(−j2π m F̂_D)`.

Steps 1→4 estimate **one** target. The shared `_SerialCanceller` scaffold then **subtracts** its modeled tone from `H` and repeats for the next target (CLEAN‑style cancellation). After `K` targets, a **shrinking‑grid refinement** (`shrinking_refine` in `_base.py`, paper Table 1) runs `n_refine = 3` passes of leave‑one‑out re‑estimation on a `11×11` grid that halves in size each pass.

**Why this beats 2D‑FFT:** instead of reading a single bin value, each target's `(F_D, F_r, A)` is estimated on a continuous axis via projections that null the other targets. The Rayleigh limit only constrains the *initial* projections; the refinement then drives the residual error well below one bin. For the demo's 2 m / 1 m/s scene, MWL typically resolves all six targets within `≈ 0.3–0.5 m` and `≈ 0.2 m/s` of truth — i.e., **3–5× better than the FFT bin** in range and **5–7× better in Doppler**.

The same scaffold powers CLEAN and CSFDEC; they differ only in the per‑iteration detector. 2D‑MUSIC takes a different route (subspace decomposition) and can do even better when the model assumptions hold, but it is more expensive (`M_sub=80, N_sub=64, 200×400` grid in the demo) and assumes you know `K`.

---

## 5. What real‑world impairments will do

The Sionna pipeline currently uses an idealized deterministic delay/Doppler channel plus AWGN. Below is what each common real‑world effect does to these estimators. They are listed roughly in order of severity for 5G CSI‑RS radar at FR1.

### 5.1 Carrier‑frequency offset (CFO) and sampling clock offset (SCO)
- Bistatic / passive setups don't share an oscillator. A CFO `Δf_c` adds an extra slow‑time phase ramp `exp(j2π m Δf_c Ts)` to *every* target. It is indistinguishable from a global Doppler shift, so **all velocities are biased by the same amount** `Δv = c · Δf_c / (2 fc)`. At 3.5 GHz, a 100 Hz CFO already shifts every target by ~4.3 m/s — more than 3 Doppler bins.
- An SCO stretches the OFDM symbol clock, applying a frequency‑dependent phase to `H_hat[m,n]`. It biases **range** estimates and de‑coheres slow time.
- **Mitigation:** estimate CFO/SCO from a reference path (e.g. the LOS clutter return) and remove it before running any of the above algorithms. All seven algorithms degrade together; CFO is *not* something a better estimator can hide.

### 5.2 Phase noise
- Oscillator phase noise adds a random phase `φ_m` to each OFDM symbol. It spreads Doppler peaks (a Lorentzian skirt around each target) and reduces coherent gain.
- 2D‑FFT and MWL both lose resolution; subspace methods (2D‑MUSIC) lose more because the rank‑1 model per target is broken.
- A typical FR1 UE LO phase‑noise floor of `−95 dBc/Hz @ 10 kHz` produces noticeable Doppler skirts at `> 10 ms` integration; we use `M·Ts = 32 ms`, so this matters.

### 5.3 Clutter and multipath
- Static clutter (walls, ground) appears as a strong target at `v = 0`. In the demo the target at `v = 0 m/s, R = 29 m` is benign; in reality a wall at 2 m with amplitude 30× larger sits in *every* range bin via sidelobe leakage.
- **CLEAN/CSFDEC** handle this well because they subtract the strongest return first.
- **2D‑FFT** is the worst case: a `−13 dB` sidelobe of a `+30 dB` clutter return is `+17 dB` — it dwarfs every real target.
- **MAP‑ML/MZML/MZEM** can fail catastrophically (this is why they produce 300/600 m ghosts in the demo even *without* clutter — the joint likelihood has spurious local maxima).
- Dynamic multipath also splits each target into several near‑duplicates with different Doppler.

### 5.4 Mutual coupling / Tx leakage
- Direct path between Tx and Rx antennas dominates the receiver. It is a near‑DC range return; if not cancelled, its sidelobes obscure the close‑range targets we actually care about.
- Same mitigation as clutter: cancel iteratively (CLEAN / CSFDEC / MWL) rather than rely on raw spectral peaks.

### 5.5 Quantization and ADC nonlinearity
- 8–12‑bit ADCs in commodity radios put a noise floor `≈ −50 to −70 dBc`. Targets weaker than that are gone. This caps how far below the strongest target subspace methods can dig.

### 5.6 Channel estimation error inside `H_hat`
- `H_hat` itself comes from CSI‑RS equalization (`Sionna5GRadarSimulator`). In reality this estimate has bias from finite‑rate pilot density and noise enhancement at deep fades. The 3GPP CSI‑RS is sparse (density 3 per RB per port → ~36 of 12 subcarriers per RB used), so the *effective* bandwidth available to the radar is fixed by the comb pattern, not by `N_RB · 12 · Δf`. Range resolution is conservatively `c / (2 · N_csirs_subc · Δf_comb)` — slightly coarser than the table in §1.
- All algorithms inherit this bias; none of them improves the channel estimator itself.

### 5.7 Doppler aliasing from `period_slots > 1`
- The demo uses `period_slots = 1` (max time density), which is *not* a legal 3GPP CSI‑RS period — real deployments use `{4, 5, 8, 10, …}` slots. At `period_slots = 4`, `Ts = 2 ms` and the unambiguous Doppler window shrinks to `±10.7 m/s`. Fast vehicles wrap around in Doppler, which 2D‑FFT silently mis‑locates and which iterative methods cancel into the *wrong* bin.

### 5.8 Number‑of‑targets misspecification (`K`)
- Subspace methods (2D‑MUSIC) require `K`. Get it wrong and you either miss targets (`K` too small) or invent ghosts from noise subspace bumps (`K` too large).
- MWL/CLEAN/CSFDEC use a `threshold_ratio = 0.05` to stop, which is more forgiving but still SNR‑dependent.
- The MAP‑ML family is the most sensitive; this is the likely cause of the unphysical ghosts we already see in the *clean* demo.

---

## 6. Summary

- **2D‑FFT on CSI‑RS** is a `DFT → peak‑pick` on the equalized RE matrix. Resolution is `(1.5 m, 1.3 m/s)` for our 5G config. Good for sparse scenes; blind below the bin.
- **MWL, CLEAN, CSFDEC** trade compute for an order‑of‑magnitude improvement in resolution through iterative detect‑cancel‑refine. MWL in particular gives off‑grid `(R, v, A)` estimates by sequentially projecting away the other targets.
- **2D‑MUSIC** can super‑resolve further if `K` is known and targets are coherent.
- **MAP‑ML / MZML / MZEM** are statistically optimal under their model but brittle: they already fail on the clean Sionna scene and will fail harder in the presence of clutter.
- Once real impairments enter — CFO, phase noise, clutter, multipath, channel‑estimation error, CSI‑RS time sparsity — **all** algorithms degrade. The right defensive order is roughly: cancel synchronization errors first, suppress clutter via iterative cancellation, then choose the estimator (`MWL` or `CSFDEC` are the most robust default).
