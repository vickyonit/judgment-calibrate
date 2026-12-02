"""Plain SVG charts. No dependencies. Light background, explicit colours."""
from __future__ import annotations

import math
from xml.sax.saxutils import escape

W, H = 520, 520
ML, MR, MT, MB = 64, 24, 52, 64
INK, GRID, DIAG = "#1f2937", "#e5e7eb", "#6b7280"
C_DATA, C_STAR, C_IMPLIED, C_BAND = "#2563eb", "#b45309", "#047857", "#fde68a"


def _nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    for cand in (0.02, 0.05, 0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 1.0):
        if v <= cand:
            return cand
    return 1.0


def _frame(title: str, desc: str, xlabel: str, ylabel: str, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
            f'role="img" aria-labelledby="t d" font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="12">'
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>'
            f'<rect width="{W}" height="{H}" fill="#ffffff"/>'
            f'<text x="{ML}" y="26" font-size="15" font-weight="600" fill="{INK}">{escape(title)}</text>'
            f'{body}'
            f'<text x="{(ML + W - MR) / 2}" y="{H - 14}" text-anchor="middle" fill="{INK}">{escape(xlabel)}</text>'
            f'<text transform="translate(16 {(MT + H - MB) / 2}) rotate(-90)" text-anchor="middle" fill="{INK}">{escape(ylabel)}</text>'
            f'</svg>')


def reliability_svg(bins: list[dict], title: str, markers: list[tuple[str, float, str]],
                    zoom: bool, n_total: int) -> str:
    """Observed rate vs mean predicted probability, Wilson bars, threshold markers."""
    if zoom and bins:
        vmax = _nice_max(1.15 * max(max(b["mean_p"], b["rate"]) for b in bins))
    else:
        vmax = 1.0
    pw, ph = W - ML - MR, H - MT - MB

    def X(v): return ML + min(v, vmax) / vmax * pw
    def Y(v): return MT + ph - min(v, vmax) / vmax * ph

    parts = []
    steps = 5
    for i in range(steps + 1):
        v = vmax * i / steps
        parts.append(f'<line x1="{ML}" y1="{Y(v):.1f}" x2="{W - MR}" y2="{Y(v):.1f}" stroke="{GRID}"/>')
        parts.append(f'<line x1="{X(v):.1f}" y1="{MT}" x2="{X(v):.1f}" y2="{MT + ph}" stroke="{GRID}"/>')
        parts.append(f'<text x="{ML - 8}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="{INK}">{v:.3g}</text>')
        parts.append(f'<text x="{X(v):.1f}" y="{MT + ph + 18}" text-anchor="middle" fill="{INK}">{v:.3g}</text>')
    parts.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(vmax):.1f}" y2="{Y(vmax):.1f}" '
                 f'stroke="{DIAG}" stroke-dasharray="5 4"/>')
    ly = MT + 14
    for label, t, color in markers:
        if t is not None and math.isfinite(t) and t <= vmax:
            parts.append(f'<line x1="{X(t):.1f}" y1="{MT}" x2="{X(t):.1f}" y2="{MT + ph}" stroke="{color}" stroke-width="2"/>')
        parts.append(f'<text x="{W - MR - 6}" y="{ly}" text-anchor="end" fill="{color}">{escape(label)}</text>')
        ly += 16
    for b in bins:
        cx, cy = X(b["mean_p"]), Y(b["rate"])
        r = 3 + 9 * math.sqrt(b["n"] / max(1, n_total))
        col = "#9ca3af" if b["too_few"] else C_DATA
        parts.append(f'<line x1="{cx:.1f}" y1="{Y(b["wilson_lo"]):.1f}" x2="{cx:.1f}" y2="{Y(b["wilson_hi"]):.1f}" stroke="{col}" stroke-width="1.5"/>')
        fill = "none" if b["too_few"] else col
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" fill-opacity="0.75" stroke="{col}" stroke-width="1.5">'
                     f'<title>n={b["n"]}, mean p={b["mean_p"]:.3f}, observed={b["rate"]:.3f}</title></circle>')
    desc = ("Observed positive rate against mean predicted probability for each bin, with 95% Wilson intervals. "
            "Points on the dashed diagonal mean the probabilities are calibrated. Hollow points have fewer than 5 cases.")
    return _frame(title, desc, "Mean predicted probability", "Observed positive rate", "".join(parts))


