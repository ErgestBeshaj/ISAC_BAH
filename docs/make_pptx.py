"""
Generate OFDM_Radar_Algorithms.pptx — Professional dark-theme presentation
for PhD-level radar/signal processing researchers.
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
import copy

# ── Colour palette ─────────────────────────────────────────────────────────────
C_BG       = RGBColor(0x0D, 0x1B, 0x2A)   # dark navy background
C_CODE_BG  = RGBColor(0x1A, 0x2E, 0x40)   # slightly lighter bg for code blocks
C_TEAL     = RGBColor(0x00, 0xB4, 0xD8)   # heading / accent
C_ORANGE   = RGBColor(0xFF, 0x6B, 0x35)   # highlight numbers
C_WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
C_LGRAY    = RGBColor(0xE0, 0xE0, 0xE0)   # body text
C_ROW_ALT  = RGBColor(0x1A, 0x2E, 0x40)   # alternate table row
C_HDR_TBL  = RGBColor(0x00, 0x7A, 0x99)   # table header (darker teal)

# ── Slide dimensions (16:9 widescreen) ─────────────────────────────────────────
W  = Inches(13.333)
H  = Inches(7.5)

def new_prs():
    prs = Presentation()
    prs.slide_width  = W
    prs.slide_height = H
    return prs


# ── Core helpers ───────────────────────────────────────────────────────────────

def blank_slide(prs):
    """Return a new blank slide (layout index 6)."""
    return prs.slides.add_slide(prs.slide_layouts[6])


def add_bg(slide):
    """Full-slide navy rectangle, sent to back."""
    from pptx.util import Emu
    sp = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        0, 0, W, H
    )
    sp.fill.solid()
    sp.fill.fore_color.rgb = C_BG
    sp.line.fill.background()   # no border
    # send to back
    sp._element.getparent().remove(sp._element)
    slide.shapes._spTree.insert(2, sp._element)
    return sp


def add_rect(slide, x, y, w, h, fill_color, line=False):
    """Coloured rectangle, optionally with no line."""
    sp = slide.shapes.add_shape(1, x, y, w, h)
    sp.fill.solid()
    sp.fill.fore_color.rgb = fill_color
    if not line:
        sp.line.fill.background()
    return sp


def add_textbox(slide, text, x, y, w, h,
                font_name="Calibri", font_size=13,
                bold=False, italic=False,
                color=C_LGRAY, align=PP_ALIGN.LEFT,
                word_wrap=True, line_spacing=None):
    """Single-run text box."""
    txBox = slide.shapes.add_textbox(x, y, w, h)
    tf = txBox.text_frame
    tf.word_wrap = word_wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name  = font_name
    run.font.size  = Pt(font_size)
    run.font.bold  = bold
    run.font.color.rgb = color
    if line_spacing:
        from pptx.util import Pt as P
        from pptx.oxml.ns import qn
        import lxml.etree as etree
        pPr = p._pPr
        if pPr is None:
            pPr = p._p.get_or_add_pPr()
        lnSpc = etree.SubElement(pPr, qn('a:lnSpc'))
        spcPts = etree.SubElement(lnSpc, qn('a:spcPts'))
        spcPts.set('val', str(int(line_spacing * 100)))
    return txBox


def add_title(slide, text, y=Inches(0.15), h=Inches(0.65)):
    """Teal bold title bar across the top."""
    x = Inches(0.3)
    w = Inches(12.73)
    # underline bar
    add_rect(slide, x, y + h - Inches(0.04), w, Inches(0.04), C_TEAL)
    tb = add_textbox(slide, text, x, y, w, h,
                     font_name="Calibri", font_size=28,
                     bold=True, color=C_TEAL, align=PP_ALIGN.LEFT)
    return tb


def add_code_block(slide, lines, x, y, w, h, font_size=9):
    """
    Monospaced code block: dark bg rectangle + text frame.
    'lines' is a list of strings (one per line).
    """
    # background rect
    add_rect(slide, x, y, w, h, C_CODE_BG)
    # text box on top
    txBox = slide.shapes.add_textbox(
        x + Inches(0.07), y + Inches(0.05),
        w - Inches(0.14), h - Inches(0.10)
    )
    tf = txBox.text_frame
    tf.word_wrap = False

    for i, line in enumerate(lines):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = line
        run.font.name  = "Courier New"
        run.font.size  = Pt(font_size)
        run.font.color.rgb = C_WHITE
    return txBox


def add_bullets(slide, items, x, y, w, h,
                font_size=12, title=None, title_color=C_TEAL):
    """
    Bullet list.  items: list of str (use '  ' prefix for indent).
    If title is given, first line is coloured differently.
    """
    txBox = slide.shapes.add_textbox(x, y, w, h)
    tf = txBox.text_frame
    tf.word_wrap = True
    first = True
    if title:
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = title
        run.font.name  = "Calibri"
        run.font.size  = Pt(font_size + 1)
        run.font.bold  = True
        run.font.color.rgb = title_color
        first = False

    for item in items:
        if first:
            p = tf.paragraphs[0]
            first = False
        else:
            p = tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = item
        run.font.name  = "Calibri"
        run.font.size  = Pt(font_size)
        run.font.color.rgb = C_LGRAY
    return txBox


def add_table(slide, headers, rows, x, y, w, h,
              col_widths=None, row_height=Inches(0.38), font_size=11):
    """
    Add a styled table.
    headers: list of str
    rows:    list of list of str
    col_widths: list of Emu or None (auto-distribute)
    """
    ncols = len(headers)
    nrows = len(rows) + 1  # +1 for header
    table = slide.shapes.add_table(nrows, ncols, x, y, w, h).table

    # set column widths
    if col_widths:
        for i, cw in enumerate(col_widths):
            table.columns[i].width = cw
    else:
        cw = w // ncols
        for i in range(ncols):
            table.columns[i].width = cw

    # row heights
    for r in range(nrows):
        table.rows[r].height = row_height

    def style_cell(cell, text, bg, fg=C_WHITE, bold=False, fs=font_size, align=PP_ALIGN.LEFT):
        cell.fill.solid()
        cell.fill.fore_color.rgb = bg
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = align
        run = p.add_run()
        run.text = text
        run.font.name  = "Calibri"
        run.font.size  = Pt(fs)
        run.font.bold  = bold
        run.font.color.rgb = fg

    # header row
    for c, hdr in enumerate(headers):
        style_cell(table.cell(0, c), hdr, C_HDR_TBL,
                   fg=C_WHITE, bold=True, fs=font_size)

    # data rows
    for r, row in enumerate(rows):
        bg = C_ROW_ALT if r % 2 == 0 else C_BG
        for c, val in enumerate(row):
            style_cell(table.cell(r + 1, c), val, bg,
                       fg=C_LGRAY, fs=font_size - 1)

    return table


# ══════════════════════════════════════════════════════════════════════════════
#  SLIDE BUILDERS
# ══════════════════════════════════════════════════════════════════════════════

def slide01_title(prs):
    """Slide 1 — Title slide"""
    sl = blank_slide(prs)
    add_bg(sl)

    # Teal top stripe
    add_rect(sl, 0, 0, W, Inches(0.08), C_TEAL)
    # Orange bottom stripe
    add_rect(sl, 0, H - Inches(0.08), W, Inches(0.08), C_ORANGE)

    # Main title
    tb = sl.shapes.add_textbox(Inches(0.6), Inches(1.5), Inches(12.1), Inches(1.6))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = "Deterministic Signal Processing for OFDM-Based Radar Sensing"
    run.font.name = "Calibri"; run.font.size = Pt(36)
    run.font.bold = True; run.font.color.rgb = C_WHITE

    # Subtitle
    tb2 = sl.shapes.add_textbox(Inches(0.6), Inches(3.2), Inches(12.1), Inches(0.8))
    tf2 = tb2.text_frame; tf2.word_wrap = True
    p2 = tf2.paragraphs[0]; p2.alignment = PP_ALIGN.CENTER
    run2 = p2.add_run()
    run2.text = "Algorithm Overview: FFT, Subspace, and ML Methods"
    run2.font.name = "Calibri"; run2.font.size = Pt(22)
    run2.font.color.rgb = C_TEAL

    # Separator line
    add_rect(sl, Inches(2.0), Inches(4.1), Inches(9.3), Inches(0.04), C_ORANGE)

    # Reference
    tb3 = sl.shapes.add_textbox(Inches(0.6), Inches(4.3), Inches(12.1), Inches(0.5))
    tf3 = tb3.text_frame
    p3 = tf3.paragraphs[0]; p3.alignment = PP_ALIGN.CENTER
    run3 = p3.add_run()
    run3.text = "Based on Mirabella et al., IEEE Access 2023"
    run3.font.name = "Calibri"; run3.font.size = Pt(14)
    run3.font.italic = True; run3.font.color.rgb = C_LGRAY

    # Audience line
    tb4 = sl.shapes.add_textbox(Inches(0.6), Inches(5.0), Inches(12.1), Inches(0.5))
    tf4 = tb4.text_frame
    p4 = tf4.paragraphs[0]; p4.alignment = PP_ALIGN.CENTER
    run4 = p4.add_run()
    run4.text = "Audience: PhD Researchers  |  Focus: Complexity–Accuracy Trade-offs"
    run4.font.name = "Calibri"; run4.font.size = Pt(13)
    run4.font.color.rgb = C_ORANGE


def slide02_system_model(prs):
    """Slide 2 — OFDM-JCAS System Model"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "OFDM-JCAS System Model")

    bullets = [
        "•  SISO colocated radar; TX knows all symbols sₘ,ₙ",
        "•  M = 32 OFDM symbols, N = 32 subcarriers (N = 256 in one scenario)",
        "•  Δf = 250 kHz,  Tₛ = 5 μs,  fₑ = 79 GHz",
        "•  K point targets: amplitude Aₖ, range Rₖ, radial velocity vₖ",
        "•  Normalized range freq.: F_{r_k} = (2Rₖ/c)Δf ∈ [0, 1)",
        "•  Normalized Doppler freq.: F_{D_k} = f_{D_k} Tₛ ∈ [−½, ½)",
        "•  Range bin: R_bin = c / (2NΔf) = 18.7 m",
        "•  Velocity bin: v_bin = λ / (2MTₛ) = 12 m/s",
    ]
    add_bullets(sl, bullets, Inches(0.4), Inches(0.95), Inches(7.5), Inches(4.5),
                font_size=13)

    # Channel matrix equation box
    eq_lines = [
        "  Channel matrix equation:",
        "",
        "  Ĥₘ,ₙ  =  Σₖ  Aₖ · exp(j2π F_{D_k} m) · exp(−j2π F_{r_k} n)  +  Wₘ,ₙ",
        "",
        "  where:",
        "    Aₖ  = complex amplitude of k-th target",
        "    F_{D_k} = normalized Doppler frequency",
        "    F_{r_k} = normalized range frequency",
        "    Wₘ,ₙ  = additive noise term",
    ]
    add_code_block(sl, eq_lines, Inches(8.1), Inches(0.95), Inches(4.9), Inches(4.5),
                   font_size=10)

    add_textbox(sl, "Received / Transmitted ratio removes known symbols → isolates channel",
                Inches(0.4), Inches(5.6), Inches(12.5), Inches(0.5),
                font_size=11, italic=True, color=C_ORANGE)


