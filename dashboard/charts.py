"""Server-side SVG charts for the site. Standard library only; the page needs no chart library.

Two chart forms. A line chart over trading sessions, one line per book and one for the
accounts combined, in dollars or in percent (growth since inception, drawdown from the peak).
A bar chart of each session's P&L in dollars, coloured by sign. One y-axis per chart, always. The x-axis is the session index, so weekends and holidays leave no gaps. A
session a book has no official row for is a break in that book's line, never a value
carried from the session before. The hover layer (static/site.js) reads the same numbers
from the container's data-series attribute; with scripts off, the chart and its table
still read correctly.

EACH CHART IS DRAWN TWICE (2026-12-24): once on a wide canvas and once on a phone's, and the stylesheet
shows one of them by screen width. An SVG scales its text with its drawing, so the 960-wide canvas
printed 12 px labels at about 4 px on a 390 px screen. A second drawing needs no script; both carry the same
series, so the hover layer reads whichever is shown.
"""
from __future__ import annotations

import json
import math
from html import escape
from typing import NamedTuple

H = 340


class Canvas(NamedTuple):
    """One drawing's size, in SVG units. `scale_h` shrinks the asked height; `n_labels` is the most dates
    named under a short record; `gap` is the least distance between two month labels."""
    cls: str
    w: int
    left: int
    right: int
    top: int
    bottom: int
    scale_h: float
    n_labels: int
    gap: int


WIDE = Canvas("wide", 960, 72, 16, 16, 36, 1.0, 8, 70)
# 340 units wide: a 390 px screen gives a chart 350 px, so a 12-unit label prints at 12 px (site.css).
NARROW = Canvas("narrow", 340, 50, 8, 12, 30, 0.68, 4, 62)
CANVASES = (WIDE, NARROW)
MIN_MONTHS_FOR_MONTH_LABELS = 4       # a shorter record names sessions, not months
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def nice_ticks(lo: float, hi: float, n: int = 5) -> list:
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.floor(lo / step) * step
    # Up to the first tick at or above `hi`: a bar was drawn above the top gridline, over the chart's
    # title, when the last tick stopped just short of it (2026-12-24).
    ticks = [round(start, 10)]
    while ticks[-1] < hi - step * 1e-9:
        ticks.append(round(start + step * len(ticks), 10))
    return ticks


def usd_axis(v: float) -> str:
    if v == 0:
        return "$0"
    a = abs(v)
    s = f"${a / 1000:,.1f}k" if a >= 1000 else f"${a:,.0f}"
    return ("−" if v < 0 else "") + s.replace(".0k", "k")


def pct_axis(v: float) -> str:
    """A percent tick with the decimals it needs: +2%, −0.5%, −12.5% (release-check review,
    2026-11-24: rounding to a fixed precision printed the −12.5% gridline as −12%)."""
    if v == 0:
        return "0%"
    s = f"{abs(v) * 100:.2f}".rstrip("0").rstrip(".")
    return ("−" if v < 0 else "+") + s + "%"


AXIS = {"usd": usd_axis, "pct": pct_axis}


def _date_labels(dates: list, x, height: int, c: Canvas) -> list:
    """The time axis. A record of four months or more has one label at each month's first session, where
    there is room; a shorter one names every n-th session from the first, with the
    year on the first and wherever it changes. WHY: with month labels only, the record of December
    2026 had the single tick "Dec 2026" (2026-12-24)."""
    out = []

    def put(i, text):
        # A label that would run past the right edge ends at it.
        end = x(i) + 3.4 * len(text) > c.w
        out.append(f'<text class="axis" x="{c.w if end else x(i):.1f}" y="{height - 10}" '
                   f'text-anchor="{"end" if end else "middle"}">{text}</text>')

    month = lambda d: MONTHS[int(d[5:7]) - 1]                                 # noqa: E731
    if len({d[:7] for d in dates}) >= MIN_MONTHS_FOR_MONTH_LABELS:
        seen, last_x = None, -1e9
        for i, d in enumerate(dates):
            if d[:7] != seen:
                seen = d[:7]
                if x(i) - last_x >= c.gap:
                    last_x = x(i)
                    put(i, f"{month(d)} {d[:4]}")
        return out
    step = max(1, math.ceil((len(dates) - 1) / (c.n_labels - 1)))
    year = None
    for i in range(0, len(dates), step):
        d = dates[i]
        put(i, f"{int(d[8:])} {month(d)}" + (f" {d[:4]}" if d[:4] != year else ""))
        year = d[:4]
    return out