def cost_curve_svg(sweep: list[tuple[float, int]], n: int, t_star: float, t_c: float,
                   band: tuple[float, float], title: str) -> str:
    """Calibration cost per 1,000 cases against threshold (sqrt scale on x)."""
    pts = [(t, c * 1000.0 / n) for t, c in sweep if math.isfinite(t)]
    none_cost = [c * 1000.0 / n for t, c in sweep if not math.isfinite(t)]
    pts.append((1.0, none_cost[0] if none_cost else pts[-1][1]))
    ymax = max(c for _, c in pts) * 1.05 or 1.0
    pw, ph = W - ML - MR, H - MT - MB

    def X(t): return ML + math.sqrt(max(0.0, min(t, 1.0))) * pw
    def Y(c): return MT + ph - c / ymax * ph

    parts = []
    for i in range(6):
        c = ymax * i / 5
        parts.append(f'<line x1="{ML}" y1="{Y(c):.1f}" x2="{W - MR}" y2="{Y(c):.1f}" stroke="{GRID}"/>')
        parts.append(f'<text x="{ML - 8}" y="{Y(c) + 4:.1f}" text-anchor="end" fill="{INK}">{c:.0f}</text>')
    for t in (0, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0):
        parts.append(f'<line x1="{X(t):.1f}" y1="{MT + ph}" x2="{X(t):.1f}" y2="{MT + ph + 5}" stroke="{INK}"/>')
        parts.append(f'<text x="{X(t):.1f}" y="{MT + ph + 18}" text-anchor="middle" fill="{INK}">{t:g}</text>')
    lo, hi = band
    lo = 0.0 if lo is None or not math.isfinite(lo) else lo
    hi = 1.0 if hi is None or not math.isfinite(hi) else hi
    parts.append(f'<rect x="{X(lo):.1f}" y="{MT}" width="{max(2.0, X(hi) - X(lo)):.1f}" height="{ph}" fill="{C_BAND}" fill-opacity="0.55"/>')
    path = []
    for i, (t, c) in enumerate(pts):
        if i == 0:
            path.append(f"M{X(t):.1f},{Y(c):.1f}")
        else:
            path.append(f"L{X(t):.1f},{Y(pts[i - 1][1]):.1f} L{X(t):.1f},{Y(c):.1f}")
    parts.append(f'<path d="{" ".join(path)}" fill="none" stroke="{C_DATA}" stroke-width="2"/>')
    ly = MT + 14
    for label, t, color in (("data-based threshold", t_star, C_STAR), ("cost-implied threshold", t_c, C_IMPLIED)):
        if t is not None and math.isfinite(t):
            parts.append(f'<line x1="{X(t):.1f}" y1="{MT}" x2="{X(t):.1f}" y2="{MT + ph}" stroke="{color}" stroke-width="2"/>')
        parts.append(f'<text x="{W - MR - 6}" y="{ly}" text-anchor="end" fill="{color}">{label}</text>')
        ly += 16
    parts.append(f'<text x="{W - MR - 6}" y="{ly}" text-anchor="end" fill="{INK}">shaded: near-optimal band</text>')
    desc = ("Calibration-set cost per 1,000 cases for every threshold. Lower is better. "
            "The shaded band marks thresholds within one bootstrap standard error of the minimum.")
    return _frame(title, desc, "Threshold (square-root scale)", "Cost per 1,000 cases", "".join(parts))