def slide03_problem_formulation(prs):
    """Slide 3 — 2D Harmonic Retrieval"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "Problem Formulation: 2D Harmonic Retrieval")

    bullets = [
        "•  After dividing received by transmitted:",
        "     Ĥₘ,ₙ  =  Rₘ,ₙ / sₘ,ₙ",
        "",
        "•  Channel model in terms of steering vectors:",
        "     Ĥₘ,ₙ  =  Σₖ  Aₖ aₘ(F_{D_k}) aₙ(−F_{r_k})  +  W̃ₘ,ₙ",
        "",
        "•  Steering vectors:",
        "     aₘ(F_D) = exp(j2π F_D m)",
        "     aₙ(F_r) = exp(−j2π F_r n)",
        "",
        "•  Goal: estimate {F_{D_k}, F_{r_k}, Aₖ} for k = 0, …, K−1",
        "",
        "•  This is a 2D spectral estimation problem",
        "     Each target = one 2D complex sinusoid",
        "",
        "•  Oversampling factors: L_D = L_r = 16",
        "     →  M₀ = L_D · M = 512,  N₀ = L_r · N = 512",
    ]
    add_bullets(sl, bullets, Inches(0.4), Inches(0.95), Inches(8.0), Inches(6.0),
                font_size=13)

    key_box = [
        "  Key insight:",
        "",
        "  Ĥ  has a RANK-K structure in the",
        "  absence of noise.",
        "",
        "  Each column (row) is a weighted",
        "  sum of K complex sinusoids.",
        "",
        "  ⇒ 2D spectral analysis tools apply",
        "     directly.",
        "",
        "  CRLB provides the lower bound on",
        "  estimation variance.",
    ]
    add_code_block(sl, key_box, Inches(8.5), Inches(0.95), Inches(4.5), Inches(5.5),
                   font_size=10)


def slide04_taxonomy(prs):
    """Slide 4 — Algorithm Taxonomy"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "Algorithm Taxonomy")

    # Column headers
    col_x = [Inches(0.3), Inches(4.5), Inches(8.7)]
    col_w = Inches(3.9)
    col_h = Inches(5.0)
    col_y = Inches(1.0)

    col_titles = ["FFT-Based", "Subspace-Based", "ML-Based"]
    col_colors = [C_TEAL, C_ORANGE, RGBColor(0x7B, 0xC8, 0xA4)]
    col_items = [
        [
            "  • 2D-FFT (periodogram)",
            "    Baseline algorithm",
            "",
            "  • CLEAN",
            "    Iterative cancellation",
            "",
            "  • CSFDEC",
            "    Freq.-domain cancellation",
            "    + closed-form refinement",
        ],
        [
            "  • 2D-MUSIC",
            "    Multiple Signal Classification",
            "    Super-resolution capable",
            "    Requires K̂ a priori",
            "",
            "  (2D-ESPRIT not analyzed",
            "   in this paper)",
        ],
        [
            "  • MZML",
            "    Modified Zhang ML",
            "",
            "  • MAP-ML",
            "    Alternating Projection",
            "",
            "  • MWL",
            "    Modified Wax & Leshem",
            "",
            "  • MZEM",
            "    EM refinement",
        ],
    ]

    for i in range(3):
        # Header bar
        add_rect(sl, col_x[i], col_y, col_w, Inches(0.45), col_colors[i])
        add_textbox(sl, col_titles[i],
                    col_x[i] + Inches(0.1), col_y + Inches(0.05),
                    col_w - Inches(0.2), Inches(0.38),
                    font_name="Calibri", font_size=16, bold=True,
                    color=C_BG if i < 2 else C_BG)
        # Body
        add_rect(sl, col_x[i], col_y + Inches(0.45), col_w, col_h, C_CODE_BG)
        add_bullets(sl, col_items[i],
                    col_x[i] + Inches(0.1), col_y + Inches(0.5),
                    col_w - Inches(0.2), col_h - Inches(0.15),
                    font_size=12)

    # Bottom note
    add_textbox(sl,
                "⚠  All are indirect methods — require prior channel estimate (colocated radar)\n"
                "⚠  None requires knowing K a priori except 2D-MUSIC and ML methods (which use K̂)",
                Inches(0.3), Inches(6.3), Inches(12.7), Inches(0.9),
                font_size=11, color=C_ORANGE, italic=True)


