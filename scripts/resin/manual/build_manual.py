"""Build the Faro prototype build manual for the glue-free resin kit (PDF).

    backend/.venv/bin/python scripts/resin/manual/illustrate.py      # render the images first (needs pyvista)
    backend/.venv/bin/python scripts/resin/manual/build_manual.py    # -> docs/resin-print/faro/manual/Faro_Build_Manual.pdf

Layout, fonts and style are the approved prototype manual's (branch claude/rocket-speaker-3d-model-xav3pn,
faro/manual/build_manual.py): A4, EB Garamond throughout, lots of white space, fine gold rules. The content
follows the resin kit (docs/resin-print/faro/README.md, from backend/app/cad/faro_resin.py): its parts,
hardware, assembly order, clearances and faces to leave unpainted are read from faro_resin, not retyped.

The build fails if any text or picture runs past the page's margins or into the footer.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.cad import faro_resin as fr  # noqa: E402

FONTS = HERE / "fonts"
DOC = ROOT / "docs" / "resin-print" / "faro" / "manual"
IMG = DOC / "images"
OUT = DOC / "Faro_Build_Manual.pdf"
JPG = HERE / ".cache" / "jpg"

pdfmetrics.registerFont(TTFont("Garamond", str(FONTS / "EBGaramond-Regular.ttf")))
pdfmetrics.registerFont(TTFont("Garamond-Italic", str(FONTS / "EBGaramond-Italic.ttf")))
pdfmetrics.registerFont(TTFont("Garamond-Medium", str(FONTS / "EBGaramond-Medium.ttf")))
pdfmetrics.registerFontFamily("Garamond", normal="Garamond", italic="Garamond-Italic", bold="Garamond-Medium")

W, H = A4
L, R = 64, W - 64                       # text block
FOOT = 60                               # nothing may come below this (the footer rule is at 52)
PAPER = HexColor("#F8F4EC")
INK = HexColor("#2B2420")
GREY = HexColor("#6E5F52")
RED = HexColor("#8A1C15")
GOLD = HexColor("#B08A3E")
HAIR = HexColor("#D8CDBC")

BODY = ParagraphStyle("body", fontName="Garamond", fontSize=10.8, leading=15, textColor=INK, alignment=TA_LEFT)
BODY_S = ParagraphStyle("bodys", parent=BODY, fontSize=9.8, leading=13.4)
BODY_XS = ParagraphStyle("bodyxs", parent=BODY, fontSize=9.0, leading=12.0)
STAND = ParagraphStyle("stand", fontName="Garamond-Italic", fontSize=14.5, leading=19.5, textColor=GREY)
CAP = ParagraphStyle("cap", fontName="Garamond-Italic", fontSize=9, leading=11.5, textColor=GREY)
CHECK = ParagraphStyle("check", fontName="Garamond-Italic", fontSize=10.6, leading=14.2, textColor=INK)
NOTE = ParagraphStyle("note", fontName="Garamond", fontSize=9.4, leading=12.6, textColor=GREY)

TEXT: list[str] = []                    # every string put on a page (checked by tests/test_resin_manual.py)
PAGES: list[str] = []


class LayoutError(RuntimeError):
    pass


import os  # noqa: E402

LAX = os.environ.get("MANUAL_LAX") == "1"     # report every layout problem instead of stopping at the first
PROBLEMS: list[str] = []


def _fail(msg):
    if LAX:
        PROBLEMS.append(msg)
    else:
        raise LayoutError(msg)


# ---- drawing helpers ------------------------------------------------------------
class Page:
    def __init__(self, c, section, number):
        self.c = c
        self.section = section or "cover"
        self.n = number
        c.setFillColor(PAPER)
        c.rect(0, 0, W, H, stroke=0, fill=1)
        if section:
            self.header(section)
        if number:
            self.footer(number)
        PAGES.append(self.section)

    def _check(self, y, what, x1=None):
        if y < FOOT - 0.5:
            _fail(f"page {self.n} ({self.section}): {what!r} runs into the footer (y = {y:.0f})")
        if x1 is not None and x1 > R + 0.5:
            _fail(f"page {self.n} ({self.section}): {what!r} runs past the right margin")

    def spaced(self, x, y, text, size=7.6, color=INK, font="Garamond-Medium", space=2.2, align="left"):
        TEXT.append(text)
        c = self.c
        c.setFont(font, size)
        c.setFillColor(color)
        w = pdfmetrics.stringWidth(text, font, size) + space * (len(text) - 1)
        if align == "right":
            x -= w
        elif align == "center":
            x -= w / 2
        if x < L - 20 or x + w > R + 0.5:
            _fail(f"page {self.n}: {text!r} doesn't fit across the page")
        c.drawString(x, y, text, charSpace=space)
        return w

    def mark(self, x, y, s=1.0):
        """A small gold sunburst, as in the prototype manual's header."""
        import math
        c = self.c
        c.setStrokeColor(GOLD)
        c.setLineWidth(0.6)
        for k in range(9):
            a = math.radians(20 + k * 17.5)
            c.line(x + 3.2 * s * math.cos(a), y + 3.2 * s * math.sin(a), x + 7 * s * math.cos(a),
                   y + 7 * s * math.sin(a))
        c.line(x - 9 * s, y, x + 9 * s, y)

    def header(self, section):
        c = self.c
        self.mark(L + 7, H - 47)
        self.spaced(L + 22, H - 50, "BATHSHEVA LONDON", size=7.4, space=2.4)
        self.spaced(R, H - 50, section.upper(), size=7.2, color=GREY, space=2.2, align="right")
        c.setStrokeColor(HAIR)
        c.setLineWidth(0.5)
        c.line(L, H - 60, R, H - 60)

    def footer(self, n):
        c = self.c
        c.setStrokeColor(HAIR)
        c.setLineWidth(0.5)
        c.line(L, 52, R, 52)
        c.setFont("Garamond-Italic", 8.8)
        c.setFillColor(GREY)
        c.drawString(L, 38, "Faro, prototype build manual (glue-free kit)")
        c.drawRightString(R, 38, str(n))

    def kicker(self, y, text):
        self.spaced(L, y, text.upper(), size=8, color=RED, space=2.6)

    def title(self, y, text, size=31):
        TEXT.append(text)
        c = self.c
        if pdfmetrics.stringWidth(text, "Garamond", size) > R - L:
            _fail(f"page {self.n}: title {text!r} too wide")
        c.setFont("Garamond", size)
        c.setFillColor(INK)
        c.drawString(L - 1, y, text)

    def para(self, x, y_top, width, text, style=BODY):
        TEXT.append(text)
        p = Paragraph(text, style)
        w, h = p.wrap(width, 1000)
        self._check(y_top - h, text[:60], x + width)
        p.drawOn(self.c, x, y_top - h)
        return y_top - h

    def rule(self, x, y, w=62, color=GOLD, width=0.7):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(width)
        self.c.line(x, y, x + w, y)

    def heading(self, x, y, text, color=INK):
        self.spaced(x, y, text.upper(), size=7.6, color=color, space=2.3)

    def steps(self, x, y_top, width, items, style=BODY, gap=5, num_w=26, first=1):
        y = y_top
        for i, t in enumerate(items, first):
            TEXT.append(t)
            p = Paragraph(t, style)
            w, h = p.wrap(width - num_w, 1000)
            self._check(y - h, t[:60], x + width)
            self.c.setFont("Garamond", style.fontSize + 0.6)
            self.c.setFillColor(RED)
            self.c.drawString(x, y - style.fontSize - 0.5, f"{i:02d}")
            p.drawOn(self.c, x + num_w, y - h)
            y -= h + gap
        return y

    def checkpoint(self, y_top, text, x=L, width=R - L):
        """The line that ends each step: when it's safe to move on."""
        self.rule(x, y_top, 28)
        self.spaced(x, y_top - 14, "READY TO MOVE ON WHEN", size=7.2, color=RED, space=2.2)
        return self.para(x, y_top - 20, width, text, CHECK)

    def bullets(self, x, y_top, width, items, style=BODY_S, gap=3):
        y = y_top
        for t in items:
            TEXT.append(t)
            p = Paragraph(t, style)
            w, h = p.wrap(width - 12, 1000)
            self._check(y - h, t[:60], x + width)
            self.c.setFillColor(GOLD)
            self.c.circle(x + 2.5, y - style.fontSize * 0.62, 1.3, stroke=0, fill=1)
            p.drawOn(self.c, x + 12, y - h)
            y -= h + gap
        return y

    def box(self, y_top, title, items, color=RED, x=L, width=R - L, style=BODY_S):
        """A gold-ruled box with a heading and bullets (safety, don't overtighten)."""
        self.heading(x + 14, y_top - 18, title, color=color)
        yb = self.bullets(x + 14, y_top - 28, width - 28, items, style=style)
        self._check(yb - 8, title)
        self.c.setStrokeColor(GOLD)
        self.c.setLineWidth(0.6)
        self.c.rect(x, yb - 8, width, y_top - (yb - 8), stroke=1, fill=0)
        return yb - 8

    def image(self, name, x, y_top, width=None, height=None, caption=None, align="left", trim=True):
        """Place an image by its top-left, scaled to width (and at most height); returns the bottom."""
        path = IMG / f"{name}.png"
        JPG.mkdir(parents=True, exist_ok=True)
        jp = JPG / f"{name}.jpg"
        if not jp.exists() or jp.stat().st_mtime < path.stat().st_mtime:
            im = Image.open(path).convert("RGB")
            if trim:
                im = _trim(im)
            im.save(jp, quality=90)
        im = Image.open(jp)
        iw, ih = im.size
        if width and height:
            s = min(width / iw, height / ih)
        elif width:
            s = width / iw
        else:
            s = height / ih
        w, h = iw * s, ih * s
        if align == "center" and width:
            x += (width - w) / 2
        self._check(y_top - h, name, x + w)
        self.c.drawImage(str(jp), x, y_top - h, w, h)
        y = y_top - h
        if caption:
            y = self.para(x, y - 5, max(w, 120), caption, CAP)
        return y

    def table(self, x, y_top, cols, rows, widths, head=True, row_h=None, style=BODY_S, swatch=None, lines=True,
              pad=7):
        """Simple ruled table. cols: header labels; rows: lists of strings."""
        c = self.c
        y = y_top
        if x + sum(widths) > R + 0.5:
            _fail(f"page {self.n}: table wider than the page")
        if head:
            xx = x
            for label, w in zip(cols, widths):
                self.spaced(xx + (14 if swatch and xx == x else 0), y - 9, label.upper(), size=6.8, color=GREY,
                            space=1.8)
                xx += w
            y -= 15
            c.setStrokeColor(INK)
            c.setLineWidth(0.6)
            c.line(x, y, x + sum(widths), y)
        for r_i, row in enumerate(rows):
            hs = []
            paras = []
            for k, (t, w) in enumerate(zip(row, widths)):
                TEXT.append(t)
                p = Paragraph(t, style)
                _, h = p.wrap(w - 10 - (14 if swatch and k == 0 else 0), 1000)
                paras.append(p)
                hs.append(h)
            h = max(max(hs), row_h or 0) + pad
            self._check(y - h, row[0])
            xx = x
            for k, (p, w) in enumerate(zip(paras, widths)):
                off = 0
                if swatch and k == 0:
                    col = swatch[r_i]
                    if col:
                        c.setFillColor(HexColor(col))
                        c.setStrokeColor(HAIR)
                        c.setLineWidth(0.4)
                        c.rect(xx, y - 5 - 7.5, 7.5, 7.5, stroke=1, fill=1)
                    off = 14
                p.drawOn(c, xx + off, y - pad * 0.57 - hs[k])
                xx += w
            y -= h
            if lines:
                c.setStrokeColor(HAIR)
                c.setLineWidth(0.4)
                c.line(x, y, x + sum(widths), y)
        return y


