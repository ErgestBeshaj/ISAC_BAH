#!/usr/bin/env python3
"""OFDM Radar Algorithms – 4-slide deck, white background, system overviews."""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
import os

# ── Palette ────────────────────────────────────────────────────────────────────
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
BLACK      = RGBColor(0x00, 0x00, 0x00)
DARK_BLUE  = RGBColor(0x1F, 0x4E, 0x79)
MED_BLUE   = RGBColor(0x2E, 0x75, 0xB6)
LITE_BLUE  = RGBColor(0xBD, 0xD7, 0xEE)
SKY        = RGBColor(0xDF, 0xED, 0xF9)
ORANGE     = RGBColor(0xC5, 0x5A, 0x11)
LITE_ORG   = RGBColor(0xFF, 0xEA, 0xD0)
GREEN      = RGBColor(0x1F, 0x7A, 0x4E)
LITE_GRN   = RGBColor(0xD5, 0xF0, 0xE5)
PURPLE     = RGBColor(0x70, 0x30, 0xA0)
LITE_PUR   = RGBColor(0xEC, 0xDC, 0xF8)
RED        = RGBColor(0xC0, 0x00, 0x00)
LITE_RED   = RGBColor(0xFF, 0xE0, 0xE0)
GRAY       = RGBColor(0xF2, 0xF2, 0xF2)
MID_GRAY   = RGBColor(0xBF, 0xBF, 0xBF)
DARK_GRAY  = RGBColor(0x40, 0x40, 0x40)
SLATE      = RGBColor(0x60, 0x60, 0x60)

# ── Helpers ────────────────────────────────────────────────────────────────────

prs = Presentation()
prs.slide_width  = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def box(slide, text, L, T, W, H,
        fill=GRAY, txt=DARK_GRAY, fs=9, bold=False,
        border=MID_GRAY, bw=0.75, italic=False, halign=PP_ALIGN.CENTER,
        shape_type=5):  # 5 = rounded rect
    s = slide.shapes.add_shape(shape_type, Inches(L), Inches(T),
                               Inches(W), Inches(H))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.color.rgb = border
    s.line.width = Pt(bw)
    tf = s.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = halign
    r = p.add_run()
    r.text = text
    r.font.size = Pt(fs)
    r.font.color.rgb = txt
    r.font.bold = bold
    r.font.italic = italic
    return s


def tb(slide, text, L, T, W, H,
       txt=DARK_GRAY, fs=10, bold=False,
       halign=PP_ALIGN.LEFT, italic=False):
    t = slide.shapes.add_textbox(Inches(L), Inches(T), Inches(W), Inches(H))
    tf = t.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = halign
    r = p.add_run()
    r.text = text
    r.font.size = Pt(fs)
    r.font.color.rgb = txt
    r.font.bold = bold
    r.font.italic = italic
    return t


def title_bar(slide, text):
    box(slide, text, 0.0, 0.0, 13.333, 0.62,
        fill=DARK_BLUE, txt=WHITE, fs=20, bold=True,
        border=DARK_BLUE, shape_type=1)


def arrow_down(slide, cx, y_top, y_bot, color=MID_GRAY):
    try:
        c = slide.shapes.add_connector(
            1, Inches(cx), Inches(y_top), Inches(cx), Inches(y_bot))
        c.line.color.rgb = color
        c.line.width = Pt(1.2)
    except Exception:
        pass


def arrow_right(slide, x1, x2, cy, color=MID_GRAY):
    try:
        c = slide.shapes.add_connector(
            1, Inches(x1), Inches(cy), Inches(x2), Inches(cy))
        c.line.color.rgb = color
        c.line.width = Pt(1.5)
    except Exception:
        pass


def vflow(slide, steps, x, y0, w, h, gap=0.06, cx=None):
    """Draw a vertical sequence of boxes with downward arrows."""
    if cx is None:
        cx = x + w / 2
    for i, (text, fill, txt_c) in enumerate(steps):
        yi = y0 + i * (h + gap)
        box(slide, text, x, yi, w, h, fill=fill, txt=txt_c, fs=8)
        if i < len(steps) - 1:
            arrow_down(slide, cx, yi + h, yi + h + gap)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 1 – System Model
# ══════════════════════════════════════════════════════════════════════════════
s1 = prs.slides.add_slide(BLANK)
title_bar(s1, "  OFDM-JCAS System Model & Problem Formulation")