def _pseudocode_slide(prs, title, code_lines, props_title, props_items):
    """
    Generic 60/40 pseudocode slide.
    code_lines: list of strings
    props_items: list of strings for the right panel
    """
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, title)

    # Left 60%: code block
    lx, ly = Inches(0.3), Inches(0.92)
    lw, lh = Inches(7.9), Inches(6.3)
    add_code_block(sl, code_lines, lx, ly, lw, lh, font_size=8.5)

    # Right 40%: properties
    rx, ry = Inches(8.45), Inches(0.92)
    rw, rh = Inches(4.6), Inches(6.3)
    add_rect(sl, rx, ry, rw, rh, C_CODE_BG)

    txBox = sl.shapes.add_textbox(rx + Inches(0.1), ry + Inches(0.1),
                                   rw - Inches(0.2), rh - Inches(0.2))
    tf = txBox.text_frame
    tf.word_wrap = True

    # Title line
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = props_title
    run.font.name = "Calibri"; run.font.size = Pt(13)
    run.font.bold = True; run.font.color.rgb = C_TEAL

    for item in props_items:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.LEFT
        run2 = p2.add_run()
        run2.text = item
        run2.font.name = "Calibri"
        if item.startswith("►") or item.startswith("★"):
            run2.font.size = Pt(11.5)
            run2.font.color.rgb = C_ORANGE
        elif item.startswith("•"):
            run2.font.size = Pt(11)
            run2.font.color.rgb = C_LGRAY
        else:
            run2.font.size = Pt(10.5)
            run2.font.color.rgb = C_LGRAY

    return sl


def slide05_2dfft(prs):
    code = [
        "INPUT:  Ĥₘ,ₙ  [M×N]",
        "        Oversampling factors L_D, L_r",
        "",
        "1. Zero-pad Ĥ to size M₀ × N₀",
        "        M₀ = L_D · M,  N₀ = L_r · N",
        "",
        "2. Compute 2D DFT:",
        "        S[l,p] = (1/MN) Σₘ Σₙ Ĥₘ,ₙ",
        "                         · exp(−j2π F_D[l] m)",
        "                         · exp( j2π F_r[p] n)",
        "        F_D[l] = l/M₀ − 1/2",
        "        F_r[p] = p/N₀",
        "",
        "3. Form range-Doppler map:",
        "        J[l,p] = |S[l,p]|²",
        "",
        "4. Find K̂ local maxima of J[l,p]",
        "        → (l̂ₖ, p̂ₖ) for k=0,…,K̂−1",
        "",
        "5. Estimate frequencies:",
        "        F̂_{D_k} = F_D[l̂ₖ],  F̂_{r_k} = F_r[p̂ₖ]",
        "",
        "6. Estimate amplitude:",
        "        Â = L_D L_r · S[l̂, p̂]",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}, Âₖ}",
    ]
    props = [
        "",
        "• Complexity:",
        "   O(M₀ N₀ log₂(M₀ N₀) + K̂(M₀ N₀))",
        "",
        "• FLOP estimate (M₀=N₀=512, K̂ targets):",
        "   N ≈ 512·512·log₂(512²) + K̂·512²",
        "     ≈ 2.36×10⁶ + 262K·K̂ FLOPs",
        "",
        "• No refinement → accuracy floors at",
        "   grid resolution 1/M₀, 1/N₀",
        "",
        "• Spectral leakage: energy from one",
        "   target spreads to neighbors",
        "",
        "• BASELINE: all other algorithms",
        "   initialize from 2D-FFT",
        "",
        "★ At high SNR: accuracy BOUNDED",
        "   by bin size (not noise-limited)",
    ]
    _pseudocode_slide(prs, "2D-FFT (Two-Dimensional Periodogram)", code,
                      "Key Properties", props)