def _trim(im, pad=12):
    """Crop the paper-coloured margin round a render."""
    import numpy as np
    a = np.asarray(im).astype(int)
    bg = np.array([0xF8, 0xF4, 0xEC])
    mask = np.abs(a - bg).sum(axis=2) > 12
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return im
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, im.size[0])
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, im.size[1])
    return im.crop((x0, y0, x1, y1))


def heading_block(pg, kicker, title, stand=None, stand_w=400, size=31):
    pg.kicker(H - 110, kicker)
    pg.title(H - 145, title, size=size)
    if stand:
        y = pg.para(L, H - 160, stand_w, stand, STAND)
        pg.rule(L, y - 12)
        return y - 12
    pg.rule(L, H - 160)
    return H - 160


# ---- content from the resin design -------------------------------------------------
PN = {p["key"]: f"FR-{i:02d}" for i, p in enumerate(fr.PARTS, 1)}
NAME = fr.PART_NAMES
BRASS_PARTS = ["gallery", "lantern_frame", "lantern_floor", "knob", "finial", "nameplate"]
CLEAR_PARTS = ["sleeve", "light_former", "lantern_glass"]
SW = {"red": "#8A1C15", "cream": "#F9F2E1", "brass": "#C4A15A", "black": "#121212", "matte": "#1F1D1C",
      "frost": "#EEEBE3", "primer": "#A6A5A0"}