# ── pipeline row ──────────────────────────────────────────────────────────────
py = 0.78          # pipeline top
ph = 0.80          # box height
pw = 1.75          # box width
xs = [0.25, 2.20, 4.15, 6.10, 8.05, 10.35]
pipeline = [
    ("OFDM TX\nFrame s_{m,n}\n[M×N symbols]",   LITE_BLUE, DARK_BLUE),
    ("RF Channel\nK moving\ntargets",            GRAY,      DARK_GRAY),
    ("OFDM RX\n+DFT per\nsymbol",               LITE_BLUE, DARK_BLUE),
    ("Channel Est.\nĤ_{m,n}\n= R_{m,n}/s_{m,n}", MED_BLUE,  WHITE),
    ("ALGORITHM\n(select one\nof 8)",            ORANGE,    WHITE),
    ("Estimates\nR̂_k, v̂_k\nÂ_k",             LITE_GRN,  GREEN),
]
for i, ((txt, fill, tc), x) in enumerate(zip(pipeline, xs)):
    box(s1, txt, x, py, pw, ph, fill=fill, txt=tc, fs=8.5,
        bold=(i in [3, 4]))
    if i < len(pipeline) - 1:
        arrow_right(s1, x + pw, xs[i + 1], py + ph / 2,
                    color=DARK_BLUE if i == 3 else MID_GRAY)

# sub-label under channel box
tb(s1, "↕  Doppler shift f_{D_k} = 2v_k f_c/c\n↔  Delay τ_k = 2R_k/c",
   xs[1] - 0.05, py + ph + 0.02, 2.2, 0.5, txt=SLATE, fs=7.5, italic=True)

# ── channel matrix equation ───────────────────────────────────────────────────
box(s1,
    "Ĥ_{m,n}  =  Σ_{k=0}^{K-1}  A_k · exp(j2π F_{D_k} m) · exp(−j2π F_{r_k} n)  +  W_{m,n}",
    0.25, 1.85, 8.75, 0.60,
    fill=SKY, txt=DARK_BLUE, fs=12.5, bold=True, border=MED_BLUE, bw=1.5)

# ── insight bullets ───────────────────────────────────────────────────────────
bullet_text = (
    "•  Each target ↔ one 2D complex sinusoid in Ĥ   (F_{D_k} along rows m, F_{r_k} along cols n)\n"
    "•  Goal: recover  {F_{D_k}, F_{r_k}, A_k}  for k = 0,…,K−1  →  range R̂_k, velocity v̂_k\n"
    "•  8 algorithms reviewed — all indirect methods operating on Ĥ_{m,n}"
)
tb(s1, bullet_text, 0.25, 2.55, 8.75, 0.90, txt=DARK_GRAY, fs=9.5)

# ── definitions row ───────────────────────────────────────────────────────────
defs = [
    ("F_{r_k}  =  (2R_k/c)·Δf\n[norm. range freq.]",   LITE_BLUE, DARK_BLUE),
    ("F_{D_k}  =  f_{D_k}·T_s\n[norm. Doppler freq.]",  LITE_BLUE, DARK_BLUE),
    ("F_r ∈ [0, 1)\nF_D ∈ [−½, ½)",                     GRAY,      DARK_GRAY),
]
dx = [0.25, 3.10, 5.95]
for (dt, df, dc), dxi in zip(defs, dx):
    box(s1, dt, dxi, 3.55, 2.65, 0.60, fill=df, txt=dc, fs=9)

# ── parameters table ─────────────────────────────────────────────────────────
params = [
    ("Parameter", "Value", True),
    ("Subcarriers  N",   "32  (256 in S2b)", False),
    ("Symbols  M",       "32",               False),
    ("Δf",               "250 kHz",          False),
    ("T_s",              "5 μs",             False),
    ("f_c",              "79 GHz",           False),
    ("Oversamp. L_D, L_r", "16, 16",         False),
    ("M₀ × N₀",         "512 × 512",         False),
    ("R_bin",            "18.7 m",           False),
    ("v_bin",            "12 m/s",           False),
]
tx0, ty0, tw, th = 9.25, 0.72, 3.85, 0.43
for i, (lbl, val, hdr) in enumerate(params):
    fc = DARK_BLUE if hdr else (GRAY if i % 2 == 0 else WHITE)
    tc2 = WHITE if hdr else DARK_GRAY
    box(s1, lbl, tx0,        ty0 + i * th, 2.50, th,
        fill=fc, txt=tc2, fs=8, bold=hdr, shape_type=1)
    box(s1, val, tx0 + 2.50, ty0 + i * th, 1.35, th,
        fill=fc, txt=tc2, fs=8, bold=hdr, shape_type=1)