def slide06_clean(prs):
    code = [
        "INPUT:  Ĥₘ,ₙ[0] = Ĥₘ,ₙ",
        "",
        "INIT:   k = 0",
        "",
        "LOOP (k = 0, 1, …, K̂−1):",
        "",
        "  1. COST:    Jₖ[l,p] = |Sₖ[l,p]|²",
        "              Sₖ uses Ĥₘ,ₙ[k] instead of Ĥₘ,ₙ",
        "",
        "  2. DETECT:  (l̂ₖ, p̂ₖ) = argmaxₗ,ₚ Jₖ[l,p]",
        "              F̂_{D_k} = F_D[l̂ₖ],  F̂_{r_k} = F_r[p̂ₖ]",
        "              Âₖ = L_D L_r · Sₖ[l̂ₖ, p̂ₖ]",
        "",
        "  3. THRESHOLD: if |Âₖ| < T_CLEAN → STOP",
        "",
        "  4. CANCEL:",
        "     Ĥₘ,ₙ[k+1] = Ĥₘ,ₙ[k]",
        "               − Âₖ aₘ(F̂_{D_k}) aₙ(−F̂_{r_k})",
        "",
        "  k ← k+1",
        "",
        "REFINEMENT (N_REF iters on shrinking grid):",
        "  Re-estimate each target on finer grid",
        "  Grid step shrinks as δ_X/i each iteration",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}, Âₖ},  k=0,…,K̂−1",
    ]
    props = [
        "",
        "• Complexity:",
        "   O(Ñ_{CL}(M₀,N₀) + N_REF Ñ_{CL}(M̃₀,Ñ₀))",
        "",
        "• Ñ_{CL} = K[MN(6M₀N₀+15)",
        "          + 2M₀N₀(M+N)]",
        "",
        "• Relative to 2D-FFT: ~2.3× CT (S3)",
        "",
        "• Does NOT require prior K",
        "   (threshold-based stopping)",
        "",
        "• Error accumulation across",
        "   iterations → refinement critical",
        "",
        "• Effective on well-spaced targets;",
        "   struggles with closely spaced",
        "",
        "★ Time-domain cancellation →",
        "   different leakage profile than",
        "   freq.-domain methods",
    ]
    _pseudocode_slide(prs, "CLEAN (Iterative Serial Cancellation)", code,
                      "Key Properties", props)


def slide07_csfdec(prs):
    code = [
        "INPUT:  Ĥₘ,ₙ,  L_D, L_r,  N_it,  N_REF",
        "",
        "INIT:",
        "  1. Zero-pad Ĥ → Ĥ^{ZP} (size M₀×N₀)",
        "     Ĥ^{ZP}_{k1,k2}: elem (m,n) = m^k1 n^k2 Ĥₘ,ₙ",
        "  2. Compute 13 moment matrices:",
        "     Ỹ_{k1,k2} = DSFT[Ĥ^{ZP}_{k1,k2}]",
        "     for (k1,k2)∈{(0,3),(3,0),(3,3),(0,2),…}",
        "  3. (l̂⁻°⁾,p̂⁻°⁾) = argmax |Ỹ_{0,0}[l,p]|²",
        "  4. Coarse: F̂_Dc=F_D[l̂⁻°⁾],  F̂_rc=F_r[p̂⁻°⁾]",
        "  5. Compute poly coefficients b_Ω, c_Ω, b_Δ, c_Δ",
        "     from {Ỹ_{k1,k2}(F̂_Dc, F̂_rc)}",
        "  6. Ω̂⁻°⁾ = −c_Ω/b_Ω,  Δ̂⁻°⁾ = −c_Δ/b_Δ  ← closed form!",
        "  7. F̂_D⁻°⁾ = F̂_Dc + Ω̂⁻°⁾/(2π)",
        "     F̂_r⁻°⁾ = F̂_rc + Δ̂⁻°⁾/(2π)",
        "",
        "ITERATE (i = 1,…,N_it):",
        "  Update Ω̂⁻ⁱ⁾, Δ̂⁻ⁱ⁾ using",
        "    {Ỹ_{k1,k2}(F̂_D⁻ⁱ⁻¹⁾, F̂_r⁻ⁱ⁻¹⁾)}",
        "  F̂_D⁻ⁱ⁾ = F̂_D⁻ⁱ⁻¹⁾ + Ω̂⁻ⁱ⁾/(2π)",
        "  F̂_r⁻ⁱ⁾ = F̂_r⁻ⁱ⁻¹⁾ + Δ̂⁻ⁱ⁾/(2π)",
        "",
        "SERIAL CANCELLATION (freq. domain):",
        "  Cancel detected tone from {Ỹ_{k1,k2}}",
        "  Repeat for next target",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}, Âₖ}",
    ]
    props = [
        "",
        "• Complexity:",
        "   O(13 M₀N₀ log₂(M₀N₀)",
        "     + K² N_REF N_it · 13 I_D I_r)",
        "",
        "• I_D = I_r = 7 (barycentric",
        "   interpolation order)",
        "",
        "• Relative to 2D-FFT: ~13× CT (S3)",
        "",
        "• No grid search in refinement",
        "   (closed-form polynomial residuals)",
        "",
        "• Cancellation in freq. domain →",
        "   different leakage behavior than",
        "   CLEAN",
        "",
        "• Strong accuracy on single and",
        "   multiple well-spaced targets",
        "",
        "★ Unique: 13 moment matrices",
        "   computed once → reused across",
        "   all iterations",
    ]
    _pseudocode_slide(prs, "CSFDEC (Complex Single Freq. Delay Estimation & Cancellation)",
                      code, "Key Properties", props)