FINISH = {  # (what it's made of, finish, swatch): satin enamel, brushed and rolled, no clear coat
    "base": ("Primed resin", "Satin black outside", "black"),
    "base_plate": ("Primed resin", "No paint (hidden under the felt)", "primer"),
    "nameplate": ("Primed resin or real brass", "Brass; etched lettering filled black", "brass"),
    "band_cream": ("Primed resin", "Cream satin", "cream"),
    "band_red": ("Primed resin", "Oxblood red satin", "red"),
    "knob": ("Primed resin or real brass", "Brass; emblem groove left matte", "brass"),
    "tower": ("Primed resin", "Cream satin outside; matte black inside", "cream"),
    "sleeve": ("Clear resin, frosted", "No paint", "frost"),
    "light_former": ("Clear resin", "No paint", "frost"),
    "gallery": ("Primed resin or real brass", "Brass", "brass"),
    "lantern_floor": ("Primed resin or real brass", "Brass, top face only", "brass"),
    "lantern_frame": ("Primed resin or real brass", "Brass", "brass"),
    "lantern_glass": ("Frosted clear resin or frosted glass", "No paint", "frost"),
    "cap": ("Primed resin", "Oxblood red satin outside; matte black inside", "red"),
    "finial": ("Primed resin or real brass", "Brass", "brass"),
}
USED_IN = [  # the steps each line of faro_resin.HARDWARE is used in (same order)
    "2, 9", "1, 2", "9", "2, 9", "11", "1, 11", "12", "1, 12", "14", "1, 14", "4, 6", "1, 4, 6", "16", "1, 16",
    "16", "7, 10", "13", "16 (optional)"]


def hardware_rows():
    if len(USED_IN) != len(fr.HARDWARE):
        raise LayoutError("USED_IN doesn't match faro_resin.HARDWARE")
    rows = []
    for (item, size, qty, _), used in zip(fr.HARDWARE, USED_IN):
        if item.startswith("Threaded rod"):
            size = f"M5, cut to <b>{fr.ROD_LENGTH} mm</b> (from a 1 m length)"
        rows.append([item, size, str(qty), used])
    return rows


def unpainted(key):
    name = NAME[key].split(" ")[0]
    for line in fr.UNPAINTED:
        head, _, rest = line.partition(":")
        if head.strip().lower() in (NAME[key].lower(), name.lower()):
            rest = rest.strip()
            return rest[:1].upper() + rest[1:]
    raise LayoutError(f"no unpainted faces listed for {key}")


def fits_rows():
    return [[a, f"{v:.2f} mm"] for a, _, v in fr.FITS]


# ---- the pages ----------------------------------------------------------------------
def cover(c):
    pg = Page(c, None, None)
    pg.mark(W / 2, H - 70, 1.2)
    pg.spaced(W / 2, H - 92, "BATHSHEVA LONDON", size=7.6, space=2.6, align="center")
    pg.image("00_hero", W / 2 - 150, H - 120, width=300, height=470, align="center")
    c.setFont("Garamond", 54)
    c.setFillColor(INK)
    c.drawCentredString(W / 2, 190, "Faro")
    c.setFont("Garamond-Italic", 15)
    c.setFillColor(GREY)
    c.drawCentredString(W / 2, 166, "Prototype build manual")
    TEXT.extend(["Faro", "Prototype build manual"])
    pg.rule(W / 2 - 25, 150, 50)
    pg.spaced(W / 2, 70, "ROSSO  ·  GLUE-FREE RESIN KIT  ·  JANUARY 2027", size=6.8, color=GREY, space=1.9,
              align="center")


def before_you_begin(c):
    pg = Page(c, "Before you begin", 2)
    y = heading_block(pg, "Introduction", "Before you begin",
                      "From a box of primed, test-fitted parts to a finished, glowing prototype ready to "
                      "photograph.", stand_w=330)
    y = pg.para(L, y - 14, R - L, "This edition is for the glue-free kit. Faro is built from fifteen printed parts "
                "that arrive sanded, primed and test-fitted. You paint them by hand with a brush and a small foam "
                "roller, then screw them together. Every joint is keyed so it only fits one way, and held by screws "
                "into captive nuts, a twist-lock or the cap's bayonet; no screw shows on the finished lamp, and "
                "it all comes apart again with the same hex keys. Each step ends with a checkpoint: don't move on "
                "until it is met.")
    pg.heading(L, y - 22, "Timing")
    y -= 30
    cols = [("Weekend one", "Check the parts, cut the rod, and paint: the colours, the black insides and the "
             "brass parts."),
            ("The week between", "Let the paint harden. Water-based enamel is dry to the touch in an hour or two, "
             "but needs about a week to cure."),
            ("Weekend two", "Assemble (about two hours), light it and photograph.")]
    cw = (R - L) / 3
    c.setStrokeColor(HAIR)
    c.setLineWidth(0.5)
    c.line(L, y, R, y)
    low = y
    for k, (h_, t) in enumerate(cols):
        x = L + k * cw
        c.setFont("Garamond-Medium", 11)
        c.setFillColor(INK)
        c.drawString(x, y - 16, h_)
        TEXT.append(h_)
        low = min(low, pg.para(x, y - 22, cw - 14, t, BODY_S))
    y = pg.box(low - 22, "Safety", [
        "Paint in a well-ventilated room. Water-based enamel cleans off brushes and hands with water; keep it "
        "out of eyes, and wash brushes in a jar, not down an outside drain.",
        "Wear safety glasses when cutting the rod and filing its ends, and clamp it: the cut ends are sharp until "
        "they are deburred.",
        "If you sand a touch-up, wear a dust mask and wipe the dust off with a damp cloth: resin dust shouldn't "
        "be breathed in or left on skin.",
        "Use only the low-voltage USB fairy lights and the battery LED puck in the lamp, never a mains bulb.",
        "Nuts, screws and the finial are small enough to swallow: keep them, and the finished lamp's small "
        "parts, away from children and pets."])
    y -= 26
    pg.heading(L, y, "How to use this manual")
    yy = pg.para(L, y - 10, 225, "Work through the five steps in order. The parts, the hardware and the tools are "
                 "on the next two pages; keep them open while you work. Each part's faces to leave unpainted are "
                 "shown in blue in Step 2. If something goes wrong, turn to Troubleshooting at the back: almost "
                 "everything can be put right with a hex key or a little touch-up paint.")
    pg.image("09_view_lantern", L + 250, y + 6, width=R - L - 250, height=y - FOOT - 24,
             caption="The lantern, finished.", align="center")