# footer
tb(s1, "Mirabella et al., IEEE Access 2023  |  SISO colocated radar  |  M = N = 32, N_REF = 5 refinement iterations",
   0.25, 7.12, 12.9, 0.30, txt=SLATE, fs=7.5, italic=True)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 2 – FFT-Based Algorithms
# ══════════════════════════════════════════════════════════════════════════════
s2 = prs.slides.add_slide(BLANK)
title_bar(s2, "  FFT-Based Algorithms: 2D-FFT  ·  CLEAN  ·  CSFDEC")

CW = 3.95        # column width
CX = [0.22, 4.37, 8.52]   # left edges of columns
CC = [x + CW / 2 for x in CX]

# ── column header bars ────────────────────────────────────────────────────────
headers2 = [
    ("2D-FFT\n(Two-Dimensional Periodogram)", MED_BLUE),
    ("CLEAN\n(Iterative Serial Cancellation)", ORANGE),
    ("CSFDEC\n(Freq.-Domain Cancellation + Closed-Form Refine)", DARK_BLUE),
]
for (ht, hc), cx in zip(headers2, CX):
    box(s2, ht, cx, 0.68, CW, 0.65,
        fill=hc, txt=WHITE, fs=10.5, bold=True, border=hc)

# ── 2D-FFT flowchart ──────────────────────────────────────────────────────────
fft_flow = [
    ("INPUT\nĤ_{m,n}  [M×N]",                               LITE_BLUE, DARK_BLUE),
    ("Zero-pad  →  M₀×N₀\n(L_D=L_r=16;  M₀=N₀=512)",      GRAY,      DARK_GRAY),
    ("2D DFT (DSFT)\nS[l,p] = (1/MN) ΣΣ Ĥ_{m,n} e^{…}",   LITE_BLUE, DARK_BLUE),
    ("Range-Doppler Map\nJ[l,p] = |S[l,p]|²",               MED_BLUE,  WHITE),
    ("Find K̂ local maxima\n(l̂_k, p̂_k)  →  F̂_D, F̂_r",    LITE_BLUE, DARK_BLUE),
    ("Amplitude estimate\nÂ = L_D·L_r·S[l̂, p̂]",           GRAY,      DARK_GRAY),
    ("OUTPUT  {F̂_{D_k}, F̂_{r_k}, Â_k}",                   LITE_GRN,  GREEN),
]
vflow(s2, fft_flow, CX[0] + 0.1, 1.40, CW - 0.2, 0.62, gap=0.05, cx=CC[0])
tb(s2, "⚠  Accuracy FLOORS at high SNR\n    (limited by bin size 1/M₀, 1/N₀)",
   CX[0] + 0.1, 6.66, CW - 0.2, 0.55, txt=RED, fs=8, italic=True)

# ── CLEAN flowchart ───────────────────────────────────────────────────────────
clean_flow = [
    ("INPUT  Ĥ_{m,n}[0] = Ĥ_{m,n}  |  k=0",               LITE_BLUE, DARK_BLUE),
    ("LOOP k = 0,1,…,K̂−1",                                  ORANGE,    WHITE),
    ("Compute J_k[l,p] = |S_k[l,p]|²\n(2D-FFT on residual)", LITE_BLUE, DARK_BLUE),
    ("Detect peak  (l̂_k, p̂_k)\n→ F̂_{D_k}, F̂_{r_k}",       MED_BLUE,  WHITE),
    ("Threshold  |Â_k| < T_CLEAN?\n→ STOP (false target)",   GRAY,      DARK_GRAY),
    ("Cancel:\nĤ[k+1] = Ĥ[k] − Â_k a_m(F̂_D) a_n(−F̂_r)",   ORANGE,    WHITE),
    ("Refinement (N_REF iters)\n↳ shrinking grid → finer est.", MED_BLUE, WHITE),
    ("OUTPUT  {F̂_{D_k}, F̂_{r_k}, Â_k}",                    LITE_GRN,  GREEN),
]
vflow(s2, clean_flow, CX[1] + 0.1, 1.40, CW - 0.2, 0.54, gap=0.04, cx=CC[1])
tb(s2, "↺  No prior K needed  |  CT ≈ 2.3×",
   CX[1] + 0.1, 6.66, CW - 0.2, 0.55, txt=ORANGE, fs=8)