def slide08_music(prs):
    code = [
        "INPUT:  Ĥₘ,ₙ  [M×N],  K̂ (required!),  M₀, N₀",
        "",
        "1. Vectorize: h̄ = vec(Ĥ)  [(MN)×1]",
        "",
        "2. Sample covariance:",
        "        R = (1/MN) · H̅ · H̅^H   [(MN)×(MN)]",
        "",
        "3. Eigendecompose R:",
        "        R = U Λ U^H",
        "",
        "4. Noise subspace:",
        "        Q₀ = [eigenvectors of (MN−K̂) smallest eigenvalues]",
        "        Size: (MN) × (MN−K̂)",
        "",
        "5. Form steering matrix M̅[l,p]  [(MN)×(MN)]:",
        "        element (m,n) = aₘ(F_D[l]) · aₙ(−F_r[p])",
        "",
        "6. Pseudo-spectrum:",
        "        P_MUSIC[l,p] = ‖Q₀^H · M̅[l,p]‖⁻²",
        "        for l=0,…,M₀−1,  p=0,…,N₀−1",
        "",
        "7. Detect K̂ highest local maxima of P_MUSIC",
        "        → F̂_{D_k} = F_D[l̂ₖ],  F̂_{r_k} = F_r[p̂ₖ]",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}},  k=0,…,K̂−1",
    ]
    props = [
        "",
        "• Complexity: O(N_MUSIC)",
        "   C_R = 10(MN)² + 2MN − 2",
        "   C_e ≈ (MN)³  [dominant!]",
        "   C_P = M₀N₀(8(MN)²+MN)",
        "",
        "• N=M=32: MN=1024",
        "   C_e ≈ 10⁹ FLOPs",
        "",
        "• Relative to 2D-FFT: ~352× CT",
        "",
        "• Requires prior K̂",
        "",
        "• Super-resolution: can resolve",
        "   sub-bin-spaced targets",
        "",
        "• Memory: (MN)² = 1024²",
        "   = 10⁶ complex entries",
        "   ≈ 16 MB (complex128)",
        "",
        "★ Excluded from N=256 scenario",
        "   due to memory requirements",
        "   [(256·32)² = 67M entries]",
    ]
    _pseudocode_slide(prs, "2D-MUSIC (Multiple Signal Classification)", code,
                      "Key Properties", props)


def slide09_mzml(prs):
    code = [
        "INPUT:  Ĥₘ,ₙ,  K̂,  N_REF",
        "        Init from 2D-FFT: {F̂_{D_k}⁻°⁾, F̂_{r_k}⁻°⁾}",
        "",
        "ITERATE (i = 1,…,N_REF):",
        "  FOR k = 0,…,K̂−1:",
        "",
        "    1. Build M̃ₖ^{(i)}  [(MN)×K̂]:",
        "       Steering vectors of ALL targets",
        "       except k, using current estimates",
        "       M̃ₖ^{(i)} = [M₀^{(i-1)},…,M_{k-1}^{(i-1)},",
        "                   M_{k+1}^{(i-1)},…,M_{K̂}^{(i)}]",
        "       (last column uses current-iter est.)",
        "",
        "    2. Projection matrix:",
        "       Pₖ^{(i)}(F̃_D, F̃_r) =",
        "         M̃ₖ^{(i)} (M̃ₖ^{(i)H} M̃ₖ^{(i)})⁻¹ M̃ₖ^{(i)H}",
        "",
        "    3. 2D cost maximization over grid",
        "       T_D^{(i)} × T_r^{(i)}:",
        "       (F̂_{D_k}^{(i)}, F̂_{r_k}^{(i)}) =",
        "         argmax_{F̃_D,F̃_r} |H̃^H Pₖ^{(i)} H̃|",
        "",
        "    4. Amplitude update:",
        "       Âₖ^{(i)} = (M̃ₖ^{(i)H}M̃ₖ^{(i)})⁻¹ M̃ₖ^{(i)H} H̃",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}, Âₖ}",
    ]
    props = [
        "",
        "• Complexity:",
        "   O(N_MZML) =",
        "   N_REF · 8M₀N₀(K̂²+K̂)M²N²",
        "",
        "• Relative to 2D-FFT: ~819× CT",
        "",
        "• 2D search per target per iter",
        "   → most expensive ML method",
        "",
        "• Achieves accuracy comparable",
        "   to 2D-MUSIC at similar cost",
        "",
        "• Requires K̂; initialized from",
        "   2D-FFT grid search",
        "",
        "• K² scaling: quadratic growth",
        "   with number of targets",
        "",
        "★ Full 2D grid: M₀×N₀ = 512²",
        "   = 262,144 evaluations per",
        "   target per iteration",
    ]
    _pseudocode_slide(prs, "MZML — Modified Zhang Maximum Likelihood", code,
                      "Key Properties", props)


def slide10_mapml(prs):
    code = [
        "INPUT:  same as MZML",
        "        Same cost Jₖ^{(i)} as MZML",
        "",
        "KEY DIFFERENCE: Replace 2D optimization",
        "  with two sequential 1D optimizations",
        "",
        "ITERATE (i = 1,…,N_REF):",
        "  FOR k = 0,…,K̂−1:",
        "",
        "    1. Build M̃ₖ^{(i)} (same as MZML)",
        "       Build Pₖ^{(i)} (same as MZML)",
        "",
        "    2. Fix F̂_{D_k}^{(i-1)}, search over F̃_r:",
        "       F̂_{r_k}^{(i)} =",
        "         argmax_{F̃_r ∈ T_r^{(i)}}",
        "           |Jₖ^{(i)}(F̂_{D_k}^{(i-1)}, F̃_r)|",
        "                       ↑ 1D search (N₀ evals)",
        "",
        "    3. Fix F̂_{r_k}^{(i)}, search over F̃_D:",
        "       F̂_{D_k}^{(i)} =",
        "         argmax_{F̃_D ∈ T_D^{(i)}}",
        "           |Jₖ^{(i)}(F̃_D, F̂_{r_k}^{(i)})|",
        "                       ↑ 1D search (M₀ evals)",
        "",
        "    4. Amplitude update (same as MZML)",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}, Âₖ}",
    ]
    props = [
        "",
        "• Complexity:",
        "   O(N_MAP-ML) =",
        "   N_REF·8(M₀+N₀)(K̂²+K̂)M²N²",
        "",
        "• 2D → two 1D grids:",
        "   512×512 → 512+512 = 1024",
        "   evals (256× fewer)",
        "",
        "• Relative to 2D-FFT: ~183× CT",
        "   vs. ~819× for MZML",
        "",
        "• Same initialization and cost",
        "   function as MZML",
        "",
        "• Slight accuracy loss vs MZML",
        "   in some scenarios",
        "",
        "• Still quadratic in K̂",
        "   (K̂²+K̂ term preserved)",
        "",
        "★ Best accuracy-to-cost ratio",
        "   among the 2D ML methods",
    ]
    _pseudocode_slide(prs, "MAP-ML — Modified Alternating Projection ML", code,
                      "Key Properties", props)


