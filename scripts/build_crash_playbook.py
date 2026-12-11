#!/usr/bin/env python3
"""Build the Houston Crash Playbook PDF in English, Spanish and Vietnamese.

Usage:  python3 scripts/build_crash_playbook.py
Output: assets/houston-crash-playbook.pdf      (English)
        assets/houston-crash-playbook-es.pdf   (Español)
        assets/houston-crash-playbook-vi.pdf   (Tiếng Việt)

Needs:  pip install reportlab svglib pillow
Text:   scripts/playbook_content.py
Icons:  scripts/playbook_icons/ (Lucide, ISC license)
Photos: assets/playbook-cover-houston.jpg (cover; "Houston Skyline in Orange and Blue" by
        Adrian Newell, Unsplash License), assets/team-photo.jpg (about)

Every page sizes its own type so the content fills the page in each language.
"""
import os
import tempfile
from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics import renderPDF
from svglib.svglib import svg2rlg

from playbook_content import CONTENT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = os.path.join(ROOT, "scripts", "playbook_icons")
TMP = tempfile.mkdtemp(prefix="playbook-")

# Crimson Text + Fira Sans cover Spanish and Vietnamese; Liberation is the fallback.
G = "/usr/share/fonts/truetype/google-fonts/ofl"
L = "/usr/share/fonts/truetype/liberation"
FONTS = {
    "Serif": (f"{G}/crimsontext/CrimsonText-Regular.ttf", f"{L}/LiberationSerif-Regular.ttf"),
    "Serif-Bold": (f"{G}/crimsontext/CrimsonText-Bold.ttf", f"{L}/LiberationSerif-Bold.ttf"),
    "Serif-Italic": (f"{G}/crimsontext/CrimsonText-Italic.ttf", f"{L}/LiberationSerif-Italic.ttf"),
    "Sans": (f"{G}/firasans/FiraSans-Regular.ttf", f"{L}/LiberationSans-Regular.ttf"),
    "Sans-Bold": (f"{G}/firasans/FiraSans-SemiBold.ttf", f"{L}/LiberationSans-Bold.ttf"),
    "Sans-Italic": (f"{G}/firasans/FiraSans-Italic.ttf", f"{L}/LiberationSans-Italic.ttf"),
    "Sans-Med": (f"{G}/firasans/FiraSans-Medium.ttf", f"{L}/LiberationSans-Bold.ttf"),
}
for name, paths in FONTS.items():
    pdfmetrics.registerFont(TTFont(name, next(p for p in paths if os.path.exists(p))))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans-Italic")
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold", italic="Serif-Italic")

NAVY, NAVY2 = HexColor("#0B1533"), HexColor("#16224A")
GOLD, GOLD_LIGHT = HexColor("#C9A23F"), HexColor("#E9C877")
CREAM, CREAM2 = HexColor("#F6F0E3"), HexColor("#E6DBC4")
INK, MUTED = HexColor("#1F2430"), HexColor("#5A5F6B")
GREEN, GREEN_BG = HexColor("#22704F"), HexColor("#E9F4EE")
RED, RED_BG = HexColor("#A5281E"), HexColor("#FBEDEB")
WHITE = HexColor("#FFFFFF")

W, H = letter
M = 50
CW = W - 2 * M
FLOOR = 66          # lowest point content may reach


def hexof(col):
    return "#%02X%02X%02X" % tuple(int(round(v * 255)) for v in (col.red, col.green, col.blue))


_icon_cache = {}


def icon(c, name, x, y, size, color, weight=2.0):
    """Draw a Lucide icon with its lower-left corner at (x, y)."""
    key = (name, hexof(color), weight)
    if key not in _icon_cache:
        svg = open(os.path.join(ICONS, name + ".svg"), encoding="utf-8").read()
        svg = svg.replace("currentColor", hexof(color)).replace('stroke-width="2"', f'stroke-width="{weight}"')
        path = os.path.join(TMP, f"{name}-{hexof(color)[1:]}-{weight}.svg")
        open(path, "w", encoding="utf-8").write(svg)
        _icon_cache[key] = path
    d = svg2rlg(_icon_cache[key])
    k = size / 24.0
    d.scale(k, k)
    renderPDF.draw(d, c, x, y)


def st(name, s=1.0, **kw):
    base = {
        "body": dict(fontName="Sans", fontSize=10, leading=14.6, textColor=INK),
        "h2": dict(fontName="Serif-Bold", fontSize=16, leading=19, textColor=NAVY),
        "title": dict(fontName="Serif-Bold", fontSize=14.2, leading=16.6, textColor=NAVY),
        "small": dict(fontName="Sans", fontSize=9.4, leading=13.6, textColor=INK),
        "quote": dict(fontName="Serif-Italic", fontSize=14.5, leading=17.5, textColor=WHITE),
        "callout": dict(fontName="Sans-Med", fontSize=10, leading=14.6, textColor=NAVY),
        "source": dict(fontName="Sans-Italic", fontSize=8, leading=11, textColor=MUTED),
    }[name]
    base = dict(base)
    base["fontSize"] *= s
    base["leading"] *= s
    base.update(kw)
    return ParagraphStyle(name, **base)


# ---------------------------------------------------------------- blocks
class Block:
    before = 1.0     # weight of the gap above
    after = 1.0      # weight of the gap below

    def draw(self, c, y, slot):
        raise NotImplementedError


class Text(Block):
    def __init__(self, text, style, indent=0, before=1.0, after=1.0):
        self.p = Paragraph(text, style)
        self.indent = indent
        _, self.h = self.p.wrap(CW - indent, H)
        self.before, self.after = before, after

    def draw(self, c, y, slot):
        self.p.drawOn(c, M + self.indent, y - self.h)