def parts_page(c):
    pg = Page(c, "Parts", 3)
    heading_block(pg, "Inventory, 1 of 2", "The fifteen parts")
    rows = [[f"{PN[k]}", NAME[k], str(p["qty"]), FINISH[k][0], FINISH[k][1]]
            for p in fr.PARTS for k in [p["key"]]]
    y = pg.table(L, H - 176, ["No.", "Part", "Qty", "Made of", "Finish"], rows, [62, 108, 28, 122, R - L - 320],
                 swatch=[SW[FINISH[k][2]] for k in (p["key"] for p in fr.PARTS)], style=BODY_XS)
    y = pg.image("01_kit", L, y - 12, width=R - L, height=y - 12 - FOOT - 40,
                 caption="The kit as it arrives: tough-resin parts primed grey, the clear parts frosted. The six "
                         "brass parts come primed like this, or in real brass (Step 3).", align="center")


def hardware_page(c):
    pg = Page(c, "Hardware and tools", 4)
    heading_block(pg, "Inventory, 2 of 2", "Hardware and tools")
    y = pg.table(L, H - 176, ["Item", "Size", "Qty", "Step"], hardware_rows(), [168, 208, 30, R - L - 406],
                 style=BODY_XS, row_h=0, pad=4.5)
    y = pg.image("02_hardware", L, y - 8, width=R - L, height=150, align="center")
    pg.heading(L, y - 14, "Tools")
    col = (R - L) / 2 - 10
    y1 = pg.bullets(L, y - 24, col, [
        "Hex keys: 1.5, 2 and 2.5 mm (a short L-key, so you can feel the screw)",
        "8 mm socket on an extension, or an 8 mm nut driver, at least 25 mm deep",
        "A small flat screwdriver or tweezers, to push the nuts home",
        "Junior hacksaw, a fine flat file, a metal ruler, a small vice or clamp, safety glasses",
        "A clean towel to stand parts on"], style=BODY_XS, gap=1)
    y2 = pg.bullets(L + col + 20, y - 24, col, [
        "Water-based satin enamel: cream, oxblood red and black; matte black for the insides",
        "For resin brass parts: gloss black and a brush-on metallic brass",
        "Soft synthetic brushes (6 and 12 mm flat, a fine round), a 100 mm foam mini roller and tray",
        "Low-tack masking tape (10 mm), cocktail sticks, a lint-free cloth, P600 paper for touch-ups",
        "A USB power bank for the fairy lights"], style=BODY_XS, gap=1)


def step1(c):
    pg = Page(c, "Step 1", 5)
    y = heading_block(pg, "Step 01", "Check the parts",
                      "The kit arrives sanded, primed and test-fitted, so this is a quick check, not a rebuild.",
                      stand_w=360)
    y = pg.steps(L, y - 20, R - L, [
        "Tick off the fifteen parts against the parts list, and every screw, nut and washer against the hardware "
        "list. Look for cracks, chips in the primer and bent railing posts.",
        "Check the window sleeve and lantern glass are clean and evenly frosted, and that the light former's "
        "clip slots are clear.",
        "Try each captive nut in its slot, on its own: it should push in with a fingertip or the tip of a small "
        "screwdriver and stay there. If a real-brass part came tapped, it has no nut slot: it needs no nut.",
        "Try the keyed joints by hand, without screws: cream band on the base, red band on the cream band, gallery "
        "on the tower, frame in the gallery, cap on the frame. Each goes on only one way and should need no force.",
        "Brush off any dust with a soft brush and wipe with a barely damp, lint-free cloth."], style=BODY_S, gap=3)
    y = pg.box(y - 12, f"Cut the rod to {fr.ROD_LENGTH} mm", [
        f"The rod <b>must be {fr.ROD_LENGTH} mm long</b> (179.5 to 180.5). Longer, and its end stands above the tower's "
        "rim, so the stack won't stand flat in step 9; shorter, and there isn't enough thread for the nyloc nut.",
        f"Measure {fr.ROD_LENGTH} mm from a clean end and wrap tape at the mark. Clamp the rod beside the mark, "
        "wearing safety glasses, and cut square with a junior hacksaw.",
        "File the cut end flat and take the sharp edge off. Run an M5 nut on and off both ends: it should turn "
        "freely by hand. Measure again."], color=RED, style=BODY_S)
    y = pg.image("03_rod", L + 30, y - 14, width=R - L - 60, height=90, align="center")
    pg.checkpoint(y - 20, f"every part and fastener is there and undamaged, every nut fits its slot, the keyed "
                  f"joints go together by hand, and the rod measures {fr.ROD_LENGTH} mm with clean ends.")


def step2(c):
    pg = Page(c, "Step 2", 6)
    y = heading_block(pg, "Step 02", "Paint",
                      "A brush and a foam roller, water-based satin enamel and thin coats. No spraying and no clear "
                      "coat: the satin enamel is the finish.", stand_w=400)
    rows = [("Cream satin", "Cream band; tower outside"), ("Oxblood red satin", "Red band; cap outside"),
            ("Satin black", "Base outside"), ("Matte black", "Inside the tower and the cap (the light block)"),
            ("Brass", "Gallery and railing, lantern frame and floor (top), knob, finial, nameplate (Step 3)"),
            ("No paint", "Bottom plate, window sleeve, light former, lantern glass")]
    y = pg.table(L, y - 18, ["Colour", "Parts"], rows, [150, R - L - 150],
                 swatch=[SW[k] for k in ("cream", "red", "black", "matte", "brass", "frost")])
    col = (R - L) / 2 - 10
    pg.heading(L, y - 22, "Brush and roller")
    ya = pg.steps(L, y - 34, col, [
        "Stir the enamel well; don't shake it (bubbles). Pour a little into a cup and close the tin.",
        "Mask the faces to leave unpainted (the next three pages) with low-tack tape. Plug small holes and slots "
        "with a twist of tape or a cocktail stick.",
        "Load the roller lightly and roll off the excess on paper. Roll the large smooth faces in one direction, "
        "then lay off with one light pass from top to bottom.",
        "Brush what the roller can't reach: edges, the knob pocket, and the sides of each window, which show "
        "from outside. Finish each area with one stroke in one direction."],
        style=BODY_XS, gap=2, num_w=20)
    x2 = L + col + 20
    pg.heading(x2, y - 22, "Thin coats")
    yb = pg.steps(x2, y - 34, R - x2, [
        "Two or three thin coats; the first may let the primer show through. Thick coats fill the fits and sag.",
        "Inside the tower and the cap: two brushed coats of matte black, from both ends of the tower. Keep it thin: "
        "the window sleeve slides past it with only 0.4 mm to spare.",
        "Peel the tape while the last coat is still soft, pulling it back on itself.",
        "A brush hair or a speck: let it dry, rub it flat with P600 and brush a thin coat over it."],
        style=BODY_XS, gap=2, num_w=20, first=5)
    y = pg.para(L, min(ya, yb) - 8, R - L, "<b>Drying times.</b> Water-based enamel is typically touch-dry in one "
                "to two hours and ready for the next coat after four to six; it reaches full hardness in about a "
                "week. Brands vary, so check the tin. Don't assemble painted parts for at least 48 hours.", NOTE)
    pg.para(L, y - 12, R - L, "The faces to leave unpainted, part by part, are overleaf; this step's checkpoint "
            "comes after them.", CAP)