def slide11_mwl(prs):
    code = [
        "INPUT:  Ĥₘ,ₙ,  N_REF",
        "        Ĥₘ,ₙ[0] = Ĥₘ,ₙ",
        "",
        "ITERATE (k = 0, 1, …, K̂−1):",
        "",
        "  1. COARSE DOPPLER (1D spectral):",
        "     R[k] = (1/N) Σₙ ĥₙ[k] ĥₙ[k]^H   [M×M]",
        "     ĥₙ[k] = n-th column of Ĥ[k]",
        "     l̂ₖ = argmax_{l∈S_{M₀}} a^H(F_D[l]) R[k] a(F_D[l])",
        "     F̃_{D_k} = F_D[l̂ₖ]",
        "",
        "  2. RANGE ESTIMATE (1D):",
        "     v̂ₖ[n] = [a^H(F̃_{D_k}) Ĥ_{m,n}[k]]^T",
        "              a^H(F̃_{D_k}) H_n[k]",
        "     p̂ₖ = argmax_p ‖a^H(−F_r[p]) v̂ₖ‖²",
        "     F̃_{r_k} = F_r[p̂ₖ]",
        "",
        "  3. FINE DOPPLER (1D):",
        "     B̂ₘ(F̃_{r_k}) = [Σₙ Ĥₘ,ₙ[k] aₙ*(−F̃_{r_k})]",
        "                   · Ĉ⁻¹(F̃_{r_k})",
        "     l̂ₖ = argmax_l ‖a^H(F_D[l]) B̂(F̃_{r_k})‖²",
        "",
        "  4. AMPLITUDE:",
        "     Âₖ = ‖a(F̂_{D_k})‖⁻² a^H(F̂_{D_k}) B̂(F̂_{r_k})",
        "",
        "  5. CANCEL:",
        "     Ĥₘ,ₙ[k+1] = Ĥₘ,ₙ[k]",
        "               − Âₖ aₘ(F̂_{D_k}) aₙ(−F̂_{r_k})",
        "",
        "REFINEMENT (N_REF iters, shrinking grid)",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}, Âₖ}",
    ]
    props = [
        "",
        "• Complexity:",
        "   O(Ñ_MW(M₀,N₀)",
        "     + K N_REF Ñ_MW(M̃₀,Ñ₀))",
        "",
        "• Ñ_MW = M²(6N+8M₀)+30MN",
        "           + 8N₀N+30M₀M",
        "",
        "• Relative to 2D-FFT: ~1.35× CT",
        "   CLOSEST of all iterative methods",
        "",
        "• Only 1D optimizations",
        "   → no 2D search",
        "",
        "• Does NOT require knowing K",
        "   (threshold-based stopping)",
        "",
        "• Slightly worse accuracy than",
        "   CLEAN on closely spaced targets",
        "",
        "★ Best accuracy-per-FLOP ratio",
        "   across all algorithms studied",
    ]
    _pseudocode_slide(prs, "MWL — Modified Wax & Leshem", code,
                      "Key Properties", props)


def slide12_mzem(prs):
    code = [
        "INPUT:  Ĥₘ,ₙ,  K̂,  N_REF",
        "        Init: {F̂_{D_k}⁻°⁾, F̂_{r_k}⁻°⁾} from 2D-FFT",
        "",
        "ITERATE (i = 1,…,N_REF):",
        "  FOR k = 0,…,K̂−1:",
        "",
        "    ── E-STEP (Expectation) ───────────────",
        "    Reconstruct k-th target channel contrib.:",
        "",
        "    Ĥₖ^{(i)} = Ĥₖ^{(i-1)}",
        "              + βₖ^{(i)} · [H̃ − Σ_{k'} Ĥ_{k'}^{(i-1)}]",
        "              ↑ mix prev. estimate with residual",
        "    βₖ^{(i)} ∈ [0,1]: mixing coefficient",
        "    H̃ = vec(Ĥₘ,ₙ)  [(MN)×1]",
        "    Typical: βₖ = 1/K̂  (uniform)",
        "",
        "    ── M-STEP (Maximization) ─────────────",
        "    2D grid search (shrinking, same as CLEAN):",
        "",
        "    (F̂_{D_k}^{(i)}, F̂_{r_k}^{(i)}) =",
        "      argmax_{(F̃_D,F̃_r)} J_EM_k^{(i)}(F̃_D,F̃_r)",
        "",
        "    J_EM_k^{(i)} = (1/MN)‖(M̃ₖ^{(i)})^H Ĥₖ^{(i)}‖²",
        "",
        "    Amplitude:",
        "    Âₖ^{(i)} = (1/MN)(M̃ₖ^{(i)H}M̃ₖ^{(i)})⁻¹ M̃ₖ^{(i)H} Ĥₖ^{(i)}",
        "",
        "OUTPUT: {F̂_{D_k}, F̂_{r_k}, Âₖ}",
    ]
    props = [
        "",
        "• Complexity:",
        "   N_MZEM = N_{2D-FFT} + N_EM",
        "   N_EM = K̂(2(K̂+2)MN",
        "         + 6MNM₀N₀ + 8MNM₀N₀",
        "         + 4M₀N₀ + 8MN)",
        "",
        "• Relative to 2D-FFT: ~1518× CT",
        "   MOST EXPENSIVE overall",
        "",
        "• Used as refiner on top of",
        "   2D-FFT estimates",
        "",
        "• EM mixing naturally handles",
        "   closely spaced targets",
        "",
        "• βₖ coefficients: uniform βₖ=1/K̂",
        "   is typical; tuning improves",
        "   convergence",
        "",
        "★ Unique: E-step residual mixing",
        "   separates overlapping targets",
        "   better than hard cancellation",
    ]
    _pseudocode_slide(prs, "MZEM — Modified Zhang Expectation-Maximization", code,
                      "Key Properties", props)