class Row(Block):
    """Icon in a circle, optional number badge, title and body."""

    def __init__(self, s, ic, title, body, number=None, connect=False, tone="gold"):
        self.s, self.ic, self.number, self.connect, self.tone = s, ic, number, connect, tone
        self.r = 19 * s
        self.tx = 2 * self.r + 16 * s
        self.t = Paragraph(title, st("title", s)) if title else None
        self.b = Paragraph(body, st("small", s))
        tw = CW - self.tx
        self.th = self.t.wrap(tw, H)[1] if self.t else 0
        self.bh = self.b.wrap(tw, H)[1]
        self.h = max(2 * self.r, self.th + 2 * s + self.bh)

    def draw(self, c, y, slot):
        s, r = self.s, self.r
        fill, line, ink = (CREAM, GOLD, NAVY) if self.tone == "gold" else (RED_BG, HexColor("#E2B2AD"), RED)
        cx, cy = M + r, y - r
        if self.connect:
            c.setStrokeColor(CREAM2)
            c.setLineWidth(1.4)
            c.line(cx, cy - r, cx, y - slot)
        c.setFillColor(fill)
        c.setStrokeColor(line)
        c.setLineWidth(0.9)
        c.circle(cx, cy, r, stroke=1, fill=1)
        isz = 19 * s
        icon(c, self.ic, cx - isz / 2, cy - isz / 2, isz, ink, 1.9)
        if self.number is not None:
            br = 7.6 * s
            bx, by = cx + r * 0.72, cy + r * 0.72
            c.setFillColor(ink)
            c.circle(bx, by, br, stroke=0, fill=1)
            c.setFillColor(WHITE)
            c.setFont("Sans-Bold", 6.8 * s)
            c.drawCentredString(bx, by - 2.4 * s, str(self.number))
        ty = y
        if self.t:
            self.t.drawOn(c, M + self.tx, ty - self.th)
            ty -= self.th + 2 * s
        self.b.drawOn(c, M + self.tx, ty - self.bh)