ZONE_PAGES = [["base", "band_cream", "band_red", "tower"], ["knob", "nameplate", "gallery", "lantern_frame"],
              ["lantern_floor", "cap", "finial"]]
VIEW_B = {"base": "from below, plate off", "nameplate": "from behind", "band_cream": "from below",
          "band_red": "cut through, from below", "knob": "from behind", "tower": "cut through, from below",
          "gallery": "from below", "lantern_floor": "from below", "lantern_frame": "cut through",
          "cap": "from below", "finial": "from below"}


def zone_pages(c, number):
    for i, keys in enumerate(ZONE_PAGES):
        pg = Page(c, "Step 2, continued", number + i)
        pg.kicker(H - 110, f"Step 02, continued, {i + 1} of {len(ZONE_PAGES)}")
        pg.title(H - 145, "Faces to leave unpainted", size=26)
        pg.rule(L, H - 158)
        y = H - 172
        # key
        kx = L
        for col, lab in (("#4F86C6", "leave unpainted: mask these"), ("#C4A15A", "paint the part's colour"),
                         ("#1F1D1C", "matte black (tower and cap insides)")):
            c.setFillColor(HexColor(col))
            c.setStrokeColor(HAIR)
            c.rect(kx, y - 8, 8, 8, stroke=1, fill=1)
            c.setFont("Garamond", 9.4)
            c.setFillColor(INK)
            c.drawString(kx + 13, y - 7, lab)
            TEXT.append(lab)
            kx += 14 + pdfmetrics.stringWidth(lab, "Garamond", 9.4) + 22
        y -= 20
        for k in keys:
            c.setFont("Garamond-Medium", 11.5)
            c.setFillColor(INK)
            c.drawString(L, y - 14, f"{PN[k]}  {NAME[k]}")
            TEXT.append(NAME[k])
            low = pg.image(f"04_zones_{k}", L, y - 20, width=300, height=108, align="left")
            tx = L + 312
            ty = pg.para(tx, y - 20, R - tx, f"<b>Leave unpainted:</b> {unpainted(k)}", BODY_XS)
            ty = pg.para(tx, ty - 4, R - tx, f"Paint: {FINISH[k][1][0].lower()}{FINISH[k][1][1:]}. Left: "
                         f"{'from the front' if k in ('knob', 'nameplate') else 'from above'}; right: {VIEW_B[k]}.", CAP)
            y = min(low, ty) - 10
            c.setStrokeColor(HAIR)
            c.setLineWidth(0.4)
            c.line(L, y, R, y)
            y -= 4
        if i == len(ZONE_PAGES) - 1:
            y = pg.para(L, y - 10, R - L, "<b>No paint at all:</b> bottom plate, window sleeve, light former and "
                        "lantern glass. The fits allow about 0.15 mm of paint on each painted face; a fit face "
                        "painted by mistake is what makes a joint stiff.", BODY_S)
            pg.checkpoint(y - 18, "every painted part is evenly coloured with no bare patches or runs, the insides "
                          "of the tower and cap are matte black, every fit face is bare, and the tape is off.")
        c.showPage()


def step3(c, number):
    pg = Page(c, "Step 3", number)
    y = heading_block(pg, "Step 03", "The brass parts",
                      "Six parts are brass: the gallery and railing, lantern frame, lantern floor, knob, finial and "
                      "nameplate. Your kit has them in real brass, or in primed resin.", stand_w=420)
    y = pg.image("05_brass", L, y - 12, width=R - L, height=110, align="center")
    col = (R - L) / 2 - 12
    top = y - 24
    pg.heading(L, top, "Real brass: no paint")
    ya = pg.steps(L, top - 12, col, [
        "Don't paint it. Wash off any machining oil in warm soapy water and dry it straight away.",
        "Handle it with clean cotton gloves from now on: fingerprints tarnish brass.",
        "Nameplate: the FARO letters come filled black from the supplier. If a letter is missed, brush a little "
        "black enamel in and wipe the face clean with a damp cloth before it dries.",
        "A part that came tapped has no nut: its screw goes straight into the thread.",
        "Brass is hard, but the screws still go into nuts in resin on the other side: snug only."],
        style=BODY_XS, gap=2, num_w=20)
    x2 = L + col + 24
    pg.heading(x2, top, "Primed resin: paint it")
    yb = pg.steps(x2, top - 12, R - x2, [
        "Mask the faces to leave unpainted, as for the other parts (Step 2).",
        "Brush two thin coats of gloss black and let them harden overnight: the black under the metallic gives "
        "it the depth of real brass.",
        "Brush on the metallic brass in one thin coat, every stroke in the same direction, like a brushed grain. "
        "A second thin coat only if it looks patchy.",
        "Railing: a small soft brush, a little paint at a time; clear any paint bridging the posts with a "
        "cocktail stick while it's wet.",
        "Knob: wipe the metallic out of the emblem grooves with a damp brush, so their floors stay dull. "
        "Nameplate: brush black into the etched FARO letters and wipe the face clean before it dries.",
        "No clear coat: it dulls the metallic."],
        style=BODY_XS, gap=2, num_w=20)
    pg.checkpoint(min(ya, yb) - 18, "the brass parts look like brass: clean and unmarked if they are real, an even "
                  "metallic with a dark depth if they are resin, the railing posts clear, FARO reads in black, and "
                  "every fit face is bare.")