# ── CSFDEC flowchart ──────────────────────────────────────────────────────────
csfdec_flow = [
    ("INPUT  Ĥ_{m,n}  |  L_D, L_r, N_it, N_REF",                      LITE_BLUE, DARK_BLUE),
    ("Zero-pad  →  Ĥ^ZP  [M₀×N₀]\nCompute 13 weighted DFTs\nỸ_{k₁,k₂} = DSFT[m^k₁n^k₂ Ĥ^ZP]", LITE_BLUE, DARK_BLUE),
    ("Coarse peak from |Ỹ_{0,0}|²\n→ F̂_Dc, F̂_rc",                   MED_BLUE,  WHITE),
    ("Poly coeff. b_Ω, c_Ω from {Ỹ}\n→ Ω̂ = −c_Ω/b_Ω  (closed form!)",GRAY,     DARK_GRAY),
    ("Iterative refine (N_it steps)\nF̂_D⁽ⁱ⁾ = F̂_D⁽ⁱ⁻¹⁾ + Ω̂⁽ⁱ⁾/2π\n(no grid search!)", DARK_BLUE, WHITE),
    ("Freq.-domain cancellation\nSubtract tone from {Ỹ_{k₁,k₂}}\nRepeat for next target", ORANGE, WHITE),
    ("OUTPUT  {F̂_{D_k}, F̂_{r_k}, Â_k}",                              LITE_GRN,  GREEN),
]
vflow(s2, csfdec_flow, CX[2] + 0.1, 1.40, CW - 0.2, 0.61, gap=0.04, cx=CC[2])
tb(s2, "★  Closed-form refinement — no grid search\n    CT ≈ 13×  (N_it=20, I_D=I_r=7)",
   CX[2] + 0.1, 6.66, CW - 0.2, 0.55, txt=DARK_BLUE, fs=8)

# complexity footer
box(s2, "Complexity (Scenario S3, relative CT):   2D-FFT = 1×   |   CLEAN ≈ 2.3×   |   CSFDEC ≈ 13×",
    0.0, 7.18, 13.333, 0.32,
    fill=DARK_BLUE, txt=WHITE, fs=9, bold=False, border=DARK_BLUE, shape_type=1)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 3 – Subspace & ML Algorithms
# ══════════════════════════════════════════════════════════════════════════════
s3 = prs.slides.add_slide(BLANK)
title_bar(s3, "  Subspace & ML-Based Algorithms: 2D-MUSIC  ·  MZML  ·  MAP-ML  ·  MWL  ·  MZEM")

N3 = 5
CW3 = 2.50
GAP3 = 0.067
TOT = N3 * CW3 + (N3 - 1) * GAP3
LFT = (13.333 - TOT) / 2
CX3 = [LFT + i * (CW3 + GAP3) for i in range(N3)]
CC3 = [x + CW3 / 2 for x in CX3]

hdr3 = [
    ("2D-MUSIC",                    PURPLE),
    ("MZML\n(Zhang ML)",            DARK_BLUE),
    ("MAP-ML\n(Alt. Projection)",   MED_BLUE),
    ("MWL\n(Wax & Leshem)",         GREEN),
    ("MZEM\n(EM Refiner)",          ORANGE),
]
for (ht, hc), cx in zip(hdr3, CX3):
    box(s3, ht, cx, 0.68, CW3, 0.62,
        fill=hc, txt=WHITE, fs=10, bold=True, border=hc)

SH = 0.545   # step height
SG = 0.05    # step gap
Y0 = 1.38

# 2D-MUSIC
vflow(s3, [
    ("INPUT  Ĥ_{m,n}\n⚠ Requires K̂",              LITE_PUR, PURPLE),
    ("Vectorise:\nh̄ = vec(Ĥ)  [(MN)×1]",           GRAY,     DARK_GRAY),
    ("Covariance:\nR = (1/MN) H̄·H̄ᴴ\n[(MN)×(MN)]", LITE_PUR, PURPLE),
    ("Eigendecompose R\nNoise subspace Q₀\n[(MN)×(MN−K̂)]", PURPLE, WHITE),
    ("Pseudo-spectrum\nP[l,p] = ‖Q₀ᴴM̄[l,p]‖⁻²\nfor all (l,p)", LITE_PUR, PURPLE),
    ("Find K̂ peaks\n(super-resolution!)", PURPLE, WHITE),
    ("OUTPUT  F̂_D, F̂_r", LITE_GRN, GREEN),
], CX3[0] + 0.06, Y0, CW3 - 0.12, SH, SG, CC3[0])
tb(s3, "⚠ ~352×\nC_e ≈ (MN)³ ≈ 10⁹ FLOPs\nMemory: (MN)² complex",
   CX3[0] + 0.06, Y0 + 7*(SH+SG), CW3 - 0.12, 0.50, txt=RED, fs=7.5)