class Callout(Block):
    before = 1.5

    def __init__(self, s, text, ic="triangle-alert"):
        self.s, self.ic = s, ic
        self.pad = 15 * s
        self.p = Paragraph(text, st("callout", s))
        self.ph = self.p.wrap(CW - 62 * s - self.pad, H)[1]
        self.h = max(self.ph, 26 * s) + 2 * self.pad

    def draw(self, c, y, slot):
        s = self.s
        c.setFillColor(CREAM)
        c.roundRect(M, y - self.h, CW, self.h, 7, stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.roundRect(M, y - self.h, 5, self.h, 2.5, stroke=0, fill=1)
        isz = 24 * s
        icon(c, self.ic, M + 20 * s, y - self.h / 2 - isz / 2, isz, GOLD, 1.8)
        self.p.drawOn(c, M + 58 * s, y - self.h / 2 - self.ph / 2)


class Quote(Block):
    """What the adjuster says (dark bubble) and what it means (indented below)."""

    def __init__(self, s, quote, label, meaning):
        self.s = s
        self.q = Paragraph(f"“{quote}”", st("quote", s))
        self.qw = CW - 60 * s
        self.qh = self.q.wrap(self.qw - 28 * s, H)[1]
        self.bub = self.qh + 20 * s
        self.m = Paragraph(f"<b>{label}</b> {meaning}", st("small", s))
        self.mi = 44 * s
        self.mh = self.m.wrap(CW - self.mi, H)[1]
        self.gap = 15 * s
        self.h = self.bub + self.gap + self.mh

    def draw(self, c, y, slot):
        s = self.s
        c.setFillColor(NAVY)
        c.roundRect(M, y - self.bub, self.qw, self.bub, 9, stroke=0, fill=1)
        tail = c.beginPath()
        tx = M + 26 * s
        tail.moveTo(tx, y - self.bub + 1)
        tail.lineTo(tx + 16 * s, y - self.bub + 1)
        tail.lineTo(tx + 2 * s, y - self.bub - 9 * s)
        tail.close()
        c.drawPath(tail, stroke=0, fill=1)
        self.q.drawOn(c, M + 14 * s, y - 10 * s - self.qh)
        my = y - self.bub - self.gap
        c.setFillColor(GOLD)
        c.roundRect(M + self.mi - 12 * s, my - self.mh, 3, self.mh, 1.5, stroke=0, fill=1)
        self.m.drawOn(c, M + self.mi, my - self.mh)


class ListCard(Block):
    def __init__(self, s, title, items, color, tint, ic):
        self.s, self.color, self.tint, self.ic = s, color, tint, ic
        self.pad = 16 * s
        self.t = Paragraph(title, st("h2", s, textColor=color))
        self.th = self.t.wrap(CW - 2 * self.pad, H)[1]
        self.ps = [Paragraph(i, st("small", s)) for i in items]
        self.hs = [p.wrap(CW - 2 * self.pad - 28 * s, H)[1] for p in self.ps]
        self.g = 9 * s
        self.h = 2 * self.pad + self.th + 11 * s + sum(self.hs) + self.g * (len(items) - 1)

    def draw(self, c, y, slot):
        s = self.s
        c.setFillColor(self.tint)
        c.roundRect(M, y - self.h, CW, self.h, 8, stroke=0, fill=1)
        c.setFillColor(self.color)
        c.roundRect(M, y - 5, CW, 5, 2.5, stroke=0, fill=1)
        yy = y - self.pad
        self.t.drawOn(c, M + self.pad, yy - self.th)
        yy -= self.th + 11 * s
        for p, h in zip(self.ps, self.hs):
            isz = 15 * s
            icon(c, self.ic, M + self.pad, yy - isz + 1.5 * s, isz, self.color, 2.1)
            p.drawOn(c, M + self.pad + 28 * s, yy - h)
            yy -= h + self.g


class FaultChart(Block):
    """Two side-by-side examples: share of fault as a bar, and what you recover."""
    before = 1.2
    after = 1.4

    def __init__(self, s, viz, a_text, b_text):
        self.s, self.viz = s, viz
        self.gut = 14 * s
        self.w = (CW - self.gut) / 2
        self.pad = 14 * s
        self.ps = [Paragraph(t, st("small", s)) for t in (a_text, b_text)]
        self.ph = max(p.wrap(self.w - 2 * self.pad, H)[1] for p in self.ps)
        self.bar = 22 * s
        self.legend = 16 * s
        self.h = self.pad + self.ph + 12 * s + self.bar + 14 * s + 30 * s + self.pad + self.legend

    def draw(self, c, y, slot):
        s, w, pad = self.s, self.w, self.pad
        box = self.h - self.legend
        data = [(80, 20, "$80,000", NAVY), (49, 51, "$0", RED)]
        for i, (other, you, amount, col) in enumerate(data):
            x = M + i * (w + self.gut)
            c.setFillColor(CREAM)
            c.roundRect(x, y - box, w, box, 8, stroke=0, fill=1)
            p = self.ps[i]
            ph = p.wrap(w - 2 * pad, H)[1]
            p.drawOn(c, x + pad, y - pad - ph)
            by = y - pad - self.ph - 12 * s - self.bar
            bw = w - 2 * pad
            ow = bw * other / 100.0
            c.setFillColor(NAVY)
            c.rect(x + pad, by, ow, self.bar, stroke=0, fill=1)
            c.setFillColor(GOLD)
            c.rect(x + pad + ow, by, bw - ow, self.bar, stroke=0, fill=1)
            c.setFont("Sans-Bold", 9.5 * s)
            c.setFillColor(WHITE)
            c.drawCentredString(x + pad + ow / 2, by + self.bar / 2 - 3.3 * s, f"{other}%")
            c.setFillColor(NAVY)
            c.drawCentredString(x + pad + ow + (bw - ow) / 2, by + self.bar / 2 - 3.3 * s, f"{you}%")
            ry = by - 14 * s - 22 * s
            label = self.viz["recover"].upper()
            room = bw - pdfmetrics.stringWidth(amount, "Serif-Bold", 27 * s) - 10 * s
            fs = min(8.4 * s, 8.4 * s * room / pdfmetrics.stringWidth(label, "Sans", 8.4 * s))
            c.setFont("Sans", fs)
            c.setFillColor(MUTED)
            c.drawString(x + pad, ry + 6 * s, label)
            c.setFont("Serif-Bold", 27 * s)
            c.setFillColor(col)
            c.drawRightString(x + w - pad, ry, amount)
        ly = y - self.h + 2 * s
        c.setFont("Sans", 8.4 * s)
        x = M
        for col, label in ((NAVY, self.viz["other"]), (GOLD, self.viz["you"])):
            c.setFillColor(col)
            c.rect(x, ly, 9 * s, 9 * s, stroke=0, fill=1)
            c.setFillColor(MUTED)
            c.drawString(x + 14 * s, ly + 1.2 * s, label)
            x += 14 * s + pdfmetrics.stringWidth(label, "Sans", 8.4 * s) + 22 * s


class Timeline(Block):
    """Crash date on the left, filing deadline on the right, two years between."""
    before = 1.3
    after = 1.4

    def __init__(self, s, viz):
        self.s, self.viz = s, viz
        self.h = 92 * s

    def draw(self, c, y, slot):
        s, v = self.s, self.viz
        c.setFillColor(CREAM)
        c.roundRect(M, y - self.h, CW, self.h, 8, stroke=0, fill=1)
        x0, x1 = M + 34 * s, M + CW - 34 * s
        ly = y - self.h / 2 - 4 * s
        c.setStrokeColor(NAVY)
        c.setLineWidth(3 * s)
        c.line(x0, ly, x1, ly)
        for k in range(1, 24):                       # month ticks
            tx = x0 + (x1 - x0) * k / 24.0
            c.setLineWidth(0.8)
            c.setStrokeColor(GOLD if k != 12 else NAVY)
            c.line(tx, ly - (3 if k != 12 else 6) * s, tx, ly + (3 if k != 12 else 6) * s)
        c.setFillColor(NAVY)
        c.circle(x0, ly, 7 * s, stroke=0, fill=1)
        c.setFillColor(RED)
        c.circle(x1, ly, 7 * s, stroke=0, fill=1)
        c.setFont("Sans-Bold", 8.6 * s)
        c.setFillColor(NAVY)
        c.drawString(x0 - 9 * s, ly + 17 * s, v["crash"].upper())
        c.setFillColor(RED)
        c.drawRightString(x1 + 9 * s, ly + 17 * s, v["deadline"].upper())
        c.setFont("Serif-Bold", 13 * s)
        c.setFillColor(NAVY)
        c.drawString(x0 - 9 * s, ly - 27 * s, v["crash_date"])
        c.setFillColor(RED)
        c.drawRightString(x1 + 9 * s, ly - 27 * s, v["deadline_date"])
        pw = pdfmetrics.stringWidth(v["span"], "Sans-Bold", 9.5 * s) + 22 * s
        mx = (x0 + x1) / 2
        c.setFillColor(GOLD)
        c.roundRect(mx - pw / 2, ly - 9 * s, pw, 18 * s, 9 * s, stroke=0, fill=1)
        c.setFillColor(NAVY)
        c.setFont("Sans-Bold", 9.5 * s)
        c.drawCentredString(mx, ly - 3.3 * s, v["span"])


class Grid(Block):
    """Two-column cards: icon, bold title, body."""
    after = 1.4

    def __init__(self, s, items, icons, cols=2):
        self.s, self.icons, self.cols = s, icons, cols
        self.gut = 12 * s
        self.w = (CW - self.gut * (cols - 1)) / cols
        self.pad = 13 * s
        self.stack = cols > 2          # icon above the text in narrow cells
        tw = self.w - 2 * self.pad - (0 if self.stack else 34 * s)
        self.cells = []
        for title, body in items:
            t = Paragraph(title, st("title", s, fontSize=13 * s, leading=15 * s))
            b = Paragraph(body, st("small", s, fontSize=8.9 * s, leading=12.6 * s))
            self.cells.append((t, t.wrap(tw, H)[1], b, b.wrap(tw, H)[1]))
        self.rows = []
        for i in range(0, len(self.cells), self.cols):
            pair = self.cells[i:i + self.cols]
            self.rows.append(max(c[1] + 3 * s + c[3] for c in pair) + 2 * self.pad + (28 * s if self.stack else 0))
        self.h = sum(self.rows) + self.gut * (len(self.rows) - 1)

    def draw(self, c, y, slot):
        s = self.s
        for i, (t, th, b, bh) in enumerate(self.cells):
            r, col = divmod(i, self.cols)
            x = M + col * (self.w + self.gut)
            top = y - sum(self.rows[:r]) - self.gut * r
            rh = self.rows[r]
            c.setFillColor(CREAM)
            c.roundRect(x, top - rh, self.w, rh, 7, stroke=0, fill=1)
            icon(c, self.icons[i], x + self.pad, top - self.pad - 21 * s, 21 * s, GOLD, 1.9)
            tx = x + self.pad + (0 if self.stack else 34 * s)
            ty = top - self.pad - (28 * s if self.stack else 0)
            t.drawOn(c, tx, ty - th)
            b.drawOn(c, tx, ty - th - 3 * s - bh)


class CTA(Block):
    before = 1.3

    def __init__(self, s, title, call, visit, site, qr_url=None, qr_label=""):
        self.s, self.site, self.qr_url, self.qr_label = s, site, qr_url, qr_label
        self.qw = 92 * s if qr_url else 0
        call = call.replace("#2F4C8A", hexof(GOLD_LIGHT))
        self.ps = [
            Paragraph(title, ParagraphStyle("a", fontName="Sans-Bold", fontSize=8.6 * s, leading=11 * s, textColor=GOLD_LIGHT, alignment=1)),
            Paragraph(call, ParagraphStyle("b", fontName="Serif-Bold", fontSize=25 * s, leading=28 * s, textColor=WHITE, alignment=1)),
            Paragraph(visit, ParagraphStyle("c", fontName="Sans", fontSize=9.4 * s, leading=13 * s, textColor=WHITE, alignment=1)),
        ]
        self.ps[0] = Paragraph(title.upper(), self.ps[0].style)
        self.tw = CW - 40 - self.qw
        self.hs = [p.wrap(self.tw, H)[1] for p in self.ps]
        self.pad = 15 * s
        self.g = 5 * s
        self.h = max(sum(self.hs) + 2 * self.g + 2 * self.pad, self.qw + 4 * s if self.qw else 0)

    def draw(self, c, y, slot):
        c.setFillColor(NAVY)
        c.roundRect(M, y - self.h, CW, self.h, 9, stroke=0, fill=1)
        c.setFillColor(GOLD)
        c.roundRect(M, y - self.h, CW, 4, 2, stroke=0, fill=1)
        yy = y - (self.h - sum(self.hs) - 2 * self.g) / 2
        for i, (p, h) in enumerate(zip(self.ps, self.hs)):
            p.drawOn(c, M + 20, yy - h)
            c.linkURL(self.site if i == 2 else TEL, (M + 20, yy - h, M + 20 + self.tw, yy), relative=0)
            yy -= h + self.g
        if self.qr_url:
            from reportlab.graphics.barcode.qr import QrCodeWidget
            from reportlab.graphics.shapes import Drawing
            size = self.qw - 30 * self.s
            qx, qy = M + CW - self.qw + 8 * self.s, y - self.h / 2 - size / 2 + 9 * self.s
            c.setFillColor(WHITE)
            c.roundRect(qx - 4, qy - 4, size + 8, size + 8, 4, stroke=0, fill=1)
            w = QrCodeWidget(self.qr_url, barLevel="M", barBorder=0)
            b = w.getBounds()
            d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
            d.add(w)
            renderPDF.draw(d, c, qx, qy)
            c.linkURL(self.qr_url, (qx - 4, qy - 4, qx + size + 4, qy + size + 4), relative=0)
            lab = Paragraph(self.qr_label, ParagraphStyle("ql", fontName="Sans", fontSize=6.4 * self.s, leading=7.6 * self.s, textColor=GOLD_LIGHT, alignment=1))
            lh = lab.wrap(self.qw - 8 * self.s, H)[1]
            lab.drawOn(c, qx + size / 2 - (self.qw - 8 * self.s) / 2, qy - 7 - lh)


class Fields(Block):
    """Fill-in lines in two columns, each with a small label above it."""
    after = 1.3

    def __init__(self, s, labels):
        self.s, self.labels = s, labels
        self.gut = 22 * s
        self.w = (CW - self.gut) / 2
        self.rh = 31 * s
        self.h = self.rh * ((len(labels) + 1) // 2)

    def draw(self, c, y, slot):
        s = self.s
        for i, label in enumerate(self.labels):
            r, col = divmod(i, 2)
            x = M + col * (self.w + self.gut)
            w = self.w
            if i == len(self.labels) - 1 and col == 0:
                w = CW                      # a lone last field takes the full width
            top = y - r * self.rh
            c.setFont("Sans-Bold", 7.3 * s)
            c.setFillColor(MUTED)
            c.drawString(x, top - 8 * s, label.upper())
            c.setStrokeColor(HexColor("#B9B2A2"))
            c.setLineWidth(0.8)
            c.line(x, top - self.rh + 5 * s, x + w, top - self.rh + 5 * s)


class PhotoCard(Block):
    """Top-down car with a camera at each corner, beside a tick list."""
    before = 1.2

    def __init__(self, s, title, items):
        self.s = s
        self.pad = 15 * s
        self.dw = 150 * s
        self.t = Paragraph(title, st("h2", s))
        tw = CW - 2 * self.pad - self.dw - 18 * s
        self.th = self.t.wrap(tw, H)[1]
        self.ps = [Paragraph(i, st("small", s)) for i in items]
        self.hs = [p.wrap(tw - 24 * s, H)[1] for p in self.ps]
        self.g = 7 * s
        self.h = max(2 * self.pad + self.th + 9 * s + sum(self.hs) + self.g * (len(items) - 1), 2 * self.pad + 112 * s)

    def draw(self, c, y, slot):
        s, pad = self.s, self.pad
        c.setFillColor(CREAM)
        c.roundRect(M, y - self.h, CW, self.h, 8, stroke=0, fill=1)
        # car, seen from above
        cx, cy = M + pad + self.dw / 2, y - self.h / 2
        bw, bh = 46 * s, 96 * s
        c.setFillColor(NAVY)
        for dx in (-1, 1):
            for dy in (-1, 1):
                c.roundRect(cx + dx * bw / 2 - 4 * s, cy + dy * bh * 0.29 - 9 * s, 8 * s, 18 * s, 2.5 * s, stroke=0, fill=1)
        c.setFillColor(WHITE)
        c.setStrokeColor(NAVY)
        c.setLineWidth(1.6 * s)
        c.roundRect(cx - bw / 2, cy - bh / 2, bw, bh, 13 * s, stroke=1, fill=1)
        c.setFillColor(HexColor("#C9D2E6"))
        c.setLineWidth(1 * s)
        c.roundRect(cx - bw / 2 + 6 * s, cy + bh * 0.1, bw - 12 * s, 17 * s, 4 * s, stroke=1, fill=1)
        c.roundRect(cx - bw / 2 + 7 * s, cy - bh * 0.34, bw - 14 * s, 12 * s, 4 * s, stroke=1, fill=1)
        c.setStrokeColor(GOLD)
        c.setLineWidth(1.1 * s)
        c.setDash(3 * s, 3 * s)
        isz = 19 * s
        for dx in (-1, 1):
            for dy in (-1, 1):
                ex, ey = cx + dx * (self.dw / 2 - isz / 2 - 2 * s), cy + dy * (bh / 2 - 4 * s)
                c.line(cx + dx * (bw / 2 + 5 * s), cy + dy * (bh / 2 - 12 * s), ex - dx * (isz / 2 + 3 * s), ey - dy * 3 * s)
        c.setDash()
        for dx in (-1, 1):
            for dy in (-1, 1):
                ex, ey = cx + dx * (self.dw / 2 - isz / 2 - 2 * s), cy + dy * (bh / 2 - 4 * s)
                icon(c, "camera", ex - isz / 2, ey - isz / 2, isz, GOLD, 1.9)
        # tick list
        x = M + pad + self.dw + 18 * s
        content = self.th + 9 * s + sum(self.hs) + self.g * (len(self.ps) - 1)
        yy = y - (self.h - content) / 2
        self.t.drawOn(c, x, yy - self.th)
        yy -= self.th + 9 * s
        for p, h in zip(self.ps, self.hs):
            b = 10 * s
            c.setFillColor(WHITE)
            c.setStrokeColor(NAVY)
            c.setLineWidth(1)
            c.roundRect(x, yy - b - 1.5 * s, b, b, 2, stroke=1, fill=1)
            p.drawOn(c, x + 24 * s, yy - h)
            yy -= h + self.g


class FeeTiles(Block):
    """Three navy tiles: a percentage and when it applies."""

    def __init__(self, s, fees):
        self.s, self.fees = s, fees
        self.gut = 10 * s
        self.w = (CW - 2 * self.gut) / 3
        self.ps = [Paragraph(d, st("small", s, textColor=WHITE, alignment=1, fontSize=8.8 * s, leading=12 * s)) for _, d in fees]
        self.ph = max(p.wrap(self.w - 20 * s, H)[1] for p in self.ps)
        self.h = 16 * s + 26 * s + 6 * s + self.ph + 14 * s

    def draw(self, c, y, slot):
        s = self.s
        for i, ((pct, _), p) in enumerate(zip(self.fees, self.ps)):
            x = M + i * (self.w + self.gut)
            c.setFillColor(NAVY)
            c.roundRect(x, y - self.h, self.w, self.h, 8, stroke=0, fill=1)
            c.setFillColor(GOLD_LIGHT)
            c.setFont("Sans-Bold", 25 * s)
            c.drawCentredString(x + self.w / 2, y - 16 * s - 20 * s, pct)
            h = p.wrap(self.w - 20 * s, H)[1]
            p.drawOn(c, x + 10 * s, y - 16 * s - 26 * s - 6 * s - h)


TEL = "tel:+17138429442"


# ---------------------------------------------------------------- document
def photo(src, box_w, box_h, focus_y=0.5, px=1500, tint=0.0, fade=0.0):
    """Crop a photo to the box shape; optional navy tint and fade-to-navy at the bottom."""
    im = Image.open(os.path.join(ROOT, "assets", src)).convert("RGB")
    iw, ih = im.size
    want = box_w / box_h
    if iw / ih > want:
        nw = int(ih * want)
        im = im.crop(((iw - nw) // 2, 0, (iw - nw) // 2 + nw, ih))
    else:
        nh = int(iw / want)
        top = int((ih - nh) * focus_y)
        im = im.crop((0, top, iw, top + nh))
    im = im.resize((px, int(px / want)), Image.LANCZOS)
    navy = Image.new("RGB", im.size, (11, 21, 51))
    if tint:
        im = Image.blend(im, navy, tint)
    if fade:
        mask = Image.new("L", im.size, 0)
        hh = im.size[1]
        start = int(hh * (1 - fade))
        for yy in range(start, hh):
            t = (yy - start) / float(hh - start)
            mask.paste(int(255 * min(1.0, t * 1.15) ** 1.4), (0, yy, im.size[0], yy + 1))
        im = Image.composite(navy, im, mask)
    out = os.path.join(TMP, f"{os.path.splitext(src)[0]}-{int(box_w)}x{int(box_h)}.jpg")
    im.save(out, quality=84, optimize=True)
    return out


class Doc:
    def __init__(self, lang):
        self.t = CONTENT[lang]
        self.lang = lang
        name = "houston-crash-playbook.pdf" if lang == "en" else f"houston-crash-playbook-{lang}.pdf"
        self.path = os.path.join(ROOT, "assets", name)
        self.c = canvas.Canvas(self.path, pagesize=letter)
        self.c.setTitle(self.t["meta_title"])
        self.c.setSubject(self.t["meta_subject"])
        self.c.setAuthor("Nguyen & Associates Injury Law Firm")
        self.page = 0
        self.started = False
        self.scales = {}

    def start(self, p, band_icon, photo_file=None, numbered=True):
        """Navy header band (headline + large icon, or a photo), intro, footer. Returns y for content."""
        c = self.c
        if self.started:
            c.showPage()
        self.started = True
        self.page += 1 if numbered else 0
        head = Paragraph(p["headline"], ParagraphStyle("hl", fontName="Serif-Bold", fontSize=29, leading=31, textColor=WHITE))
        hh = head.wrap(CW if photo_file else CW - 92, H)[1]
        photo_h = 140 if photo_file else 0
        band = 62 + hh + 20 + photo_h
        c.setFillColor(NAVY)
        c.rect(0, H - band, W, band, stroke=0, fill=1)
        if photo_file:
            c.drawImage(photo(photo_file, W, photo_h + 30, focus_y=0.16, tint=0.1, fade=0.45), 0, H - photo_h - 30,
                        width=W, height=photo_h + 30)
        c.setFillColor(GOLD)
        c.rect(0, H - band - 3, W, 3, stroke=0, fill=1)
        top = H - photo_h
        mark = os.path.join(ROOT, "assets", "mark-gold.png")
        c.drawImage(mark, M, top - 33, width=13, height=13 * 367 / 400.0, mask="auto")
        c.setFont("Sans-Bold", 6.8)
        c.setFillColor(GOLD_LIGHT)
        c.drawString(M + 19, top - 30, self.t["running_head"])
        c.setFillColor(HexColor("#AEB6CC"))
        c.setFont("Sans", 6.8)
        if numbered:
            c.drawRightString(W - M, top - 30, f'{self.t["page_word"]} {self.page}')
        c.setFont("Sans-Bold", 8)
        c.setFillColor(GOLD)
        c.drawString(M, top - 56, p["eyebrow"].upper())
        head.drawOn(c, M, top - 62 - hh)
        if not photo_file:
            icon(c, band_icon, W - M - 60, H - band + (band - 30) / 2 - 36, 60, HexColor("#5A6690"), 1.3)
        y = H - band - 3 - 16
        intro = Paragraph(p["intro"], ParagraphStyle("in", fontName="Serif-Italic", fontSize=13.6, leading=18, textColor=MUTED))
        ih = intro.wrap(CW, H)[1]
        intro.drawOn(c, M, y - ih)
        y -= ih + 16
        # footer
        c.setStrokeColor(CREAM2)
        c.setLineWidth(0.6)
        c.line(M, 50, W - M, 50)
        c.setFont("Sans-Bold", 7.4)
        c.setFillColor(NAVY)
        c.drawString(M, 37, "(713) 842-9442")
        c.linkURL(TEL, (M, 33, M + 58, 46), relative=0)
        c.setFont("Sans", 7)
        c.setFillColor(MUTED)
        right = self.t["footer_right"]
        left = "·  nalawtx.com  ·  10050 Northwest Fwy #200, Houston, TX 77092"
        if M + 62 + pdfmetrics.stringWidth(left, "Sans", 7) + 14 > W - M - pdfmetrics.stringWidth(right, "Sans", 7):
            left = "·  nalawtx.com  ·  Houston, TX"
        c.drawString(M + 62, 37, left)
        c.drawRightString(W - M, 37, right)
        return y

    def flow(self, y, make, floor=FLOOR, lo=0.74, hi=1.3, min_gap=9.0, max_gap=26.0):
        """Pick the largest type scale at which the blocks fit, then spread them down the page."""
        avail = y - floor
        s = hi
        while True:
            blocks = make(s)
            weights = [max(blocks[i].after, blocks[i + 1].before) for i in range(len(blocks) - 1)]
            total = sum(b.h for b in blocks)
            if total + min_gap * s * sum(weights) <= avail or s <= lo:
                break
            s -= 0.02
        if total + min_gap * s * sum(weights) > avail:
            raise RuntimeError(f"{self.lang} page {self.page}: content does not fit")
        unit = min(max_gap * s, (avail - total) / sum(weights)) if weights else 0
        self.scales[self.page] = round(s, 2)
        for i, b in enumerate(blocks):
            gap = unit * weights[i] if i < len(weights) else 0
            b.draw(self.c, y, b.h + gap)
            y -= b.h + gap
        return y

    def cover(self):
        c, t = self.c, self.t
        c.setFillColor(NAVY)
        c.rect(0, 0, W, H, stroke=0, fill=1)
        ph = 425
        c.drawImage(photo("playbook-cover-houston.jpg", W, ph, focus_y=0.45, px=1700, tint=0.08, fade=0.5), 0, H - ph, width=W, height=ph)
        c.setStrokeColor(GOLD)
        c.setLineWidth(0.7)
        c.rect(20, 20, W - 40, H - 40, stroke=1, fill=0)
        c.setFont("Sans-Bold", 8)
        c.setFillColor(GOLD)
        c.drawCentredString(W / 2, 398, t["cover_eyebrow"])
        c.setLineWidth(1.4)
        c.line(W / 2 - 16, 386, W / 2 + 16, 386)
        title = ParagraphStyle("ct", fontName="Serif-Bold", fontSize=50, leading=50, textColor=WHITE, alignment=1)
        p = Paragraph(t["cover_title"], title)
        h = p.wrap(CW, H)[1]
        p.drawOn(c, M, 368 - h)
        sub = ParagraphStyle("cs", fontName="Serif-Italic", fontSize=16.5, leading=21, textColor=GOLD_LIGHT, alignment=1)
        p2 = Paragraph(t["cover_sub"], sub)
        h2 = p2.wrap(CW - 60, H)[1]
        p2.drawOn(c, M + 30, 368 - h - 16 - h2)
        # what is inside: four chips
        chips = [("siren", t["p2"]["eyebrow"]), ("calendar-days", t["p3"]["eyebrow"]),
                 ("eye-off", t["p5"]["eyebrow"]), ("calendar-clock", t["p7"]["eyebrow"])]
        cw_, gut = 112, 10
        x0 = (W - (4 * cw_ + 3 * gut)) / 2
        top = 368 - h - 16 - h2 - 24
        lab = ParagraphStyle("chip", fontName="Sans-Bold", fontSize=6.6, leading=8.6, textColor=WHITE, alignment=1)
        for i, (ic, text) in enumerate(chips):
            x = x0 + i * (cw_ + gut)
            c.setFillColor(NAVY2)
            c.setStrokeColor(HexColor("#2C3A6B"))
            c.setLineWidth(0.6)
            c.roundRect(x, top - 50, cw_, 50, 6, stroke=1, fill=1)
            icon(c, ic, x + cw_ / 2 - 9, top - 24, 18, GOLD_LIGHT, 1.7)
            lp = Paragraph(text.upper(), lab)
            lh = lp.wrap(cw_ - 10, H)[1]
            lp.drawOn(c, x + 5, top - 30 - lh)
        mark = os.path.join(ROOT, "assets", "mark-gold.png")
        mw = 26
        c.drawImage(mark, (W - mw) / 2, 88, width=mw, height=mw * 367 / 400.0, mask="auto")
        c.setFillColor(WHITE)
        c.setFont("Serif", 13.5)
        c.drawCentredString(W / 2, 70, "Nguyen & Associates Injury Law Firm")
        c.setFont("Sans", 7.6)
        c.setFillColor(GOLD_LIGHT)
        c.drawCentredString(W / 2, 55, f'{t["published_by"]}  ·  (713) 842-9442  ·  nalawtx.com')
        c.drawCentredString(W / 2, 43, t["cover_langs"])
        c.linkURL(TEL, (W / 2 - 110, 40, W / 2 + 110, 64), relative=0)
        c.setFont("Sans", 5.2)
        c.setFillColor(HexColor("#7C87A8"))
        c.drawRightString(W - 26, 25, "Cover photo: Adrian Newell / Unsplash")
        c.showPage()

    def build(self):
        t = self.t
        self.cover()
        self.page = 0

        p = t["p1"]
        y = self.start(p, "timer")
        ic = ["stethoscope", "camera", "file-text", "mic-off", "scale"]
        self.flow(y, lambda s: [Text(p["list_title"], st("h2", s), after=0.8)]
                  + [Row(s, ic[i], None, f'<font size="{11 * s:.1f}">{item}</font>', number=i + 1) for i, item in enumerate(p["items"])]
                  + [Callout(s, p["callout"], "hourglass")], max_gap=30)

        p = t["p2"]
        y = self.start(p, "siren")
        ic = ["shield-check", "phone-call", "ambulance", "camera", "users", "id-card"]
        self.flow(y, lambda s: [Row(s, ic[i], a, b, number=i + 1, connect=i < 5) for i, (a, b) in enumerate(p["steps"])], max_gap=30)

        p = t["p3"]
        y = self.start(p, "calendar-days")
        ic = ["stethoscope", "shield", "file-text", "notebook-pen", "receipt", "scale"]
        self.flow(y, lambda s: [Row(s, ic[i], a, b, number=i + 7, connect=i < 5) for i, (a, b) in enumerate(p["steps"])], max_gap=30)

        p = t["p4"]
        y = self.start(p, "triangle-alert")
        ic = ["smartphone", "calendar-x", "mic-off", "hand-coins", "file-pen-line", "hourglass", "tv"]
        self.flow(y, lambda s: [Row(s, ic[i], a, b, number=i + 1, tone="red") for i, (a, b) in enumerate(p["items"])], max_gap=30)

        p = t["p5"]
        y = self.start(p, "eye-off")
        self.flow(y, lambda s: [Quote(s, q, p["translation_word"], m) for q, m in p["quotes"]]
                  + [Callout(s, p["callout"], "shield-check")], min_gap=13, max_gap=30)

        p = t["p6"]
        y = self.start(p, "percent")
        self.flow(y, lambda s: [
            Text(p["how_title"], st("h2", s), after=0.5),
            Text(p["how_body"], st("body", s)),
            FaultChart(s, t["viz"], p["example_a"], p["example_b"]),
            Text(p["why_title"], st("h2", s), before=1.4, after=0.5),
            Text(p["why_body_1"], st("body", s)),
            Text(p["why_body_2"], st("body", s)),
            Text(p["source"], st("source", s)),
        ])

        p = t["p7"]
        y = self.start(p, "calendar-clock")
        self.flow(y, lambda s: [
            Text(p["what_title"], st("h2", s), after=0.5),
            Text(p["what_body"], st("body", s)),
            Timeline(s, t["viz"]),
            Text(p["myths_title"], st("h2", s), before=1.4, after=0.6),
        ] + [Row(s * 0.86, "circle-x", f"“{q}”", a, tone="red") for q, a in p["myths"]] + [
            Callout(s, p["callout"], "triangle-alert"),
            Text(p["source"], st("source", s)),
        ])

        p = t["p8"]
        y = self.start(p, "search-check")
        self.flow(y, lambda s: [
            ListCard(s, p["green_title"], p["green"], GREEN, GREEN_BG, "circle-check"),
            ListCard(s, p["red_title"], p["red"], RED, RED_BG, "circle-x"),
        ], max_gap=30)

        for key, band, ic, cicon in (
            ("x1", "car-front", ["wrench", "key-round", "badge-dollar-sign", "trending-down", "store"], "file-pen-line"),
            ("x2", "heart-pulse", ["shield-plus", "wallet", "hand-heart", "file-heart", "hospital"], "circle-check"),
            ("x3", "file-search", ["file-search", "siren", "wrench", "layers", "building-2"], "cctv"),
        ):
            p = t[key]
            y = self.start(p, band)
            self.flow(y, lambda s: [Row(s, ic[i], a, b, number=i + 1) for i, (a, b) in enumerate(p["items"])]
                      + [Callout(s, p["callout"], cicon)], max_gap=30)

        p = t["x4"]
        y = self.start(p, "scale")
        self.flow(y, lambda s: [
            Grid(s, p["items"], ["stethoscope", "briefcase", "heart-crack", "accessibility", "car-front", "receipt"], cols=3),
            Text(p["fee_title"], st("h2", s), before=1.5, after=0.6),
            Text(p["fee_body"], st("body", s)),
            FeeTiles(s, p["fees"]),
            Text(p["fee_note"], st("source", s, fontSize=8.6 * s, leading=12 * s)),
        ], max_gap=28)

        p = t["ws"]
        y = self.start(p, "notebook-pen", numbered=False)
        self.flow(y, lambda s: [
            Text(p["driver_title"], st("h2", s), after=0.7),
            Fields(s, p["driver"]),
            Text(p["crash_title"], st("h2", s), after=0.7),
            Fields(s, p["crash"]),
            Text(p["witness_title"], st("h2", s), after=0.7),
            Fields(s, p["witness"]),
            PhotoCard(s, p["photos_title"], p["photos"]),
        ], hi=1.15, max_gap=22)

        p = t["p9"]
        y = self.start(p, None, photo_file="team-photo.jpg")
        disc = Paragraph(p["disclaimer"], ParagraphStyle("d", fontName="Sans", fontSize=6.9, leading=9.3, textColor=MUTED))
        dh = disc.wrap(CW, H)[1]
        disc.drawOn(self.c, M, 58)
        self.flow(y, lambda s: [
            Text(p["diff_title"], st("h2", s), after=0.6),
            Grid(s, p["diffs"], ["languages", "user-check", "phone", "handshake"]),
            CTA(s, p["cta_title"], p["cta_call"], p["cta_visit"],
                "https://nalawtx.com/" + ("" if self.lang == "en" else self.lang + "/"),
                qr_url="https://nalawtx.com/" + ("" if self.lang == "en" else self.lang + "/") + "contact.html",
                qr_label=t["qr_label"]),
        ], floor=58 + dh + 10, hi=1.2, min_gap=7)
        self.c.save()
        return self.path


if __name__ == "__main__":
    for lang in ("en", "es", "vi"):
        d = Doc(lang)
        print("built", d.build(), "type scale by page:", d.scales)