def _frame(label: str, height: int, ticks: list, y, axis, c: Canvas) -> list:
    """The SVG's opening tag, its gridlines and the value axis."""
    parts = [f'<svg viewBox="0 0 {c.w} {height}" role="img" aria-label="{escape(label)}">']
    for t in ticks:
        cls = "zero" if t == 0 else "grid-line"
        parts.append(f'<line class="{cls}" x1="{c.left}" x2="{c.w - c.right}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>')
        parts.append(f'<text class="axis" x="{c.left - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{axis(t)}</text>')
    return parts


def _box(parts: list, data: dict, c: Canvas, view: str = "") -> str:
    """One drawing in its container, with the numbers the hover layer reads."""
    return (f'<div class="chart {c.cls}"{view} data-series="{escape(json.dumps(data, separators=(",", ":")))}">'
            + "".join(parts) + '<div class="tip"></div></div>')


def bar_chart(points: list, label: str, height: int = 240) -> str:
    """points: [(date, dollars)]. One bar per session, green up and red down, on one dollar axis."""
    if not points:
        return '<p class="meta">No session yet.</p>'
    return "".join(_bars(points, label, round(height * c.scale_h), c) for c in CANVASES)


def _bars(points: list, label: str, h: int, c: Canvas) -> str:
    dates = [d for d, _ in points]
    vals = [v for _, v in points]
    ticks = nice_ticks(min(min(vals), 0.0), max(max(vals), 0.0), 4)
    lo, hi = ticks[0], ticks[-1]
    n = len(points)
    slot = (c.w - c.left - c.right) / n
    bw = max(1.5, min(18.0, slot * 0.6))
    x = lambda i: c.left + slot * (i + 0.5)                                   # noqa: E731
    y = lambda v: c.top + (h - c.top - c.bottom) * (hi - v) / (hi - lo)       # noqa: E731
    parts = _frame(label, h, ticks, y, usd_axis, c) + _date_labels(dates, x, h, c)
    for i, v in enumerate(vals):
        top, bot = (y(v), y(0)) if v >= 0 else (y(0), y(v))
        parts.append(f'<rect class="{"bar-pos" if v >= 0 else "bar-neg"}" x="{x(i) - bw / 2:.1f}" y="{top:.1f}" '
                     f'width="{bw:.1f}" height="{max(bot - top, 0.8):.1f}" rx="2"/>')
    parts.append(f'<line class="hair" x1="0" x2="0" y1="{c.top}" y2="{h - c.bottom}"/>')
    parts.append("</svg>")
    data = {"x": [round(x(i), 1) for i in range(n)], "dates": dates, "fmt": "usd",
            "series": [{"name": "Portfolio P&L", "color": "#5f6670", "v": [round(v, 2) for v in vals]}]}
    return _box(parts, data, c)


# A horizontal bar chart has its own, narrower canvas: it sits two to a row, and text drawn on the
# 960-wide canvas would shrink to half size there. On a phone each row is two lines, its name and figures
# above its bar, so the bar keeps the full width.
HB_W, HB_LEFT, HB_RIGHT, HB_ROW = 560, 168, 172, 38
HB_NARROW_W, HB_NARROW_ROW = 340, 46


def hbar_domain(*charts_rows: list) -> tuple:
    """(lo, hi) over every bar of several charts and zero, so that charts drawn with it share one scale.
    WHY (2026-12-24): net exposure on its own scale drew 0.02x as a full-width bar beside gross's 1.70x."""
    vals = [v for rows in charts_rows for _, _, segs, _ in rows for v, _ in segs] + [0.0]
    return min(vals), max(vals)


def hbar_chart(rows: list, label: str, domain: tuple | None = None) -> str:
    """rows: [(name, colour, [(value, opacity)], text)]: one row per book, each value a bar drawn from a
    shared zero (a negative one to the left), and `text` its figures, right-aligned in their own column
    so a long bar never runs into them. Category names are on the left; no legend is needed.
    `domain` (hbar_domain) fixes the scale; without it the chart's own values set it."""
    if not rows:
        return '<p class="meta">Not measured.</p>'
    lo, hi = domain or hbar_domain(rows)
    if hi == lo:
        hi = lo + 1.0
    return _hbars(rows, label, lo, hi, False) + _hbars(rows, label, lo, hi, True)