# MZML
vflow(s3, [
    ("INIT: 2D-FFT\n→ {F̂_D⁽⁰⁾, F̂_r⁽⁰⁾}",            LITE_BLUE, DARK_BLUE),
    ("FOR k = 0,…,K̂−1\n(N_REF iterations)",             DARK_BLUE, WHITE),
    ("Build M̃_k from all\nother targets' steering\nvectors → P_k projection", LITE_BLUE, DARK_BLUE),
    ("2D grid maximize:\nargmax |H̃ᴴ P_k H̃|\nover grid T_D⁽ⁱ⁾×T_r⁽ⁱ⁾", DARK_BLUE, WHITE),
    ("Update Â_k\n← closed-form formula", GRAY, DARK_GRAY),
    ("Shrink grid\n(next refinement step)", LITE_BLUE, DARK_BLUE),
    ("OUTPUT  {F̂_D, F̂_r, Â}", LITE_GRN, GREEN),
], CX3[1] + 0.06, Y0, CW3 - 0.12, SH, SG, CC3[1])
tb(s3, "⚠ ~819×\nN_REF·8M₀N₀K²M²N²",
   CX3[1] + 0.06, Y0 + 7*(SH+SG), CW3 - 0.12, 0.50, txt=RED, fs=7.5)

# MAP-ML
vflow(s3, [
    ("INIT: 2D-FFT\n→ {F̂_D⁽⁰⁾, F̂_r⁽⁰⁾}",                   LITE_BLUE, DARK_BLUE),
    ("FOR k = 0,…,K̂−1\n(N_REF iterations)",                   MED_BLUE,  WHITE),
    ("Build M̃_k, P_k\n(same as MZML)",                        LITE_BLUE, DARK_BLUE),
    ("1D search over F̃_r\n(fix F̂_D, N₀ evals)\n→ F̂_r⁽ⁱ⁾",  MED_BLUE,  WHITE),
    ("1D search over F̃_D\n(fix F̂_r, M₀ evals)\n→ F̂_D⁽ⁱ⁾",  MED_BLUE,  WHITE),
    ("Update Â_k",                                             GRAY,      DARK_GRAY),
    ("OUTPUT  {F̂_D, F̂_r, Â}",                                LITE_GRN,  GREEN),
], CX3[2] + 0.06, Y0, CW3 - 0.12, SH, SG, CC3[2])
tb(s3, "✓ ~183×  (4.5× less than MZML)\n2×1D replaces 1×2D search",
   CX3[2] + 0.06, Y0 + 7*(SH+SG), CW3 - 0.12, 0.50, txt=GREEN, fs=7.5)

# MWL
vflow(s3, [
    ("INPUT  Ĥ_{m,n}[0]",                                        LITE_GRN, GREEN),
    ("1D: Coarse Doppler\nargmax aᴴ(F_D)R[k]a(F_D)\nR[k] = (1/N)ΣĥĥH", GREEN, WHITE),
    ("1D: Range\nv̂_k = matched filter\np̂_k = argmax ‖aᴴ(F_r)v̂_k‖²", LITE_GRN, GREEN),
    ("1D: Fine Doppler\nargmax ‖aᴴ(F_D)B̂(F̂_r)‖²",              GREEN,    WHITE),
    ("Amplitude Â_k\n(closed form)",                             LITE_GRN, GREEN),
    ("Cancel contribu-\ntion; k ← k+1",                         GRAY,     DARK_GRAY),
    ("OUTPUT  {F̂_D, F̂_r, Â}",                                   LITE_GRN, GREEN),
], CX3[3] + 0.06, Y0, CW3 - 0.12, SH, SG, CC3[3])
tb(s3, "✓ ~1.35×  BEST accuracy/FLOP\nOnly 1D searches — no 2D grid",
   CX3[3] + 0.06, Y0 + 7*(SH+SG), CW3 - 0.12, 0.50, txt=GREEN, fs=7.5)