def slide13_complexity(prs):
    """Slide 13 — Complexity Summary Table"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "Complexity Summary (Table 2 — N=M=32, L_D=L_r=16)")

    headers = ["Algorithm", "Complexity Order O(·)", "Relative CT vs 2D-FFT (S3)"]
    rows = [
        ["2D-FFT",   "M₀N₀ log₂(M₀N₀) + K̂(M₀N₀)",                          "1×  (baseline)"],
        ["MWL",      "Ñ_MW(M₀,N₀) + KN_REF Ñ_MW(M̃₀,Ñ₀)",                  "~1.35×"],
        ["CLEAN",    "Ñ_CL(M₀,N₀) + N_REF Ñ_CL(M̃₀,Ñ₀)",                  "~2.3×"],
        ["CSFDEC",   "13 M₀N₀ log₂(M₀N₀) + K²N_REF N_it·13I_DI_r",             "~13×"],
        ["MAP-ML",   "N_REF·8(M₀+N₀)(K̂²+K̂)M²N²",                        "~183×"],
        ["2D-MUSIC", "C_R + C_e + C_P ≈ (MN)³",                                  "~352×"],
        ["MZML",     "N_REF·8M₀N₀(K̂²+K̂)M²N²",                           "~819×"],
        ["MZEM",     "N_{2D-FFT} + K̂(C_H+C_{M̃}+C_J+C_opt+C_A)",               "~1518×"],
    ]

    col_widths = [Inches(1.5), Inches(6.8), Inches(3.5)]
    add_table(sl, headers, rows,
              Inches(0.3), Inches(1.0), Inches(12.0), Inches(4.6),
              col_widths=col_widths, row_height=Inches(0.42), font_size=11)

    add_textbox(sl,
                "CT measured on desktop i7 CPU.  FLOPs detailed in Fig. 6 of paper (Scenario S3, K=1→10 targets).",
                Inches(0.3), Inches(5.8), Inches(12.5), Inches(0.4),
                font_size=10, color=C_ORANGE, italic=True)
    add_textbox(sl,
                "2D-MUSIC and ML methods excluded from S2 N=256 scenario due to memory requirements.",
                Inches(0.3), Inches(6.2), Inches(12.5), Inches(0.4),
                font_size=10, color=C_LGRAY, italic=True)


def slide14_rmse_s1(prs):
    """Slide 14 — RMSE Single Target"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "RMSE Performance — Single Target (S1)")

    # Scenario box
    scenario = [
        "  Scenario S1:",
        "  K=1 target,  SNR ∈ [−20, 20] dB",
        "  R uniform in [0, 10] m,  v in [0, 2.78] m/s",
        "  N=M=32 subcarriers/symbols",
    ]
    add_code_block(sl, scenario, Inches(0.3), Inches(0.95), Inches(5.8), Inches(1.1),
                   font_size=10)

    results = [
        "• All algorithms approach CRLB for SNR above their respective thresholds",
        "",
        "• 2D-FFT:  floors at RMSE_r ≈ 0.1 m, RMSE_v ≈ 0.1 m/s  (grid quantization limit)",
        "   → accuracy is BOUNDED by bin size regardless of SNR",
        "",
        "• CSFDEC, CLEAN, MWL, MZML, MAP-ML, MZEM:  approach CRLB,",
        "   NO accuracy floor at 20 dB SNR",
        "",
        "• 2D-MUSIC:  approaches CRLB but has SNR threshold ≈ −10 dB",
        "",
        "• SNR threshold of 2D-FFT:  not visible (works at −20 dB but floors early)",
        "",
        "• CRLB (approx):  RMSE_r ≈ R_bin / (√2 · SNR^{1/2} · √(MN))",
        "                   RMSE_v ≈ v_bin / (√2 · SNR^{1/2} · √(MN))",
        "",
        "• R_bin = 18.7 m,  v_bin = 12 m/s → theoretical resolution limits",
    ]
    add_bullets(sl, results, Inches(0.3), Inches(2.2), Inches(12.5), Inches(4.2),
                font_size=12)

    add_textbox(sl,
                "⚠  At high SNR: 2D-FFT accuracy is BOUNDED by bin size;  all iterative methods are NOT — they are noise-limited only",
                Inches(0.3), Inches(6.55), Inches(12.5), Inches(0.6),
                font_size=11, color=C_ORANGE, bold=True)


def slide15_rmse_multi(prs):
    """Slide 15 — RMSE Multiple Targets"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "RMSE Performance — Multiple Targets (S2, K=4) and Complexity Scaling (S3)")

    left_lines = [
        "  S2 — K=4, well-spaced (Fig. 3):",
        "",
        "  • All iterative algorithms maintain",
        "    accuracy comparable to S1",
        "  • 2D-FFT: RMSE_r floor visible at all",
        "    SNRs due to inter-target leakage",
        "  • With N=256 subcarriers (Fig. 4):",
        "    RMSE_r improves ~8× for all algorithms",
        "    (consistent with R_bin ∝ 1/N scaling)",
        "  • MWL and CLEAN: similar RMSE_v",
        "  • CSFDEC: slightly better RMSE_r",
        "",
        "  S4 — K=4, closely spaced (Fig. 7):",
        "",
        "  • All iterative algorithms improve RMSE",
        "    with more refinement iterations Q",
        "  • At Q=3: CSFDEC ≈ CLEAN ≈ MZEM ≈ 0.40 m",
        "    (range);  MWL slightly worse",
        "  • CRLB at SNR=0dB, K=4 closely spaced:",
        "    RMSE_r ≈ 0.37 m,  RMSE_v ≈ 0.23 m/s",
    ]
    add_code_block(sl, left_lines, Inches(0.3), Inches(0.95),
                   Inches(6.2), Inches(5.9), font_size=9.5)

    right_lines = [
        "  S3 — K=1→10, SNR=0 dB (Fig. 5–6):",
        "",
        "  CT growth with K:",
        "  • Linear (K¹): CLEAN, MWL, CSFDEC",
        "  • Quadratic (K²): MZML, MAP-ML, MZEM",
        "",
        "  Measured CT at K=10:",
        "  • 2D-FFT:  ≈ 0.01 s",
        "  • MWL:     ≈ 0.01 s",
        "  • CLEAN:   ≈ 0.04 s",
        "  • CSFDEC:  ≈ 0.13 s",
        "  • MAP-ML:  ≈ 5 s",
        "  • MZML:    ≈ 20 s",
        "  • MZEM:    ≈ 30 s",
        "",
        "  N_{acc} for K=4:",
        "  • 2D-FFT: 262 K + 2.36 M FLOPs",
        "  • MWL: adds ~0.35× overhead",
        "  • 2D-MUSIC: ≈10⁹ FLOPs (dominant)",
    ]
    add_code_block(sl, right_lines, Inches(6.7), Inches(0.95),
                   Inches(6.3), Inches(5.9), font_size=9.5)


def slide16_selection(prs):
    """Slide 16 — Algorithm Selection Guide"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "Algorithm Selection Guide")

    headers = ["Scenario", "Recommended", "Rationale"]
    rows = [
        ["Real-time, single target",
         "2D-FFT or MWL",
         "Lowest CT; acceptable accuracy if SNR high"],
        ["Real-time, multiple well-spaced",
         "MWL or CLEAN",
         "Near-CRLB accuracy, CT ~1.35–2.3× FFT"],
        ["Closely spaced, offline",
         "CSFDEC or CLEAN (N_REF=5)",
         "Best accuracy-complexity trade-off"],
        ["Super-resolution required",
         "2D-MUSIC",
         "Sub-bin separation; pay ~352× cost"],
        ["Highest accuracy, no cost limit",
         "MZML or MAP-ML",
         "Approaches CRLB; pay 183–819× cost"],
        ["Refine any other method",
         "MZEM (add-on)",
         "EM refiner; improves estimates iteratively"],
    ]
    col_widths = [Inches(3.1), Inches(2.8), Inches(5.8)]
    add_table(sl, headers, rows,
              Inches(0.3), Inches(1.0), Inches(12.3), Inches(4.2),
              col_widths=col_widths, row_height=Inches(0.5), font_size=11)

    add_textbox(sl,
                "Key insight:  CLEAN and CSFDEC require only ~2.3× / ~13× more computation than 2D-FFT\n"
                "but achieve dramatically better accuracy at high SNR.\n"
                "MWL provides the best accuracy-per-FLOP ratio of all algorithms studied.",
                Inches(0.3), Inches(5.55), Inches(12.5), Inches(1.1),
                font_size=11, color=C_ORANGE)