def _hbars(rows: list, label: str, lo: float, hi: float, narrow: bool) -> str:
    w, row_h = (HB_NARROW_W, HB_NARROW_ROW) if narrow else (HB_W, HB_ROW)
    x0, x1 = (0, w) if narrow else (HB_LEFT, HB_W - HB_RIGHT)
    x = lambda v: x0 + (x1 - x0) * (v - lo) / (hi - lo)                        # noqa: E731
    h = len(rows) * row_h + 8
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">']
    if not narrow:
        parts.append(f'<line class="zero" x1="{x(0):.1f}" x2="{x(0):.1f}" y1="2" y2="{h - 2}"/>')
    for i, (name, colour, segs, text) in enumerate(rows):
        top = 4 + i * row_h
        text_y, bar_y = (top + 14, top + 22) if narrow else (top + row_h / 2 + 4, top + row_h / 2 - 7)
        if narrow:                       # the zero line stops at each bar: the name is written over it
            parts.append(f'<line class="zero" x1="{x(0):.1f}" x2="{x(0):.1f}" y1="{bar_y - 3}" y2="{bar_y + 17}"/>')
        parts.append(f'<text class="cat" x="{0 if narrow else x0 - 12}" y="{text_y:.1f}" '
                     f'text-anchor="{"start" if narrow else "end"}">{escape(name)}</text>')
        for v, op in segs:
            a, b = sorted((x(0), x(v)))
            parts.append(f'<rect x="{a:.1f}" y="{bar_y:.1f}" width="{max(b - a, 1.0):.1f}" height="14" rx="2" '
                         f'fill="{colour}" fill-opacity="{op}"><title>{escape(name)}: {escape(text)}</title></rect>')
        parts.append(f'<text class="val" x="{w if narrow else w - 4}" y="{text_y:.1f}" text-anchor="end">{escape(text)}</text>')
    parts.append("</svg>")
    return f'<div class="chart hbar {"narrow" if narrow else "wide"}">' + "".join(parts) + "</div>"


def line_chart(series: list, label: str, fmt: str = "usd", height: int = H) -> str:
    """series: [{"name", "color" (a CSS colour or var), "points": [(date, value)]}]; fmt "usd" or
    "pct" (values as fractions). Returns the chart's HTML (its drawings, legend, hover data)."""
    dates = sorted({d for s in series for d, _ in s["points"]})
    if len(dates) < 2:
        return '<p class="meta">The chart needs at least two sessions.</p>'
    legend = "".join(f'<span class="{s.get("cls", "")}"><span class="sw" style="background:{s["color"]}"></span>'
                     f'{escape(s["name"])}</span>' for s in series)
    view = ' data-view="portfolio"' if any(s.get("cls") for s in series) else ""
    return ("".join(_lines(series, dates, label, fmt, round(height * c.scale_h), c, view) for c in CANVASES)
            + (f'<div class="legend"{view}>{legend}</div>' if len(series) > 1 else ""))


def _lines(series: list, dates: list, label: str, fmt: str, height: int, c: Canvas, view: str) -> str:
    idx = {d: i for i, d in enumerate(dates)}
    vals = [v for s in series for _, v in s["points"]]
    ticks = nice_ticks(min(min(vals), 0.0), max(max(vals), 0.0))
    lo, hi = ticks[0], ticks[-1]
    x = lambda i: c.left + (c.w - c.left - c.right) * i / (len(dates) - 1)          # noqa: E731
    y = lambda v: c.top + (height - c.top - c.bottom) * (hi - v) / (hi - lo)        # noqa: E731
    parts = _frame(label, height, ticks, y, AXIS[fmt], c) + _date_labels(dates, x, height, c)
    hover = []
    for s in series:
        pts = dict(s["points"])
        segs, cur = [], []
        for d in dates:
            if d in pts:
                cur.append(f"{x(idx[d]):.1f},{y(pts[d]):.1f}")
            elif cur:
                segs.append(cur)
                cur = []
        if cur:
            segs.append(cur)
        width = ' style="stroke-width:2.5"' if s.get("bold") else ""
        cls = f' {s["cls"]}' if s.get("cls") else ""
        for seg in segs:
            if len(seg) == 1:
                cx, cy = seg[0].split(",")
                parts.append(f'<circle class="dot-pt{cls}" cx="{cx}" cy="{cy}" r="4" fill="{s["color"]}"/>')
            else:
                parts.append(f'<polyline class="series{cls}" stroke="{s["color"]}"{width} points="{" ".join(seg)}"/>')
        hover.append({"name": s["name"], "color": s["color"], "cls": s.get("cls", ""),
                      "v": [round(pts[d], 6 if fmt == "pct" else 2) if d in pts else None for d in dates]})
    parts.append(f'<line class="hair" x1="0" x2="0" y1="{c.top}" y2="{height - c.bottom}"/>')
    parts.append("</svg>")
    return _box(parts, {"x": [round(x(i), 1) for i in range(len(dates))], "dates": dates, "fmt": fmt,
                        "series": hover}, c, view)