# MZEM
vflow(s3, [
    ("INIT: 2D-FFT\n→ {F̂_D⁽⁰⁾, F̂_r⁽⁰⁾}",                         LITE_BLUE, DARK_BLUE),
    ("FOR k = 0,…,K̂−1\n(N_REF iters)",                             ORANGE,    WHITE),
    ("E-STEP\nĤ_k⁽ⁱ⁾ = Ĥ_k⁽ⁱ⁻¹⁾ + β_k·[H̃ − ΣĤ_k⁽ⁱ⁻¹⁾]\n(mixing coeff β_k ∈[0,1])", LITE_ORG, DARK_GRAY),
    ("M-STEP\n2D grid search on\nJ_EM_k(F̃_D, F̃_r)\nover shrinking grid", ORANGE, WHITE),
    ("Update Â_k",                                                  GRAY,      DARK_GRAY),
    ("Shrink grid\n(next refinement)",                              LITE_ORG,  DARK_GRAY),
    ("OUTPUT  {F̂_D, F̂_r, Â}",                                      LITE_GRN,  GREEN),
], CX3[4] + 0.06, Y0, CW3 - 0.12, SH, SG, CC3[4])
tb(s3, "⚠ ~1518×  (most expensive)\nUsed as add-on EM refiner",
   CX3[4] + 0.06, Y0 + 7*(SH+SG), CW3 - 0.12, 0.50, txt=RED, fs=7.5)

box(s3, "Relative CT (S3):   2D-MUSIC ≈ 352×   |   MZML ≈ 819×   |   MAP-ML ≈ 183×   |   MWL ≈ 1.35×   |   MZEM ≈ 1518×",
    0.0, 7.18, 13.333, 0.32,
    fill=DARK_BLUE, txt=WHITE, fs=9, border=DARK_BLUE, shape_type=1)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 4 – Comparison Table + Key Results
# ══════════════════════════════════════════════════════════════════════════════
s4 = prs.slides.add_slide(BLANK)
title_bar(s4, "  Algorithm Comparison: Complexity · Accuracy · Selection Guide")

# ── main comparison table ─────────────────────────────────────────────────────
rows = [
    # (Algorithm, Family, Complexity O(·), Rel.CT, RMSE floor, K̂ needed?, When to use)
    ("Algorithm",   "Family",       "Complexity  O(·)",                     "Rel. CT",  "RMSE floor\n(high SNR)",      "Needs K̂?", "Recommended scenario"),
    ("2D-FFT",      "FFT",          "M₀N₀ log₂(M₀N₀)",                     "1×",       "YES — grid limited",          "No",        "Real-time baseline"),
    ("CLEAN",       "FFT",          "K·MN·M₀N₀",                           "~2.3×",    "No (refinement)",             "No",        "Multi-target, moderate cost"),
    ("CSFDEC",      "FFT",          "13·M₀N₀log₂ + K²·N_it",              "~13×",     "No (closed-form refine)",     "No",        "High single-target accuracy"),
    ("2D-MUSIC",    "Subspace",     "(MN)³  (eigendecomp.)",                "~352×",    "No — super-resolution",       "YES",       "Closely spaced, offline"),
    ("MZML",        "ML",           "N_REF·8M₀N₀(K̂²+K̂)M²N²",             "~819×",    "Near CRLB",                   "YES",       "Maximum accuracy, no budget"),
    ("MAP-ML",      "ML",           "N_REF·8(M₀+N₀)(K̂²+K̂)M²N²",          "~183×",    "Near CRLB",                   "YES",       "High accuracy, 4.5× < MZML"),
    ("MWL",         "ML / 1D",      "M²(6N+8M₀) + 8N₀N + 30M₀M",         "~1.35×",   "Small floor (close targets)", "No",        "Best accuracy-per-FLOP"),
    ("MZEM",        "ML + EM",      "N₂DFFT + K̂·(C_H+C_M̃+C_J+C_A)",       "~1518×",   "Near CRLB",                   "YES",       "EM add-on refiner"),
]
col_widths = [1.20, 1.10, 2.70, 0.82, 1.88, 0.82, 2.75]
col_lefts  = [0.05]
for cw in col_widths[:-1]:
    col_lefts.append(col_lefts[-1] + cw)