ROD_BELOW_FOOT = fr.Z_RED - fr.ROD_BOTTOM      # rod sticking out below the tower's foot (at Z_RED) after step 2
ROD_UNDER_RIM = fr.Z_T1 - fr.ROD_TOP           # its top end below the tower's rim
ASSEMBLY = [  # (title, text, image); the order and the fasteners are faro_resin.STEPS
    ("Captive nuts", "Push every nut into its slot, flats first, with a fingertip or a small screwdriver until its "
     "hole lines up: 4 x M3 in the base bosses and 1 x M3 in the nameplate column; 1 x M3 in the red band (knob); "
     "3 x M3 in the tower columns; 3 x M2.5 in the gallery lugs; 1 x M2 in the finial stem. Press one M5 nut up "
     "into the hex pocket under the tower spider.", "06_01_nuts"),
    ("Rod onto the tower", f"Lay the tower on its side so both ends are in view. Thread the {fr.ROD_LENGTH} mm rod "
     "down through the spider into the pocketed nut, add a large washer and the second M5 nut on top, and tighten "
     "with the 8 mm socket. <b>Check with a ruler:</b> held against the tower's foot, "
     f"<b>{ROD_BELOW_FOOT:.1f} mm</b> of rod sticks out below it ({ROD_BELOW_FOOT - 0.5:.1f} to "
     f"{ROD_BELOW_FOOT + 0.5:.1f}); laid across the top rim, the ruler clears the rod end by about "
     f"{ROD_UNDER_RIM:.1f} mm. If not, loosen the top nut, turn the rod, and tighten again.",
     "06_02_rod"),
    ("Window sleeve", "Slide the frosted sleeve into the tower from the bottom, over the rod, until it stops under "
     "the spider. It covers all five windows. (Or leave it out until step 8 and stand it on the red band there.)",
     "06_03_sleeve"),
    ("Nameplate", "Base upside down, bottom plate off. Push the nameplate's tab through the slot in the base front, "
     "letters upright. From below, drive the M3 x 16 cap screw up through the column and the tab into its nut "
     "(2.5 mm hex key). Snug only.", "06_04_nameplate"),
    ("Base and bands", "Base the right way up. Set the cream band on it: its pegs go into the base, and the large "
     "peg only fits one hole. Then the red band: its key tab goes into the cream band's notch, knob hole to the "
     "front.", "06_05_stack"),
    ("Knob", "Push the knob's D-shaped spigot through the red band's front, emblem upright (it only fits that "
     "way). From above, through the small hole in the baffle, drive the M3 x 16 cap screw down through the boss "
     "and the spigot into its nut (2.5 mm hex key). Snug only.", "06_06_knob"),
    ("Fairy lights", "Stand the light former in its seat on the baffle, feed the lights in through the rear port "
     "and wind them up the former. Overleaf in detail.", "06_07_lights"),
    ("Tower", "Only the spider above holds the sleeve, so it slides out of the foot once the tower is upright. "
     "Easiest: stand the sleeve on the red band's spigot ring first, over the former, then lower the tower straight "
     "down over it. Or press the sleeve up with two fingers through the foot and let go only as the foot meets the "
     "spigot. The rod goes down through the former, the baffle and the base; the key tab finds the foot's notch.", "06_08_tower"),
    ("Tighten the stack", "Stand the whole stack upside down on the tower's rim: the rod end, the top nut and the "
     "columns are all below the rim, so it stands flat. Fit a large washer and the nyloc nut on the rod end and "
     "tighten with the 8 mm socket until snug.", "06_09_nyloc"),
    ("Glow test", "Turn it the right way up and plug in the lights. All five windows should glow evenly, and "
     "nothing else should: no light at the joints or the base. A dark window: see Troubleshooting.", "06_10_glow"),
    ("Gallery", "Lower the gallery onto the tower top, its key tab into the notch. Drive the 3 x M3 x 12 "
     "countersunk screws down through its lugs into the column nuts (2 mm hex key), until the heads sit flush.",
     "06_11_gallery"),
    ("Lantern", "Frame upside down: drop the glass in through the bottom ring until it stops. Push the floor in, "
     "wide lug into the wide slot, and turn it 15 degrees until it stops. Turn the frame over and set it in the "
     "gallery seat, its notch over the tooth. Drive the 3 x M2.5 x 10 countersunk screws down through the floor "
     "into the gallery nuts (1.5 mm hex key, through the open top).", "06_12_lantern"),
    ("LED puck", "Switch the puck on and set it on the lantern floor.", "06_13_puck"),
    ("Finial", "Push the finial's stem into the cap's collar. With the cap upside down, drive the M2 x 6 cap "
     "screw up into the stem from inside the cap (1.5 mm hex key). Tiny screw: stop the moment it's snug.",
     "06_14_finial"),
    ("Cap", "Lugs over the slots: drop the cap onto the lantern (1) and turn it 20 degrees clockwise, seen from "
     "above, until it stops (2). It lifts off the same way, to reach the puck.", "06_15_cap"),
    ("Bottom plate and felt", "Lamp upside down on a towel. Optional ballast: slide 10 steel washers over each of "
     "the four bosses. Set the bottom plate in the rebate and drive the 4 x M3 x 8 countersunk screws (2 mm hex "
     "key) until flush. Stick the felt in its recess.", "06_16_bottom"),
]
if len(ASSEMBLY) != len(fr.STEPS):
    raise LayoutError("the manual's assembly steps don't match faro_resin.STEPS")
IMG_W, IMG_H = 220, 130


def assembly_rows(pg, y, rows, first, img_w=IMG_W, img_h=IMG_H):
    c = pg.c
    for k, (title, text, img) in enumerate(rows):
        n = first + k
        low = pg.image(img, L, y, width=img_w, height=img_h, align="center")
        x = L + img_w + 22
        c.setFont("Garamond", 20)
        c.setFillColor(RED)
        c.drawString(x, y - 17, f"{n:02d}")
        c.setFont("Garamond-Medium", 11.5)
        c.setFillColor(INK)
        c.drawString(x + 32, y - 15, title)
        TEXT.append(title)
        ty = pg.para(x + 32, y - 22, R - x - 32, text, BODY_S)
        y = min(low, ty) - 9
        c.setStrokeColor(HAIR)
        c.setLineWidth(0.4)
        c.line(L, y, R, y)
        y -= 10
    return y


