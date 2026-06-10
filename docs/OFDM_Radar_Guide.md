# OFDM Radar Signal Processing: A Practical Guide

**Based on:** "Deterministic Signal Processing Techniques for OFDM-Based Radar Sensing: An Overview"  
Mirabella et al., IEEE Access 2023

---

## Table of Contents

1. [Big Picture: What Is OFDM Radar?](#1-big-picture)
2. [The Signal Model and the Channel Matrix](#2-signal-model)
3. [The Core Problem: Finding Targets in a 2D Matrix](#3-core-problem)
4. [Zero-Padding and Oversampling: What They Really Do](#4-zero-padding)
5. [The Algorithms](#5-algorithms)
   - [2D-FFT (Periodogram)](#51-2d-fft)
   - [CLEAN](#52-clean)
   - [CSFDEC](#53-csfdec)
   - [2D-MUSIC](#54-2d-music)
   - [MZML and MAP-ML](#55-mzml-and-map-ml)
   - [MWL](#56-mwl)
   - [MZEM](#57-mzem)
6. [Algorithm Comparison Table](#6-comparison-table)
7. [Key Takeaways](#7-key-takeaways)

---

## 1. OFDM Radar

The radar transmits a known grid of symbols, listens for the reflected echo, then divides the received signal by what was sent. What comes back is a compact 2D matrix that encodes where all the reflecting objects are and how fast they are moving.


---

## 2. The Signal Model and the Channel Matrix

### 2.1 Transmitting: A Grid of Known Symbols



```
         Subcarrier (frequency axis, n)
         n=0   n=1   n=2   ...  n=N-1
        +-----+-----+-----+-----+-----+
m=0     | s00 | s01 | s02 | ... | s0N |   <- OFDM symbol 0
m=1     | s10 | s11 | s12 | ... | s1N |   <- OFDM symbol 1
m=2     | s20 | s21 | s22 | ... | s2N |   <- OFDM symbol 2
 ...    | ... | ... | ... | ... | ... |
m=M-1   | sM0 | sM1 | sM2 | ... | sMN |   <- OFDM symbol M-1
        +-----+-----+-----+-----+-----+

```

### 2.2 The Channel Matrix H


For a scene with K targets, H looks like a sum of K contributions:

```
H_{m,n}  =  sum over k targets of:
               A_k * exp(j*2*pi*F_Dk*m) * exp(-j*2*pi*F_rk*n)
             + noise
```


- **A_k** is a complex number encoding how strongly target k reflects the radar signal (related to its size, material, aspect angle).
- **F_Dk** is the normalized Doppler frequency of target k. It encodes the target's velocity. It varies along the **row** direction (m = symbol index = time).
- **F_rk** is the normalized range frequency of target k. It encodes the target's distance. It varies along the **column** direction (n = subcarrier index = frequency).



### 2.4 Physical Meaning of F_r and F_D

The two frequencies in the channel matrix are:

- **F_rk = (2 * R_k / c) * Δf** — range normalized to [0, 1). A target 100 m away at Δf = 250 kHz gives F_rk ≈ 0.167. Range resolution is c/(2*N*Δf).
- **F_Dk = f_Dk * T_s** — Doppler normalized to [0, 1). A target moving at 30 m/s at 79 GHz with T_s = 5 μs gives F_Dk ≈ 0.079. Velocity resolution is λ/(2*M*T_s).

Both are **dimensionless fractions between 0 and 1** (or -0.5 to +0.5 if centered). The algorithms hunt for these two numbers for each target.

---

## 3. The Core Problem: Finding Targets in a 2D Matrix

### 3.1 FFT Limitations

**Problem 1: Quantization.** The FFT has a fixed grid of frequency bins. The accuracy is limited by the bin spacing, not by how much data you have.

```
  True target frequency: F_r = 0.178
  Nearest bin at N=32:   F_r = 0.188  (error = 0.010)
  This error DOESN'T SHRINK as you add more signal power (higher SNR)
                 ^--- This is the "error floor"
```

**Problem 2: Spectral leakage.** When a target is not exactly on a bin, its energy "leaks" into neighboring bins — creating ghost sidebands that can mask nearby weak targets. Think of shining a flashlight in a room: the beam is supposed to illuminate one spot, but light scatters everywhere, making it hard to see a dim candle nearby.

**Problem 3: The sidelobe problem.** The rectangle-shaped data window (M×N observations, abruptly ending) acts like a camera lens with a specific blur function. Every true target creates a fuzzy blob in the range-Doppler map, and close-together targets can blur into each other.

The eight algorithms in this paper are all different strategies to overcome these problems.

---

## 4. Zero-Padding and Oversampling: What They Really Do

This section is critically important. Zero-padding is the single most common "trick" applied before the FFT, and it is deeply misunderstood.

### 4.1 What Zero-Padding Is

Zero-padding means appending zeros to your data before computing the FFT.

```
Before zero-padding:        After zero-padding to M_0 rows, N_0 columns:

   32 rows                     512 rows
   32 columns                  512 columns

 +----------+               +----------+----------+
 |          |               |          |          |
 | REAL     |               | REAL     |   ZEROS  |
 | DATA     |     --->      | DATA     |          |
 | (32x32)  |               | (32x32)  | (480x512)|
 |          |               |          |          |
 +----------+               +----------+----------+
                            |          |          |
                            | ZEROS    |   ZEROS  |
                            | (480x32) |          |
                            +----------+----------+
```

In the paper, the oversampling factors are L_D = 16 and L_r = 16. So:
- M = 32 rows of real data → M_0 = 16 × 32 = **512 rows** (480 added zero rows)
- N = 32 columns of real data → N_0 = 16 × 32 = **512 columns** (480 added zero columns)

The zero-padded matrix is 512×512 = 262,144 cells, but only 32×32 = 1,024 of them contain real data. That is a 256× expansion.

### 4.2 What Zero-Padding Does NOT Do

**Zero-padding does NOT improve frequency resolution.**

This is the most important misconception to dispel.

Resolution is determined by how much *real* data you have. With M = 32 symbols, the smallest Doppler frequency difference you can resolve is 1/M = 1/32 ≈ 0.031. Zero-padding to 512 rows does not change this. Two targets closer than 1/32 in normalized Doppler will still blur together.

Think of it like a photograph: if you take a blurry picture of two nearby stars, you cannot make them sharp by enlarging the photo. Enlarging (like zero-padding) shows you the blur more clearly, but the stars are still blurred together.

### 4.3 What Zero-Padding DOES Do

**Zero-padding computes the DFT at more finely spaced frequency points.** It is an interpolation of the DFT.

Without zero-padding, the DFT evaluates the frequency spectrum at M_0 = M = 32 evenly spaced points. With zero-padding to M_0 = 512, it evaluates at 512 evenly spaced points. Same underlying function, just sampled more densely.

```
DFT without zero-padding (M=32, spacing = 1/32):

    |       |       |       |       |       |       |
    ^       ^       ^       ^       ^       ^       ^
    bins, spaced 1/32 apart

True target at F_D = 0.178 (not on any bin!)
Nearest bin at F_D = 0.188 → error = 0.010


DFT with zero-padding (M_0=512, spacing = 1/512):

  | | | | | | | | | | | | | | | | | | | | | | | | | |
  ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^ ^
  bins, spaced 1/512 apart

True target at F_D = 0.178
Nearest bin at F_D = 0.178 → error < 0.002 (much closer!)
```

By using 16× zero-padding, the bin spacing shrinks from 1/32 to 1/512 — a 16× reduction in the maximum quantization error when you read off a peak location.

### 4.4 The Error Floor

For the 2D-FFT algorithm (no refinement), the accuracy is fundamentally limited by the bin spacing:

- Without zero-padding: max error ≈ ±(1/2) × bin_spacing = ±1/(2M) in Doppler
- With 16× zero-padding: max error ≈ ±1/(2×M_0) = ±1/(2×512) — 16× better

But this error does **not decrease further** as you increase signal power (SNR). No matter how strong the signal, if the true target is between two bins, the best you can do is the nearest bin. This is the "error floor" that the paper references for the 2D-FFT.

Iterative algorithms (CLEAN, CSFDEC, etc.) overcome this floor because they perform sub-bin refinement.

### 4.5 How Zero-Padding Affects the Channel Matrix

The channel matrix before zero-padding:

```
H (32 × 32):
- Contains 32 rows of real OFDM symbol data
- Contains 32 columns of real subcarrier data
- Each complex entry is a measurement

After zero-padding to H_ZP (512 × 512):
- Same 32×32 real data in the top-left corner
- 480×32 block of zeros below the data (added OFDM symbols)
- 32×480 block of zeros to the right (added subcarriers)
- 480×480 block of zeros in bottom-right
```

When you take the 2D DFT of H_ZP, you get a 512×512 range-Doppler map. The peaks are in the same mathematical positions as without zero-padding, but they are now sampled on a finer grid, making it easier to find the true peak location precisely.

### 4.6 Summary: Resolution vs. Accuracy

| Property | Controlled by | Zero-padding effect |
|---|---|---|
| **Resolution** (can we separate two close targets?) | Amount of real data (M, N) | None — zero-padding cannot help |
| **Accuracy** (how precisely do we locate one target?) | Bin spacing for FFT-based, or refinement for iterative | Zero-padding improves FFT-based accuracy by reducing bin size |

---

## 5. The Algorithms

The eight algorithms fall into rough families based on their strategy:

```
SIMPLE          ITERATIVE CANCELLATION    SUBSPACE    MAXIMUM LIKELIHOOD    EM REFINEMENT
+--------+      +-------+  +--------+    +-------+   +------+  +-------+   +------+
| 2D-FFT |      | CLEAN |  | CSFDEC |    | MUSIC |   | MZML |  |MAP-ML |   | MZEM |
|        |      |       |  |        |    |       |   |      |  |       |   |      |
| Direct |      |Cancel |  | Closed |    |Subsp. |   |  ML  |  |  ML   |   | EM   |
| no iter|      | grid  |  |  form  |    | eig   |   |  2D  |  |  1D   |   | refin|
+--------+      +-------+  +--------+    +-------+   +------+  +-------+   +------+
 fastest                                                                      plug-in
```

### 5.1 2D-FFT

**One-line analogy:** Shine a light through a prism and look for bright spots. Simple, fast, but blurry.

**The idea:**

The channel matrix H contains 2D sinusoids. The 2D Fourier transform is exactly the tool for finding sinusoids. You take H, zero-pad it, apply the 2D FFT, square the magnitude, and you have a "range-Doppler map" — a 2D image where each bright spot is a target.

```
Steps:
  H (32x32) --(zero-pad)--> H_ZP (512x512) --(2D FFT)--> S[l,p] --(square)-->  J[l,p]

Range-Doppler map J[l,p] looks like:

  Doppler                             TARGET A
  axis (l)  .  .  .  .  .  .  .  .  [###]  .  .  .  .
            .  .  .  .  .  .  .  .  .  .  .  .  .  .
            .  .  [###] .  .  .  .  .  .  .  .  .  .   <- TARGET B
            .  .  .  .  .  .  .  .  .  .  .  .  .  .
            .  .  .  .  .  .  .  .  .  .  .  [###] .   <- TARGET C
                       -----> Range axis (p)

  Peaks = candidate targets
```

**Steps in detail:**
1. Start with H (M×N = 32×32)
2. Zero-pad to H_ZP (M_0×N_0 = 512×512)
3. Compute 2D DFT → complex spectrum S[l,p]
4. Compute power J[l,p] = |S[l,p]|²
5. Find local maxima in J — each peak above a threshold is a detected target
6. Read off frequency coordinates (F_D, F_r) of each peak from the bin index

**Strengths:**
- Extremely fast: one FFT
- No prior knowledge required (not even the number of targets K)
- Well-understood, easy to implement

**Weaknesses:**
- Error floor: accuracy limited to ±half a bin — never better even at very high SNR
- Spectral leakage: a strong target's sidelobes can bury a nearby weak target
- Cannot resolve two targets closer than 1/M (Doppler) or 1/N (range)

**Complexity:** O(M_0 × N_0 × log(M_0 × N_0)) — the FFT's natural cost.

---

### 5.2 CLEAN

**One-line analogy:** Find the brightest star in a photo, remove it, find the next brightest, repeat.

**The idea:**

CLEAN is the astronomer's classic algorithm for cleaning up telescope images corrupted by the instrument's point-spread function. Here, "spectral leakage" plays the role of the point-spread function — every real target creates a fuzzy blob of false energy around it.

CLEAN proceeds iteratively:

```
START:
  Residual = H (original channel matrix)

ITERATION 1:
  +---------+          +--------+         +-------------+
  | Residual|  -FFT->  |J[l,p]  |  find   | strongest   |
  | matrix  |          | (power |  peak   | target:     |
  |         |          | map)   |         | F_D1, F_r1  |
  +---------+          +--------+         +-------------+
                                                |
                                    subtract its contribution
                                                |
                                                v
  New Residual = Residual - A1 * 2D_sinusoid(F_D1, F_r1)

ITERATION 2:
  Same process on the NEW, cleaner residual matrix
  -> finds next strongest target

REPEAT until residual power drops below threshold.
```

**The refinement grid:**

After each coarse peak detection, CLEAN runs a refinement procedure. It evaluates the DFT on a finer, zoomed-in grid centered on the coarse estimate:

```
Coarse peak found at bin [l*, p*]:

REFINEMENT:
  Zoom Level 1: evaluate DFT at 2x finer spacing around [l*, p*]
  |___|___|___|    -> find new best
       |
  Zoom Level 2: zoom in again
   |_|_|_|        -> find new best
      |
  Zoom Level 3: zoom in again
  |.|.|.|          -> precise estimate

  Each level "zooms in" with a smaller step size.
  After N_REF iterations, sub-bin accuracy is achieved.
```

**Why CLEAN works better than 2D-FFT:**

By subtracting each target before looking for the next, CLEAN removes the leakage tails of strong targets that would otherwise hide nearby weak ones. A single 2D-FFT see all targets simultaneously, so the sidelobe from a strong target can overwhelm a weak nearby one.

**Strengths:**
- Better than 2D-FFT for multi-target scenes
- Sub-bin accuracy from refinement grid
- No need to know K in advance
- Relatively simple to implement

**Weaknesses:**
- Errors in early target estimates corrupt later cancellations
- If you remove a target at the wrong frequency, you introduce artifacts
- Accuracy is still limited by grid density in refinement

**Complexity:** Much more expensive than 2D-FFT due to multiple FFT evaluations and the refinement loops, but still manageable for small K.

---

### 5.3 CSFDEC (Complex Single Frequency Delay Estimation and Cancellation)

**One-line analogy:** Instead of searching a map for a treasure, use a compass that points directly toward it.

**The big idea:**

CLEAN searches for the best frequency on a grid — it evaluates the DFT at many candidate frequencies and picks the best. CSFDEC replaces this grid search with a **closed-form formula** that directly computes the correction needed.

This is the difference between:
- Grid search: "Is the target at F_D=0.10? At 0.11? At 0.12? ... At 0.178? Yes!"
- Closed form: "Plug in these numbers → F_D = 0.178 directly"

**How the closed-form estimator works:**

The paper uses a clever trick: if you multiply H_{m,n} by m (the row index), the effect in the frequency domain is a derivative. By comparing the DFT of the normal H with the DFT of the "m-weighted" H, you can calculate exactly how far a peak is from a bin — no grid needed.

More precisely, CSFDEC computes 13 different "modified DFTs":
- H_{m,n}^{(0,0)} = H_{m,n} (the original)
- H_{m,n}^{(3,0)} = m³ × H_{m,n} (multiplied by cube of row index)
- H_{m,n}^{(0,3)} = n³ × H_{m,n} (multiplied by cube of column index)
- ... and 10 more combinations

By comparing these DFTs at the coarse peak location, it computes polynomial coefficients that encode the sub-bin offset. The offset is then computed as a simple division (closed form!), not a search.

```
Classic grid refinement (CLEAN-style):

  Evaluate DFT at 100 candidate frequencies
  |____|____|____|____| ... |____|
  Pick the highest. Cost: 100 evaluations.

CSFDEC closed-form refinement:

  Compute 13 DFTs (fixed cost)
  Compute b = (weighted average of DFT values)
  Compute c = (another weighted average)
  Frequency offset = -c/b   <- ONE division, no search
  Cost: 13 DFTs + arithmetic (no grid search!)
```

**Cancellation in frequency domain:**

CSFDEC does cancellation differently from CLEAN. CLEAN cancels from the channel matrix H (time/frequency domain). CSFDEC cancels from the DFT spectrum directly. This avoids re-computing the DFT after each cancellation — a significant efficiency gain.

**Strengths:**
- More accurate than CLEAN because the estimator is designed for sub-bin precision
- Faster than algorithms that need grid searches in their refinement step
- Closed-form means no local optima to get stuck in

**Weaknesses:**
- More complex to implement (13 DFTs, polynomial computations)
- The closed-form derivation assumes specific signal conditions

**Complexity:** About 13× slower than a single 2D-FFT, but much faster than 2D-MUSIC or MZML.

---

### 5.4 2D-MUSIC (Multiple Signal Classification)

**One-line analogy:** Two musicians playing in different rooms cannot hear each other. MUSIC finds the frequencies where the "room" of noise is silent.

**The subspace concept:**

MUSIC is based on an elegant geometric idea. Suppose you have an M×N matrix H. Think of it as a collection of vectors in a high-dimensional space. The K target contributions span a K-dimensional "signal subspace." The noise fills the remaining (MN - K)-dimensional "noise subspace."

Crucially: **the signal subspace and the noise subspace are orthogonal** (perpendicular, in the linear algebra sense). A vector corresponding to a real target's 2D sinusoid is perfectly aligned with the signal subspace and perfectly perpendicular to the noise subspace.

```
Signal subspace:   spanned by the K steering vectors (one per target)
Noise subspace:    the perpendicular complement

          ______
         /  ^   \
        /   |    \
       /  Signal  \
      |   subspace |
      |    _______ |
      |   / Noise  ||
       \ / subspace/
        \_________/

At a TRUE target frequency:
  steering vector a(F_D, F_r)  is IN  the signal subspace
  -> PERPENDICULAR to noise subspace
  -> ||Q0^H * a||^2 is nearly ZERO

At a FALSE frequency:
  steering vector has a component in the noise subspace
  -> ||Q0^H * a||^2 is nonzero
```

**Steps:**

1. Stack the M×N channel matrix H into one long vector of length MN
2. Compute the MN×MN covariance matrix R (an outer-product average)
3. Compute the eigendecomposition of R
4. Separate eigenvalues into the K largest (signal) and MN-K smallest (noise)
5. Collect the MN-K noise eigenvectors into Q_0
6. For every candidate (F_D, F_r) on a fine grid: evaluate 1/||Q_0^H × steering_vector||²
7. This "pseudo-spectrum" has sharp peaks at the true target frequencies

**Why it achieves super-resolution:**

The FFT cannot resolve two targets closer than 1/M in Doppler because the sinusoids appear too similar over M samples. MUSIC can resolve them because the subspace structure captures the "shape" of each target's signal, not just its frequency. With enough SNR, MUSIC can find targets much closer together than the FFT resolution limit.

**The brutal cost:**

This power comes at enormous computational expense:
- Computing R: involves multiplying long MN-element vectors
- Eigendecomposition: scales as (MN)³ — cubic cost! For MN = 32×32 = 1024, that is 10⁹ operations
- Evaluating the pseudo-spectrum on a 512×512 grid: each evaluation requires matrix-vector products

**Complexity:** **352× more expensive than 2D-FFT** in the paper's simulation setting. This makes it impractical for real-time systems.

**Strengths:**
- Super-resolution: can separate targets closer than the FFT resolution limit
- High accuracy when it works

**Weaknesses:**
- Astronomically expensive (no pun intended) — 352× baseline cost
- Requires knowing K (the number of targets) to separate signal/noise eigenvalues
- Requires that the covariance matrix be estimated well (needs many snapshots)
- The (MN)³ eigendecomposition is the dominant cost and cannot be easily sped up

---

### 5.5 MZML and MAP-ML (Maximum Likelihood Methods)

**One-line analogy:** MZML = solve a 2D puzzle by trying every combination. MAP-ML = solve it row by row, then column by column.

#### MZML (Modified Zhang Maximum Likelihood)

Maximum likelihood methods directly ask: "What set of target parameters makes the observed H most probable?" They optimize a cost function that measures how well a proposed set of targets explains the data.

The MZML cost function is:

```
J_k(F_D, F_r) = "how much of the residual signal is explained
                  by target k having frequency (F_D, F_r),
                  after accounting for all OTHER targets?"
```

The "accounting for all other targets" is the crucial part. MZML uses a projection matrix that simultaneously represents all the already-estimated targets. This provides automatic leakage compensation.

**Optimization is done on a 2D shrinking grid** — same concept as CLEAN's refinement grid, but applied to the ML cost function rather than the periodogram.

**Problem:** Evaluating the 2D cost function on a grid requires searching M_0 × N_0 = 512 × 512 = 262,144 grid points. For each point, you must evaluate a matrix expression involving K×K matrix inversions. This is very expensive.

**Complexity:** **819× more expensive than 2D-FFT**.

#### MAP-ML (Modified Alternating Projections ML)

MAP-ML uses the same cost function as MZML, but replaces the 2D grid search with two 1D searches:

```
MZML: Search all 512x512 = 262,144 grid points at once
         (expensive!)

MAP-ML: 
  Step 1: Fix F_D. Scan F_r over 512 points.  -> find best F_r
           [   ][   ][   ][   ][   ][   ][   ][   ]  (N_0=512 points)
           
  Step 2: Fix F_r just found. Scan F_D over 512 points.  -> find best F_D
           [   ]
           [   ]
           [   ]
           [   ]    (M_0=512 points)
           ...

  Total: 512 + 512 = 1,024 evaluations vs 262,144
  Savings: ~256x reduction in search effort!
```

The trick is called "alternating projections" — by alternating between optimizing one variable at a time while holding the other fixed, the algorithm converges to (approximately) the joint optimum. This works well when the range and Doppler are not too strongly coupled.

**Complexity:** **183× more expensive than 2D-FFT** — much better than MZML's 819×, but still expensive.

**Common strengths (both MZML and MAP-ML):**
- Explicit leakage compensation via the projection matrix
- High accuracy in multi-target scenes
- Theoretically principled (ML optimality)

**Common weaknesses:**
- Still very expensive for real-time use
- Need a good initialization (provided by 2D-FFT)
- Requires knowing K

---

### 5.6 MWL (Modified Wax & Leshem)

**One-line analogy:** Instead of searching a 2D map, first scan the rows, then scan the columns, then fine-tune — all in the simplest possible way.

**The approach:**

MWL is the "budget" version of the ML family. It achieves similar goals as MAP-ML but avoids heavy matrix operations by working directly with the rows and columns of H rather than stacking it into a long vector.

MWL processes one target at a time. For each new target (after previous ones have been cancelled), it runs four steps:

**Step 1 — Coarse Doppler (1D search over rows):**

Treat each row of H as a time-series observation. Form an autocorrelation matrix from the rows and find the frequency that best explains them. This is a 1D search over M_0 = 512 Doppler bins.

```
H has M=32 rows. Form R = average of (row_m)*(row_m)^H.
Scan F_D over 512 bins:
  score[l] = a^H(F_D[l]) * R * a(F_D[l])   <- quadratic form
  
Pick peak -> coarse F_D estimate
```

**Step 2 — Range estimate (1D search over columns):**

Using the coarse Doppler estimate, "phase-align" the rows and sum them. The resulting N-vector looks like a single sinusoid at frequency F_r. Find that frequency.

```
Phase-align rows using coarse F_D:
  v[n] = sum_m (exp(-j*2*pi*F_D*m) * H[m,n])
         ^--- removes Doppler rotation

Now v[n] ≈ A * exp(-j*2*pi*F_r*n)  <- pure sinusoid in range

Scan F_r over N_0=512 bins -> find peak -> range estimate
```

**Step 3 — Fine Doppler (1D search):**

Now that you have a range estimate, use it to refine the Doppler estimate. The process is symmetric to step 2.

**Step 4 — Amplitude:**

With both F_D and F_r estimated, the amplitude follows from a simple projection (inner product).

**Why this is efficient:**

MWL never constructs the full MN×MN covariance matrix. It works with M×M and N×N matrices at most. Each 1D search is over a vector, not a matrix. The computational savings are dramatic.

**Complexity:** The closest of all iterative algorithms to the baseline 2D-FFT cost.

**Performance trade-off:**

MWL converges fast and is inexpensive, but is slightly less accurate than CLEAN for closely spaced targets. The 1D decomposition of a 2D problem means some information is lost.

---

### 5.7 MZEM (Modified Zhang Expectation-Maximization)

**One-line analogy:** MZEM is a "plug-in refinement" — like upgrading the engine of any car to the same new, better engine.

**What EM is:**

Expectation-Maximization (EM) is a general statistical technique for problems where you have "hidden" variables. Here, the hidden variables are the individual target contributions. You never directly observe "what target 1 contributed to H" — you only observe H, which is the sum of all targets plus noise.

**The two steps:**

**E-step (Expectation):** Estimate the individual contribution of each target to H.

For target k, blend its previous estimated contribution with the overall residual:

```
Ĥ_k^(new) = Ĥ_k^(old) + beta_k * (H_total - sum of all old contributions)
              ^--------^   ^-----^   ^----------------------------------------^
         previous guess  mix coeff   overall error (residual)

beta_k is between 0 and 1.
If beta_k=1: ignore old estimate, just use residual.
If beta_k=0: keep old estimate, ignore residual.
In practice: somewhere in between, based on relative SNR.
```

This step "distributes" the residual energy among the targets in proportion to their estimated strengths.

**M-step (Maximization):** Given the individual channel estimate Ĥ_k for target k, find the best F_D and F_r that explains it. This is just a 2D optimization on the shrinking grid — similar to MZML but applied to the separated, individual channel estimate.

**MZEM as a plug-in:**

The brilliant design of MZEM is that it can be used as a "refiner" for any other algorithm. You first run 2D-FFT, CLEAN, CSFDEC, or MWL to get initial estimates. Then you hand those estimates to MZEM, which polishes them through EM iterations.

```
FLOW:

  2D-FFT (fast, rough)  ->  (F̂_1, F̂_2, ..., F̂_K) initial estimates
                                  |
                                  v
                             MZEM refiner:
                             
  E-step: separate H into K individual channel estimates
  M-step: optimize each individual estimate
  Repeat until convergence
                                  |
                                  v
  (F̂_1, F̂_2, ..., F̂_K) refined, more accurate estimates
```

**Why EM is good for multi-target scenes:**

When targets are close together, their contributions in H overlap. A direct estimator (like reading off FFT peaks) gets confused because the peaks blur together. EM handles this gracefully: each E-step tries to "separate" the contributions, the M-step refines each separated contribution independently, and the iterations converge to a self-consistent solution where each target explains its own part of H.

**Complexity:** Base cost (whatever initializer you use) plus an extra cost per EM iteration. The EM refinement itself is comparable in cost to one pass of CLEAN or CSFDEC.

---

## 6. Algorithm Comparison Table

| Algorithm | Core Approach | Iterative? | Needs K? | Super-resolution? | Domain | Relative Cost (vs 2D-FFT) | Accuracy at High SNR |
|---|---|---|---|---|---|---|---|
| **2D-FFT** | Periodogram (spectral) | No | No | No | Freq | **1×** (baseline) | Error floor (bin limited) |
| **CLEAN** | Serial cancellation + grid refinement | Yes | No | No | Time/Freq | ~3-10× (depends on K) | Sub-bin (limited by grid) |
| **CSFDEC** | Closed-form 2D estimator + freq-domain cancel | Yes | No | No | Freq | ~13× | Very good (closed-form) |
| **2D-MUSIC** | Subspace (eigen-decomposition) | No | Yes | **Yes** | Both | **352×** | Near CRLB |
| **MZML** | ML on 2D shrinking grid | Yes | Yes | No | Both | **819×** | Near CRLB |
| **MAP-ML** | ML with alternating 1D searches | Yes | Yes | No | Both | **183×** | Near CRLB |
| **MWL** | Serial 1D searches, time-domain | Yes | No | No | Time | ~2-5× | Good, slightly below CLEAN |
| **MZEM** | EM refinement plug-in | Yes | Yes | No | Both | Base + ~CLEAN | Near CRLB when converged |

**CRLB = Cramér-Rao Lower Bound:** the theoretical minimum possible estimation error given the amount of data and noise level. An algorithm that reaches the CRLB cannot be improved without more data.

### Complexity Breakdown (from paper's Scenario 3)

```
  2D-FFT   [=] 1× (baseline, fastest)
  MWL      [==] ~2× (closest to baseline)
  CLEAN    [====] ~5× (rough estimate, depends on K & iterations)
  CSFDEC   [=============] ~13× 
  MAP-ML   [=============... 183 bars ...] 183×
  2D-MUSIC [=============... 352 bars ...] 352×
  MZML     [=============... 819 bars ...] 819×

  2D-MUSIC's eigendecomposition alone costs ~ (MN)^3 ≈ 10^9 operations.
```

### When to Use What

**Use 2D-FFT when:**
- Real-time processing required and targets are well-separated
- Low complexity is the priority
- Accuracy within ±half a bin is sufficient

**Use CLEAN or MWL when:**
- Moderate improvement over 2D-FFT needed without huge cost increase
- Targets may be unevenly spaced in range-Doppler
- Sub-bin accuracy needed at reasonable cost

**Use CSFDEC when:**
- Best accuracy-per-compute-cost is needed
- Multiple targets expected, moderate to high SNR

**Use 2D-MUSIC when:**
- Targets are closely spaced (need super-resolution)
- Computation cost is not a constraint
- K is known or can be estimated from the eigenvalue spectrum

**Use MZML/MAP-ML when:**
- ML optimality is required
- Good initial estimates available (from 2D-FFT)
- Time permits the high cost

**Use MZEM as a plug-in refiner when:**
- You are already running any other algorithm
- You want to squeeze out extra accuracy from a given initialization

---

## 7. Key Takeaways

### 7.1 The Channel Matrix is the Foundation

Everything starts with H — the M×N matrix obtained by dividing received OFDM symbols by transmitted ones. This clean division strips away the transmitted data and leaves only the channel's fingerprint. Every algorithm in this paper operates on H or its DFT.

### 7.2 Targets Are 2D Sinusoids

Each target contributes one 2D complex sinusoid to H. The frequency of that sinusoid along the row direction encodes the target's velocity. The frequency along the column direction encodes range. This turns radar target detection into a pure math problem: find the 2D frequencies of the sinusoids in a noisy matrix.

### 7.3 Zero-Padding Interpolates, Does Not Resolve

Adding zeros to H before the FFT makes the DFT bins finer — it evaluates the spectrum at more points. This reduces the quantization error when reading off peak locations. It does NOT improve resolution (the ability to separate two nearby targets). Resolution is fixed by M and N.

Specifically: with 16× zero-padding, the bin size shrinks 16×, making peak-finding 16× more precise for grid-based algorithms. But two targets closer than 1/M ≈ 0.031 in normalized Doppler still cannot be separated by any FFT-based method.

### 7.4 Iterative Cancellation Beats Leakage

When you detect and remove targets one by one (CLEAN, CSFDEC, MZML, MWL), each cancellation step reduces leakage. The next target is then easier to find because it is no longer buried under the sidelobes of stronger ones. This serial cancellation strategy is what lets iterative algorithms outperform the single-shot 2D-FFT.

### 7.5 Refinement Overcomes the Error Floor

Grid-based peak finding is always limited by bin size. Refinement procedures (zooming in, closed-form correction, EM iterations) push accuracy well below the bin limit toward the fundamental noise-limited CRLB. Whether this matters depends on your application: for many practical scenarios, bin-size accuracy is already sufficient, making 2D-FFT a perfectly good choice.

### 7.6 There Is No Free Lunch

The algorithms with the best accuracy (2D-MUSIC: 352× cost, MZML: 819× cost) are orders of magnitude more expensive than 2D-FFT. The art of radar signal processing is choosing the right trade-off for your application: available compute budget, required accuracy, target scene complexity, and update rate requirements.

For most practical OFDM radar scenarios with a modest number of well-separated targets, CLEAN or CSFDEC offer a good middle ground — significantly better accuracy than 2D-FFT at a cost that remains manageable (13× or less).

### 7.7 The Practical Design Space

```
      HIGH
        |
  Accuracy            2D-MUSIC
        |     MZML
        |             MAP-ML
        |  CSFDEC
        |       CLEAN   MZEM (plug-in)
        |    MWL
        |
        | 2D-FFT
        |
      LOW +---------------------------------> HIGH
                     Complexity
```

The goal of this paper is to characterize where each algorithm falls in this space, so system designers can pick the right tool for their application.

---

*End of guide. For the original mathematical derivations, precise simulation parameters, and full numerical results, refer to the original paper: Mirabella et al., "Deterministic Signal Processing Techniques for OFDM-Based Radar Sensing: An Overview," IEEE Access 2023.*