row_h = 0.490

for i, row in enumerate(rows):
    for j, (cell, cw, cl) in enumerate(zip(row, col_widths, col_lefts)):
        is_hdr = (i == 0)
        fill = DARK_BLUE if is_hdr else (GRAY if i % 2 == 1 else WHITE)
        tc   = WHITE if is_hdr else DARK_GRAY
        bld  = is_hdr

        # colour-code Relative CT column (j==3)
        if not is_hdr and j == 3:
            v = cell.strip()
            if any(x in v for x in ["819", "1518", "352"]):
                fill, tc = LITE_RED, RED
            elif any(x in v for x in ["1×", "1.35"]):
                fill, tc = LITE_GRN, GREEN
            elif "2.3" in v:
                fill, tc = RGBColor(0xFF,0xFD,0xD0), RGBColor(0x80,0x50,0x00)

        # colour-code RMSE floor column (j==4)
        if not is_hdr and j == 4:
            if "YES" in cell:
                fill, tc = LITE_RED, RED
            elif "CRLB" in cell or cell.startswith("No"):
                fill, tc = LITE_GRN, GREEN

        box(s4, cell, cl, 0.68 + i * row_h, cw, row_h,
            fill=fill, txt=tc, fs=8, bold=bld, shape_type=1)

# ── key insight box ───────────────────────────────────────────────────────────
box(s4,
    "Key result (Scenario S4 — closely spaced targets, SNR = 0 dB):  "
    "CLEAN, CSFDEC, MZEM converge in ~3 refinement iterations.  "
    "MWL achieves lowest CT but slightly higher RMSE on tightly spaced targets.  "
    "At high SNR (S1), all iterative methods approach the CRLB; 2D-FFT floors at ~0.1 m / 0.1 m/s.",
    0.05, 5.18, 13.23, 0.72,
    fill=SKY, txt=DARK_BLUE, fs=9.5, border=MED_BLUE, bw=1.2)

# ── selection guide ───────────────────────────────────────────────────────────
tb(s4, "SELECTION GUIDE", 0.05, 5.99, 13.23, 0.30,
   txt=DARK_BLUE, fs=10, bold=True)

guide = [
    ("Real-time / embedded",    "MWL  or  2D-FFT",      "CT ≈ 1–1.35×; MWL adds cancellation at near-zero extra cost"),
    ("Multi-target, low cost",  "CLEAN  or  MWL",       "CT ≈ 1.35–2.3×; serial cancellation removes leakage"),
    ("Best range accuracy",     "CSFDEC  or  MAP-ML",   "Closed-form / alt.-projection refinement → near CRLB"),
    ("Super-resolution needed", "2D-MUSIC",             "Sub-bin separation; requires known K̂; pay 352× cost"),
    ("Maximum accuracy offline","MZML  or  MAP-ML",     "MAP-ML is 4.5× cheaper than MZML with similar RMSE"),
]
gx = [0.05, 2.80, 5.60, 9.05]
gw = [2.70, 2.75, 3.40, 4.23]
gh = 0.33
gy0 = 6.30
for i, (scen, alg, note) in enumerate(guide):
    fills_row = [GRAY if i%2==0 else WHITE]*4
    box(s4, scen, gx[0], gy0+i*gh, gw[0], gh, fill=fills_row[0], txt=DARK_GRAY, fs=8, shape_type=1)
    box(s4, alg,  gx[1], gy0+i*gh, gw[1], gh, fill=MED_BLUE,   txt=WHITE,     fs=8, bold=True, shape_type=1)
    box(s4, note, gx[2], gy0+i*gh, gw[2]+gw[3], gh, fill=fills_row[2], txt=DARK_GRAY, fs=8, shape_type=1)

tb(s4, "Mirabella et al., IEEE Access 2023  |  Simulations: N=M=32, Δf=250 kHz, T_s=5 μs, f_c=79 GHz, L_D=L_r=16",
   0.05, 7.22, 13.23, 0.25, txt=SLATE, fs=7.5, italic=True)


# ── Save ───────────────────────────────────────────────────────────────────────
out = "/Users/beshaj.e/Documents/Projects/ofdm/OFDM_Radar_Algorithms.pptx"
prs.save(out)
size = os.path.getsize(out)
print(f"Saved: {out}")
print(f"Slides: {len(prs.slides)}  |  Size: {size:,} bytes  ({size//1024} KB)")