def assembly_first(c, number):
    pg = Page(c, "Step 4, assembly", number)
    pg.kicker(H - 110, "Step 04, assembly, 1 of 5")
    pg.title(H - 145, "Assembly order", size=26)
    y = pg.para(L, H - 158, R - L, "Sixteen steps, in this order. In each picture the new part is in full colour "
                "with a red outline, the parts already in place are a little lighter, and each screw is in steel "
                "with an arrow for the way it goes in.", BODY_S)
    y = pg.box(y - 8, "Don't overtighten", [
        "Every screw goes into a nut held in printed resin, and the rod clamps the printed stack: tighten until "
        "the part stops moving and the head just seats, then stop. Use the short arm of the hex key, with "
        "fingertip force.",
        "Take most care with the M2 finial screw (step 14), the three M2.5 lantern floor screws (12), the M3 knob "
        "and nameplate screws (4 and 6), and the M5 nyloc (9): stop as soon as the washer is pulled flat.",
        "Countersunk screws (gallery, lantern floor, bottom plate) stop when the head is flush. Going further "
        "splits the lug or pulls the nut through."], style=BODY_XS)
    title, text, img = ASSEMBLY[0]
    y -= 14
    c.setFont("Garamond", 20)
    c.setFillColor(RED)
    c.drawString(L, y - 17, "01")
    c.setFont("Garamond-Medium", 11.5)
    c.setFillColor(INK)
    c.drawString(L + 32, y - 15, title)
    TEXT.append(title)
    y = pg.para(L + 32, y - 22, R - L - 32, text, BODY_S)
    y = pg.image(img, L, y - 6, width=R - L, height=110, align="center") - 9
    c.setStrokeColor(HAIR)
    c.setLineWidth(0.4)
    c.line(L, y, R, y)
    y = assembly_rows(pg, y - 10, ASSEMBLY[1:3], 2, img_h=112)
    c.showPage()
    return number + 1


def assembly_pages(c, number):
    """Steps 4 to 16, four to a page, with the fairy lights in detail after step 8."""
    number = assembly_first(c, number)
    chunks = [(ASSEMBLY[3:7], 4), (ASSEMBLY[7:11], 8), (ASSEMBLY[11:14], 12), (ASSEMBLY[14:16], 15)]
    for i, (rows, first) in enumerate(chunks):
        pg = Page(c, "Step 4, assembly", number)
        pg.kicker(H - 110, f"Step 04, assembly, {i + 2} of 5")
        pg.title(H - 145, "Assembly, continued", size=26)
        pg.rule(L, H - 158)
        big = {4: (220, 150), 3: (250, 178), 2: (260, 200)}[len(rows)]
        y = assembly_rows(pg, H - 172, rows, first, img_w=big[0], img_h=big[1])
        if first == 15:
            pg.checkpoint(y - 4, "every screw is snug and none has stripped, all five windows and the lantern glow, "
                          "the cap twists on and off, and the lamp stands level on its felt.")
        c.showPage()
        number += 1
        if first == 4:
            lights_page(c, number)
            c.showPage()
            number += 1
    return number


def lights_page(c, number):
    pg = Page(c, "Step 4, assembly", number)
    pg.kicker(H - 110, "Step 04, assembly, step 07 in detail")
    pg.title(H - 145, "Winding the fairy lights", size=26)
    h = fr.HELIX
    turns = (h["z1"] - h["z0"]) / h["pitch"]
    y = pg.para(L, H - 160, 390, "The lights wind up a clear tube in the middle of the tower, so they sit in an "
                "even spiral behind all five windows.", STAND)
    pg.rule(L, y - 12)
    top = y - 30
    low = pg.image("07_lights_detail", L - 6, top + 6, width=230, height=300, align="center")
    x = L + 236
    yy = pg.steps(x, top, R - x, [
        "Stand the light former in its round seat on the red band's baffle, beside the small wire hole.",
        "Feed the LED end of the string in through the port at the back of the base, up through the hole in the "
        "base top, through the bands and out of the wire hole in the baffle.",
        f"Start the spiral at the bottom of the former. Press the wire into each clip slot in turn, 8 to a turn, "
        f"about {turns:.0f} turns: that takes the whole metre of lights.",
        "Push the end of the string into the hole at the top of the spiral.",
        "Pull back any slack into the base and leave it loosely coiled there. The plug stays outside, behind "
        "the lamp.",
        "Plug in and check every LED lights now, while the former is easy to reach."], style=BODY_S, gap=3)
    yy = pg.para(x, yy - 6, R - x, f"<b>Where they sit.</b> The spiral runs from {h['z0'] + 0.8:.0f} to "
                 f"{h['z1'] + 0.8:.0f} mm above the table, {fr.FORMER_R:.0f} mm from the middle, about 25 mm "
                 "inside the frosted sleeve, which spreads their light across the windows. The wire never touches "
                 "the rod, and nothing presses on it once the tower is on.", NOTE)
    pg.image("06_07_lights", x, min(yy, low) - 10 if yy > low else yy - 10, width=R - x, height=150, align="center",
             caption="The string's path: in at the back, up through the base and bands, round the former.")


def step5(c, number):
    pg = Page(c, "Step 5", number)
    y = heading_block(pg, "Step 05", "Light it and photograph",
                      "The fairy lights make the windows glow, and the LED puck lights the lantern, as the real "
                      "lamp's light would.", stand_w=300)
    colw = 262
    pg.heading(L, y - 22, "Testing the lantern")
    yy = pg.steps(L, y - 34, colw, [
        "Turn the cap 20 degrees anticlockwise and lift it off.",
        "Switch the puck on and set it back on the lantern floor. Refit the cap.",
        "Switch off the room lights, and judge it. Note what you see for the lighting partner."],
        style=BODY_S, gap=3)
    pg.heading(L, yy - 16, "What good looks like")
    yy = pg.bullets(L, yy - 28, colw, [
        "It softly lights the nearby wall and surface, like a mood lamp.",
        "The windows glow evenly, and no light escapes anywhere else.",
        "The frosted lantern is bright without glaring, and the light is warm."])
    pg.heading(L, yy - 16, "Photographs")
    yy = pg.bullets(L, yy - 28, colw, [
        "Two sets: soft daylight with the lamp off; dusk with the lamp on.",
        "A plain backdrop, plus one styled shelf scene with books and a plant.",
        "Front, side, three-quarter, rear, lantern close-up, nameplate.",
        "Keep the fairy-light lead and power bank out of shot, behind the lamp."])
    x2 = L + colw + 20
    y2 = pg.image("08_cutaway", x2, y - 18, width=R - x2, height=330, align="center",
                  caption="Inside: the lights on the former, the rod, and the puck on the lantern floor.")
    pg.checkpoint(min(yy, y2) - 22, "the windows and the lantern glow softly, the test record is filled in, and "
                  "both photo sets are taken.")