def slide17_oversampling(prs):
    """Slide 17 — Role of Oversampling"""
    sl = blank_slide(prs)
    add_bg(sl)
    add_title(sl, "Role of Oversampling Factors L_D, L_r")

    bullets = [
        "•  Zero-padding Ĥ from M×N to M₀×N₀  =  INTERPOLATION of spectrum, NOT resolution improvement",
        "",
        "•  True range resolution:    ΔR = c / (2NΔf)     — fixed by N and bandwidth",
        "•  True Doppler resolution:  Δv = λ / (2MTₛ)    — fixed by M and frame duration",
        "",
        "•  Oversampling improves PEAK LOCATION ACCURACY (reduces quantization error):",
        "     Without oversampling (L=1):   peak location error up to ±(1/2N) = ±1/64  in F_r",
        "     With L_r=16:                 peak location error up to ±(1/2N₀) = ±1/1024 in F_r",
        "     ⇒  16× better peak location accuracy",
        "",
        "•  Example: target at R = 18 m,  F_r = 0.963",
        "     L=1  (N₀=32):   nearest FFT bin at F_r = 31/32 = 0.969.  Error = 0.006 × c/(2Δf) ≈ 3.6 m",
        "     L=16 (N₀=512):  nearest bin at 493/512 = 0.9629.  Error = 0.0001 × c/(2Δf) ≈ 0.06 m",
        "",
        "•  This peak-location error floor is what limits 2D-FFT accuracy at high SNR",
        "",
        "•  Iterative algorithms with refinement achieve errors BELOW the zero-padded bin size",
        "     by using off-grid estimation (closed-form or grid search on shrinking neighbourhood)",
    ]
    add_bullets(sl, bullets, Inches(0.4), Inches(0.95), Inches(12.5), Inches(6.0),
                font_size=12)


def slide18_conclusion(prs):
    """Slide 18 — Summary and Trade-offs"""
    sl = blank_slide(prs)
    add_bg(sl)

    # Teal top stripe
    add_rect(sl, 0, 0, W, Inches(0.08), C_TEAL)

    add_title(sl, "Summary and Trade-offs", y=Inches(0.12))

    # Three family columns
    fft_lines = [
        "  FFT-Based (low complexity)",
        "",
        "  ✓ 2D-FFT:  O(1×)",
        "    Fast; accuracy limited by grid",
        "",
        "  ✓ CLEAN:  O(2.3×)",
        "    Iterative cancellation",
        "    Good multi-target performance",
        "",
        "  ✓ CSFDEC:  O(13×)",
        "    Closed-form refinement",
        "    Excellent single-target accuracy",
    ]
    sub_lines = [
        "  Subspace (super-resolution)",
        "",
        "  ✓ 2D-MUSIC:  O(352×)",
        "    Super-resolution capability",
        "    Requires K̂ a priori",
        "    Memory-intensive",
        "",
        "  ↓",
        "  Sub-bin separation possible",
        "  at 352× the FFT cost",
    ]
    ml_lines = [
        "  ML-Based (high accuracy)",
        "",
        "  ✓ MZML:   O(819×)  2D grid search",
        "  ✓ MAP-ML: O(183×)  Alt. projections",
        "  ✓ MWL:    O(1.35×) 1D only; best FLOP",
        "  ✓ MZEM:   O(1518×) EM refiner",
        "",
        "  MWL: best accuracy-per-FLOP",
        "  MZEM: handles closely spaced",
        "        targets via EM mixing",
    ]

    col_x = [Inches(0.25), Inches(4.55), Inches(8.85)]
    for i, lines in enumerate([fft_lines, sub_lines, ml_lines]):
        add_code_block(sl, lines, col_x[i], Inches(1.0), Inches(4.0), Inches(4.4),
                       font_size=9.5)

    # Final recommendation
    rec_lines = [
        "  Final Recommendation:",
        "  • Real-time constraints    →  MWL or CLEAN",
        "  • Offline / accuracy priority  →  CSFDEC or MAP-ML",
        "  • Ongoing work: extension to MIMO-OFDM",
    ]
    add_code_block(sl, rec_lines, Inches(0.25), Inches(5.65), Inches(12.6), Inches(1.5),
                   font_size=10)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def build():
    prs = new_prs()

    slide01_title(prs)
    slide02_system_model(prs)
    slide03_problem_formulation(prs)
    slide04_taxonomy(prs)
    slide05_2dfft(prs)
    slide06_clean(prs)
    slide07_csfdec(prs)
    slide08_music(prs)
    slide09_mzml(prs)
    slide10_mapml(prs)
    slide11_mwl(prs)
    slide12_mzem(prs)
    slide13_complexity(prs)
    slide14_rmse_s1(prs)
    slide15_rmse_multi(prs)
    slide16_selection(prs)
    slide17_oversampling(prs)
    slide18_conclusion(prs)

    out = "/Users/beshaj.e/Documents/Projects/ofdm/OFDM_Radar_Algorithms.pptx"
    prs.save(out)
    import os
    size = os.path.getsize(out)
    print(f"Saved: {out}")
    print(f"Size:  {size:,} bytes  ({size/1024:.1f} KB)")
    print(f"Slides: {len(prs.slides)}")


if __name__ == "__main__":
    build()