def troubleshooting(c, number):
    pg = Page(c, "Troubleshooting", number)
    y = heading_block(pg, "Reference", "Troubleshooting",
                      "Every part is screwed, keyed or twisted in place, so any part can come off again. Let "
                      "paint harden fully before rubbing it down or recoating.", stand_w=400)
    rows = [("A part won't go on, or is stiff", "Check its key lines up with the notch. Then look for paint on a "
             "fit face (the blue faces in Step 2): shave it off with a craft knife and rub with P600."),
            ("Cap won't twist on", "Paint on the lugs, the cap's spigot or the frame's lip: all should be bare. "
             "Clear them with P600 and try again before repainting anything."),
            ("A screw spins and won't tighten", "Its nut has dropped out or stripped its slot. Take the screw out, "
             "push a new nut home with a screwdriver, and tighten it only until snug."),
            ("A screw won't start", "The nut isn't fully home, so its hole doesn't line up. Push it further in "
             "and look through the hole before trying again."),
            ("Brush marks or ridges", "Let it harden, rub flat with P600 and add one thin coat, laid off in one "
             "direction. Next time, a lighter load on the brush or roller."),
            ("Paint run or sag", "Let it harden, rub it flat with P600 and brush a thin coat over it."),
            ("Paint between the railing posts", "Clear it with a cocktail stick while wet; once dry, pick it out "
             "gently with the tip of a craft knife."),
            ("Metallic looks patchy", "A second thin coat over the dry first one, every stroke the same way."),
            ("The sleeve won't slide in", "The black inside the tower is too thick. Rub down the thick spots with "
             "P600 wrapped round a stick; the sleeve has 0.4 mm to spare."),
            ("A window is dark or patchy", "Undo the nyloc (step 9), lift the tower off (step 8), and space the "
             "lights out in their slots so the LEDs are even up the spiral. Reassemble and test again."),
            ("Light shows at a joint", "Give the inside of the tower or cap a second coat of matte black, and check "
             "the sleeve is pushed right up under the spider."),
            ("The rod is too long or short", f"It must be {fr.ROD_LENGTH} mm: too long, and it stands above the tower "
             "rim, so the stack rocks in step 9; too short, and the nyloc won't hold. Cut a new one."),
            ("Lamp wobbles", "Check the felt is flat and fully stuck. If you added ballast washers, put the same "
             "number on every boss.")]
    pg.table(L, y - 24, ["Problem", "Fix"], rows, [160, R - L - 160], style=BODY_XS)


def record(c, number):
    pg = Page(c, "Record", number)
    y = heading_block(pg, "Reference", "Test record",
                      "Write down what you learn before changing anything. It becomes the brief for the production "
                      "lighting partner.", stand_w=380)
    y -= 24
    for lab in ("LED puck used", "Fairy lights used", "Power source", "Distance to wall"):
        c.setFont("Garamond", 10.5)
        c.setFillColor(INK)
        c.drawString(L, y, lab)
        TEXT.append(lab)
        c.setStrokeColor(HAIR)
        c.setLineWidth(0.5)
        c.line(L + 120, y - 2, R, y - 2)
        y -= 24
    y -= 8
    scales = [("Brightness", "Too dim", "About right", "Too bright"), ("Warmth", "Too cool", "About right", "Too warm"),
              ("Glare", "None", "Mild", "Distracting"), ("Diffusion", "Even", "Some hot spots", "Hot spots"),
              ("Wall glow", "Weak", "Soft mood light", "Strong")]
    for row in scales:
        c.setFont("Garamond", 10.5)
        c.setFillColor(INK)
        c.drawString(L, y, row[0])
        TEXT.extend(row)
        for k, opt in enumerate(row[1:]):
            x = L + 120 + k * 120
            c.setStrokeColor(GOLD)
            c.setLineWidth(0.6)
            c.circle(x + 4, y + 3.5, 4, stroke=1, fill=0)
            c.setFillColor(INK)
            c.drawString(x + 14, y, opt)
        y -= 24
    pg.heading(L, y - 14, "Notes for the lighting partner")
    y -= 26
    for k in range(5):
        c.setStrokeColor(HAIR)
        c.line(L, y - k * 22, R, y - k * 22)
    y -= 5 * 22 + 16
    pg.heading(L, y, "Before you finish")
    y -= 18
    for t in ("Every screw snug, none stripped", "Cap twists on and off", "All five windows glow, and nothing else",
              "Puck switched off when not testing", "Lead and power bank hidden in photos",
              "Changes noted for prototype two"):
        c.setStrokeColor(GOLD)
        c.setLineWidth(0.6)
        c.rect(L, y - 1, 8, 8, stroke=1, fill=0)
        c.setFont("Garamond", 10.5)
        c.setFillColor(INK)
        c.drawString(L + 16, y, t)
        TEXT.append(t)
        pg._check(y - 2, t)
        y -= 20


def main():
    TEXT.clear()
    PAGES.clear()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT), pagesize=A4)
    c.setTitle("Faro, prototype build manual (glue-free kit)")
    c.setAuthor("Bathsheva London")
    c.setSubject("Rosso, glue-free resin kit")
    for fn in (cover, before_you_begin, parts_page, hardware_page, step1, step2):
        fn(c)
        c.showPage()
    n = 7
    zone_pages(c, n)
    n += len(ZONE_PAGES)
    step3(c, n)
    c.showPage()
    n = assembly_pages(c, n + 1)
    for fn in (step5, troubleshooting, record):
        fn(c, n)
        c.showPage()
        n += 1
    c.save()
    print(OUT, f"{OUT.stat().st_size / 1e6:.1f} MB, {len(PAGES)} pages")
    return OUT


BANNED = ("glue", "epoxy", "araldite", "diffuser", "spray", "respirator", "coin", "clear coat", "clear-coat",
          "lacquer")
ALLOWED = ("glue-free", "no spraying", "no clear coat")   # the only ways these words may appear


def banned_words(texts=None):
    """Words from the glued, sprayed prototype that must not appear in this manual."""
    found = []
    for t in texts if texts is not None else TEXT:
        low = re.sub(r"<[^>]+>", "", t).lower()
        for ok in ALLOWED:
            low = low.replace(ok, "")
        for w in BANNED:
            if w in low:
                found.append((w, t[:80]))
    return found


if __name__ == "__main__":
    main()
    for p_ in PROBLEMS:
        print("LAYOUT:", p_)
    bad = banned_words()
    if bad:
        raise SystemExit(f"words from the glued prototype: {bad}")
