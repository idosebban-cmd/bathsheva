"""Supplier quote pack for one Faro prototype kit, from the resin reprint design (app/cad/faro_resin.py).

The geometry is the resin set's, unchanged: one STEP per part (placed as its STL in docs/resin-print/faro), an
assembled STEP with the hardware, and a two-sheet PDF drawing per part. The drawings are sectioned from the
assembled lamp, so every fit is found and measured rather than typed in: a face of the part that another part or
fastener comes within FIT_GAP of is a fit or bearing face. Under PAINT_GAP it is left bare (masked before priming);
at or above it the clearance already allows for primer and paint. The resin parts are delivered primed, not painted:
we paint them ourselves. Nothing here contains cost estimates or targets.

    backend/.venv/bin/python scripts/build_resin_quote_pack.py
"""
from __future__ import annotations

import csv
import io
import math
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from build123d import Compound, Plane, Rectangle, Shape, export_step

from app.cad import faro_resin as fr
from app.services.factory_pack import Block, rfq_markdown, rfq_pdf

ROOT = Path(__file__).resolve().parents[3]
PRINT_SET = ROOT / "docs" / "resin-print" / "faro"
OUT = PRINT_SET / "quote-pack"
ZIP_NAME = "Faro_prototype_kit_quote_pack.zip"
EMAIL_ZIP_NAME = "Faro_prototype_kit_quote_pack_email.zip"   # no stl/ or test-pieces/, to attach to an email
EMAIL_ZIP_MAX_MB = 15
CONTACT_LINE = "Contact details are in the covering email. Delivery to London, UK."   # no personal details here
TITLE = "Faro prototype kit: request for quotation"

FIT_GAP = 0.6  # mm: closer than this to another part or a fastener is a fit or bearing face
PAINT_GAP = fr.CLEAR_PAINTED - 0.01  # clearances from here up already allow for brushed paint on the face

BRASS_PARTS = ["gallery", "lantern_frame", "lantern_floor", "knob", "finial", "nameplate"]
GLASS_PARTS = ["lantern_glass"]
BRASS_MARK = "Real brass preferred, primed resin (unpainted) as the cheaper option"
GLASS_MARK = "Frosted glass preferred, frosted clear resin as the cheaper option"
NO_PAINT = {"base_plate", "sleeve", "light_former", "lantern_glass"}
PRIMED = ("Sanded smooth and primed, ready for brush or roller painting; fit faces masked and left bare. "
          "We paint it ourselves: no paint or clear coat from you")
BRASS_PREFERRED = ("Real brass preferred: CW614N (CZ121) or similar free-machining brass, brushed satin grain, "
                   "clear lacquer")
BRASS_CHEAPER = "Cheaper option: tough resin, primed and unpainted (as the other resin parts)"
GLASS_PREFERRED = "Frosted glass preferred: borosilicate tube, frosted (acid-etched or sandblasted) inside or out"
GLASS_CHEAPER = "Cheaper option: frosted clear resin (clear resin, sanded or bead-blasted to an even frost)"
BRASS_FINISH = "Real brass: brushed satin grain, clear lacquer. Primed resin: " + PRIMED[0].lower() + PRIMED[1:]

# Per part: (material, finish). Brass and glass parts carry both options. The resin parts go out primed only.
MATERIALS: dict[str, tuple[str, str]] = {
    "base": ("Tough resin, opaque", PRIMED),
    "base_plate": ("Tough resin, opaque", "Sanded smooth; no primer or paint (hidden under the felt)"),
    "nameplate": (f"{BRASS_MARK}. {BRASS_PREFERRED}. {BRASS_CHEAPER}",
                  "Real brass: brushed satin grain, clear lacquer, the etched FARO letters filled black by you. "
                  "Primed resin: " + PRIMED[0].lower() + PRIMED[1:]),
    "band_cream": ("Tough resin, opaque", PRIMED),
    "band_red": ("Tough resin, opaque", PRIMED),
    "knob": (f"{BRASS_MARK}. {BRASS_PREFERRED}. {BRASS_CHEAPER}",
             "Real brass: brushed satin grain, clear lacquer, emblem groove floors left matte. "
             "Primed resin: " + PRIMED[0].lower() + PRIMED[1:]),
    "tower": ("Tough resin, opaque", PRIMED + ". Inside: primed only"),
    "sleeve": ("Clear resin, sanded (frosted)", "None"),
    "light_former": ("Clear resin", "None"),
    "gallery": (f"{BRASS_MARK}. {BRASS_PREFERRED}. {BRASS_CHEAPER}", BRASS_FINISH + " (gallery and railing one part)"),
    "lantern_floor": (f"{BRASS_MARK}. {BRASS_PREFERRED}. {BRASS_CHEAPER}", BRASS_FINISH),
    "lantern_frame": (f"{BRASS_MARK}. {BRASS_PREFERRED}. {BRASS_CHEAPER}", BRASS_FINISH),
    "lantern_glass": (f"{GLASS_MARK}. {GLASS_PREFERRED}. {GLASS_CHEAPER}", "Frosted, even; no paint"),
    "cap": ("Tough resin, opaque", PRIMED + ". Inside: primed only"),
    "finial": (f"{BRASS_MARK}. {BRASS_PREFERRED}. {BRASS_CHEAPER}", BRASS_FINISH),
}

# Hardware: what the supplier quotes and supplies with the kit, and what we supply ourselves
SUPPLIED_BY_US = ("USB copper-wire fairy lights", "Battery LED puck light", "Self-adhesive felt")
OPTIONAL_HARDWARE = ("Washer, form A, steel (optional ballast)",)
FRAGILE = [
    f"Gallery railing: {fr.RAIL_POSTS} posts and two rings, all Ø{fr.RAIL_POST_D:g} mm, {fr.RAIL_H:g} mm tall, "
    "printed as one with the gallery (or, in brass, soldered or brazed to it).",
    "Lantern frame: the thin mullions between its two rings, and the lip the cap's bayonet lugs turn under.",
    "Lugs and keys: the cap's bayonet lugs, the lantern floor's twist lugs, the key tabs and the pegs.",
    "Finial stem and its M2 nut pocket; the nameplate tab and its M3 nut pocket.",
    "The light former's clip slots (a helix of small slots round a Ø20 mm clear tube).",
]


def hardware_quoted() -> list[tuple[str, str, int, str]]:
    """The hardware lines the supplier quotes and supplies (the rod cut to length), optional ballast included."""
    rows = []
    for item, size, qty, where in fr.HARDWARE:
        if item.startswith(SUPPLIED_BY_US):
            continue
        if item.startswith("Threaded rod"):
            size = f"M5, cut to {fr.ROD_LENGTH} mm, ends deburred (nut runs on by hand at both ends)"
        rows.append((item, size, qty, where))
    return rows


def hardware_ours() -> list[tuple[str, str, int, str]]:
    return [h for h in fr.HARDWARE if h[0].startswith(SUPPLIED_BY_US)]


# Fastener at each hardware body (key prefix -> what it is)
FASTENERS = [
    ("column_nut", "M3 hex nut, 5.5 AF x 2.4", "nut"), ("gallery_screw", "M3 x 12 countersunk screw", "screw"),
    ("floor_nut", "M2.5 hex nut, 5 AF x 2", "nut"), ("floor_screw", "M2.5 x 10 countersunk screw", "screw"),
    ("finial_nut", "M2 hex nut, 4 AF x 1.6", "nut"), ("finial_screw", "M2 x 6 socket cap screw", "screw"),
    ("knob_nut", "M3 hex nut, 5.5 AF x 2.4", "nut"), ("knob_screw", "M3 x 16 socket cap screw", "screw"),
    ("nameplate_nut", "M3 hex nut, 5.5 AF x 2.4", "nut"), ("nameplate_screw", "M3 x 16 socket cap screw", "screw"),
    ("plate_nut", "M3 hex nut, 5.5 AF x 2.4", "nut"), ("plate_screw", "M3 x 8 countersunk screw", "screw"),
    ("rod_nut_lower", "M5 hex nut, 8 AF x 4", "nut"), ("rod_nut_top", "M5 hex nut, 8 AF x 4", "loose"),
    ("rod_nyloc", "M5 nyloc nut", "loose"), ("rod_washer", "M5 washer DIN 9021", "loose"),
    ("tie_rod", "M5 threaded rod", "rod"),
]


def fastener_of(key: str) -> tuple[str, str]:
    for prefix, text, role in FASTENERS:
        if key.startswith(prefix):
            return text, role
    return key.replace("_", " "), "other"


def part_numbers() -> dict[str, str]:
    return {p["key"]: f"FR-{i + 1:02d}" for i, p in enumerate(fr.PARTS)}


def unpainted_text(key: str) -> str:
    """The resin set's list of faces to leave unpainted, for this part."""
    if key in NO_PAINT:
        return "No primer or paint on this part."
    name = fr.PART_NAMES[key]
    for line in fr.UNPAINTED:
        head, _, rest = line.partition(":")
        names = [n.strip().lower() for n in head.replace(" and ", ",").split(",")]
        if name.lower() in names or key.replace("_", " ") in names:
            rest = rest.strip()
            # the resin set says how we paint the insides; the supplier only primes them
            kept = [x for x in re.split(r"(?<=\.)\s+", rest) if "black" not in x.lower()]
            if len(kept) < len(re.split(r"(?<=\.)\s+", rest)):
                kept.append("The rest of the inside: primed only." if "inside" in " ".join(kept) else
                            "Inside: primed only.")
            rest = " ".join(kept)
            return rest[:1].upper() + rest[1:]
    return ""


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------


@dataclass
class Cut:
    """A plane section of the assembled lamp, in 2D drawing coordinates (mm)."""
    loops: dict[str, list[np.ndarray]]  # body -> closed polylines
    title: str


def _edge_points(edge, to2d) -> list[tuple[float, float]]:
    n = 1 if edge.geom_type.name == "LINE" else max(8, int(edge.length / 0.25))
    return [to2d(edge.position_at(i / n)) for i in range(n)]


def _cut_body(shape: Shape, plane: Plane, to2d) -> list[np.ndarray]:
    r = shape & (plane * Rectangle(2000, 2000))
    if r is None:
        return []
    out = []
    for f in r.faces():
        for w in [f.outer_wire(), *f.inner_wires()]:
            pts = []
            for e in w.edges():
                pts += _edge_points(e, to2d)
            if len(pts) >= 3:
                out.append(np.array(pts))
    return out


def _bodies(m: fr.ResinModel) -> dict[str, Shape]:
    b = dict(m.parts)
    b.update(m.hardware)
    b["led_puck"] = m.extras["led_puck"]
    return b


def _near(shape: Shape, other: Shape, pad: float = 2.0) -> bool:
    a, b = shape.bounding_box(), other.bounding_box()
    return not (a.max.X + pad < b.min.X or b.max.X + pad < a.min.X or a.max.Y + pad < b.min.Y or
                b.max.Y + pad < a.min.Y or a.max.Z + pad < b.min.Z or b.max.Z + pad < a.min.Z)


def section(m: fr.ResinModel, key: str, plane: Plane, to2d, title: str) -> Cut:
    part = m.parts[key]
    loops = {}
    for name, body in _bodies(m).items():
        if name != key and not _near(part, body):
            continue
        ls = _cut_body(body, plane, to2d)
        if ls:
            loops[name] = ls
    return Cut(loops, title)


# ---------------------------------------------------------------------------
# Fits
# ---------------------------------------------------------------------------


@dataclass
class Fit:
    no: int
    mate: str  # body name
    gap: float  # measured clearance (mm)
    painted: bool  # True: the clearance already allows for paint on this face
    kind: str  # "cyl" (vertical in the section: a diameter), "flat" (horizontal: a height), "other"
    size: float  # |r| for cyl, height for flat
    at: tuple[float, float]  # balloon anchor (drawing coords)
    segs: list[tuple[np.ndarray, np.ndarray]] = field(default_factory=list)
    length: float = 0.0
    hole: tuple[str, float, float] | None = None  # ("width"/"height", size, centre): a hole or pocket round a fastener
    span: tuple[float, float, float, float] = (0, 0, 0, 0)  # min/max u, min/max v of the faces


def _segments(loops: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    a = np.vstack([lp for lp in loops])
    b = np.vstack([np.roll(lp, -1, axis=0) for lp in loops])
    return a, b


def _dist_to_segments(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Distance from each point p (N,2) to the nearest segment a-b (M,2): (N,)."""
    ab = b - a
    L2 = np.maximum((ab ** 2).sum(1), 1e-18)
    out = np.full(len(p), np.inf)
    for i in range(0, len(p), 256):
        q = p[i:i + 256, None, :]
        t = np.clip(((q - a[None]) * ab[None]).sum(2) / L2[None], 0, 1)
        d = np.sqrt((((a[None] + t[..., None] * ab[None]) - q) ** 2).sum(2))
        out[i:i + 256] = d.min(1)
    return out


def find_fits(cut: Cut, key: str, right_half_only: bool) -> list[Fit]:
    """Faces of `key` within FIT_GAP of another body in this section, grouped by mate, kind and size."""
    own = cut.loops.get(key, [])
    if not own:
        return []
    a, b = _segments(own)
    # split long segments (a long wall can touch another part along only part of its length)
    n = np.maximum(1, np.ceil(np.linalg.norm(b - a, axis=1) / 0.8)).astype(int)
    t0 = np.concatenate([np.arange(k_) / k_ for k_ in n])
    t1 = np.concatenate([(np.arange(k_) + 1) / k_ for k_ in n])
    rep = np.repeat(np.arange(len(a)), n)
    a, b = a[rep] + (b[rep] - a[rep]) * t0[:, None], a[rep] + (b[rep] - a[rep]) * t1[:, None]
    mids = (a + b) / 2
    lens = np.linalg.norm(b - a, axis=1)
    best_gap = np.full(len(a), np.inf)
    best_mate = np.array([""] * len(a), dtype=object)
    for name, loops in cut.loops.items():
        if name == key:
            continue
        oa, ob = _segments(loops)
        # three points on each own segment, the largest distance counts (the whole segment must be close)
        d = np.maximum.reduce([_dist_to_segments(a + (b - a) * t, oa, ob) for t in (0.2, 0.5, 0.8)])
        better = d < best_gap
        best_gap[better], best_mate[better] = d[better], name
    groups: dict[tuple, Fit] = {}
    run, prev, prev_sig = 0, -2, None
    for i in np.nonzero((best_gap < FIT_GAP) & (lens > 0.05))[0]:
        if right_half_only and mids[i, 0] < -0.01:
            continue
        dx, dy = b[i] - a[i]
        kind = "cyl" if abs(dx) < 0.02 * lens[i] else "flat" if abs(dy) < 0.02 * lens[i] else "other"
        size = abs(mids[i, 0]) if kind == "cyl" else mids[i, 1] if kind == "flat" else 0.0
        painted = bool(best_gap[i] >= PAINT_GAP)
        sig = (best_mate[i], painted)
        if not (i == prev + 1 and sig == prev_sig):
            run += 1  # a new run of touching pieces along the outline
        prev, prev_sig = i, sig
        gk = (best_mate[i], kind, round(size, 1), painted) if kind != "other" else (best_mate[i], kind, run, painted)
        g = groups.get(gk)
        if g is None:
            g = groups[gk] = Fit(0, best_mate[i], float(best_gap[i]), painted, kind, float(size), tuple(mids[i]))
        g.segs.append((a[i], b[i]))
        g.length += float(lens[i])
        g.gap = min(g.gap, float(best_gap[i]))
    for g in groups.values():  # balloon at the middle piece
        g.at = tuple((g.segs[len(g.segs) // 2][0] + g.segs[len(g.segs) // 2][1]) / 2)
    fits = [g for g in groups.values() if g.length >= 0.4]
    for g in fits:
        pts = np.array([p for sg in g.segs for p in sg])
        g.span = (pts[:, 0].min(), pts[:, 0].max(), pts[:, 1].min(), pts[:, 1].max())
    # the two walls of a hole or pocket round a fastener become one fit: its width and where it is
    merged: list[Fit] = []
    used: set[int] = set()
    for i, g in enumerate(fits):
        if i in used:
            continue
        if g.mate not in fr.PART_NAMES and g.mate != "led_puck" and g.kind in ("cyl", "flat"):
            j = next((j for j, h in enumerate(fits) if j > i and j not in used and h.mate == g.mate and h.kind == g.kind
                      and h.painted == g.painted and abs(h.size - g.size) > 0.3), None)
            if j is not None:
                h = fits[j]
                used.add(j)
                if g.kind == "cyl":
                    ua, ub = sorted((g.at[0], h.at[0]))
                    g.hole = ("width", ub - ua, (ua + ub) / 2)
                else:
                    va, vb = sorted((g.at[1], h.at[1]))
                    g.hole = ("height", vb - va, (va + vb) / 2)
                g.segs += h.segs
                g.length += h.length
                g.gap = min(g.gap, h.gap)
        merged.append(g)
    fits = merged
    fits.sort(key=lambda f: (-f.at[1], f.at[0]))
    for i, f in enumerate(fits):
        f.no = i + 1
    return fits


# ---------------------------------------------------------------------------
# Part views
# ---------------------------------------------------------------------------


@dataclass
class PartViews:
    key: str
    a: Cut
    b: Cut
    fits_a: list[Fit]
    fits_b: list[Fit]
    fasteners: list[tuple[str, str, int]]  # (fastener, role, count)
    axisymmetric: bool
    size: tuple[float, float, float]
    volume_ml: float


def _angle_of(shape: Shape) -> float:
    c = shape.center()
    return math.degrees(math.atan2(c.X, -c.Y)) % 360


def _fasteners_in(m: fr.ResinModel, key: str) -> dict[str, Shape]:
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    part = m.parts[key]
    out = {}
    for hk, hs in m.hardware.items():
        if not _near(part, hs, 0.5):
            continue
        d = BRepExtrema_DistShapeShape(part.wrapped, hs.wrapped)
        if d.IsDone() and d.Value() < 0.35:
            out[hk] = hs
    return out


def part_views(m: fr.ResinModel, key: str) -> PartViews:
    part = m.parts[key]
    bb = part.bounding_box()
    hw = _fasteners_in(m, key)
    z0 = bb.min.Z
    if key == "knob":
        # the knob's axis runs front to back (-Y): the section shows it upright, front face on top
        zc = (bb.min.Z + bb.max.Z) / 2
        rmin = -bb.max.Y
        plane_a = Plane(origin=(0, 0, 0), x_dir=(0, -1, 0), z_dir=(1, 0, 0))
        to_a = lambda q: (q.Z - zc, -q.Y - rmin)
        yb = bb.max.Y - 2.0
        plane_b = Plane(origin=(0, yb, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        xc = (bb.min.X + bb.max.X) / 2
        to_b = lambda q: (q.X - xc, q.Z - zc)
        title_b = f"Section B-B across the axis, {bb.max.Y - yb:.1f} from the back face (D-spigot)"
        angle = 0.0
        axisym = True
    else:
        # A-A: vertical, through the lamp's axis and the fasteners (the angle that passes through most of them)
        angs = [_angle_of(s) for k, s in hw.items() if fastener_of(k)[1] in ("nut", "screw")]
        angle = 0.0
        if angs:
            angle = max(angs, key=lambda a0: sum(min(abs((a - a0 + 180) % 360 - 180),
                                                     abs((a - a0) % 360 - 180)) < 4 for a in angs))
        d = fr._dir(angle)
        plane_a = Plane(origin=(0, 0, 0), x_dir=(d.X, d.Y, 0), z_dir=(-d.Y, d.X, 0))
        rc = 0.0
        if key == "nameplate":
            rc = -((bb.min.Y + bb.max.Y) / 2)
        to_a = lambda q, d=d, rc=rc: (q.X * d.X + q.Y * d.Y - rc, q.Z - z0)
        nuts = [s for k, s in hw.items() if fastener_of(k)[1] == "nut"]
        zb = nuts[0].center().Z if nuts else (bb.min.Z + bb.max.Z) / 2
        plane_b = Plane(origin=(0, 0, zb), x_dir=(1, 0, 0), z_dir=(0, 0, 1))
        cx, cy = ((bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2) if key == "nameplate" else (0.0, 0.0)
        to_b = lambda q, cx=cx, cy=cy: (q.X - cx, q.Y - cy)
        title_b = f"Section B-B at {zb - z0:.1f} above the part's underside, seen from above (front at the bottom)"
        axisym = key != "nameplate"
    a_txt = "Section A-A through the axis" + ("" if key == "knob" else f", at {round(angle) % 360:.0f}° from the front "
                                              f"(front = the knob side)")
    cut_a = section(m, key, plane_a, to_a, a_txt)
    cut_b = section(m, key, plane_b, to_b, title_b)
    counts: dict[tuple[str, str], int] = {}
    for hk in hw:
        text, role = fastener_of(hk)
        counts[(text, role)] = counts.get((text, role), 0) + 1
    fasteners = [(t, r, n) for (t, r), n in sorted(counts.items())]
    return PartViews(key, cut_a, cut_b, find_fits(cut_a, key, axisym), find_fits(cut_b, key, False), fasteners,
                     axisym, (bb.max.X - bb.min.X, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z), part.volume / 1000)


def mate_name(name: str) -> str:
    if name in fr.PART_NAMES:
        return fr.PART_NAMES[name]
    if name == "led_puck":
        return "LED puck (bought in)"
    return fastener_of(name)[0]


def fit_feature(f: Fit, axisym: bool) -> str:
    if f.hole:
        what, size, centre = f.hole
        where = (f"centred {abs(centre):.2f} from the axis" if what == "width" and axisym else
                 f"centred at {centre:.2f} up" if what == "height" else f"centred at {centre:.2f}")
        return f"hole / pocket {size:.2f} wide, {where}"
    if f.kind == "cyl":
        return f"round face Ø{2 * f.size:.2f}" if axisym else f"face {f.size:.2f} from the centre line"
    if f.kind == "flat":
        return f"flat face at {f.size:.2f} up"
    u0, u1, v0, v1 = f.span
    if axisym:
        return f"tapered face Ø{2 * abs(u0):.2f} to Ø{2 * abs(u1):.2f}, from {v0:.2f} to {v1:.2f} up"
    return f"shaped face, {v0:.2f} to {v1:.2f} up"


# ---------------------------------------------------------------------------
# Drawing (reportlab, A3 landscape, two sheets per part)
# ---------------------------------------------------------------------------

PAGE_W, PAGE_H = 420.0, 297.0
SCALES = [0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 8, 10]


def _scale_for(ext: list[tuple[float, float]], boxes: list[tuple[float, float]]) -> float:
    s = SCALES[0]
    for cand in SCALES:
        if all(w * cand <= bw and h * cand <= bh for (w, h), (bw, bh) in zip(ext, boxes)):
            s = cand
    return s


def _extent(cut: Cut, key: str) -> tuple[float, float, float, float]:
    pts = np.vstack(cut.loops[key])
    return pts[:, 0].min(), pts[:, 0].max(), pts[:, 1].min(), pts[:, 1].max()


def _draw_cut(c, cut: Cut, key: str, ox: float, oy: float, k: float, fits: list[Fit], axisym_dims: bool, label: str):
    from reportlab.lib import colors
    from reportlab.lib.units import mm

    X = lambda u: (ox + u * k) * mm
    Y = lambda v: (oy + v * k) * mm
    x0, x1, y0, y1 = _extent(cut, key)
    # neighbours, faint, clipped to the part's box
    c.saveState()
    p = c.beginPath()
    pad = 6 / k
    p.rect(X(x0 - pad), Y(y0 - pad), (x1 - x0 + 2 * pad) * k * mm, (y1 - y0 + 2 * pad) * k * mm)
    c.clipPath(p, stroke=0, fill=0)
    for name, loops in cut.loops.items():
        if name == key:
            continue
        col = colors.HexColor("#c9d6ea") if name in fr.PART_NAMES or name == "led_puck" else colors.HexColor("#f1d8b0")
        for lp in loops:
            path = c.beginPath()
            path.moveTo(X(lp[0, 0]), Y(lp[0, 1]))
            for u, v in lp[1:]:
                path.lineTo(X(u), Y(v))
            path.close()
            c.setFillColor(col)
            c.setStrokeColor(colors.HexColor("#8c9bb0"))
            c.setLineWidth(0.2)
            c.drawPath(path, stroke=1, fill=1)
    c.restoreState()
    # the part: even-odd fill so holes show
    path = c.beginPath()
    for lp in cut.loops[key]:
        path.moveTo(X(lp[0, 0]), Y(lp[0, 1]))
        for u, v in lp[1:]:
            path.lineTo(X(u), Y(v))
        path.close()
    c.setFillColor(colors.HexColor("#d9dde3"))
    c.setStrokeColor(colors.HexColor("#1a1a1a"))
    c.setLineWidth(0.45)
    c.drawPath(path, stroke=1, fill=1, fillMode=0)
    # hatch the part lightly (45°), clipped to it
    c.saveState()
    c.clipPath(path, stroke=0, fill=0, fillMode=0)
    c.setStrokeColor(colors.HexColor("#7a808a"))
    c.setLineWidth(0.15)
    step = 2.2
    w, h = (x1 - x0) * k, (y1 - y0) * k
    for t in np.arange(-h, w + h, step):
        c.line((ox + x0 * k + t) * mm, (oy + y0 * k) * mm, (ox + x0 * k + t + h) * mm, (oy + y0 * k + h) * mm)
    c.restoreState()
    # fit faces
    for f in fits:
        c.setStrokeColor(colors.HexColor("#1f4e9c") if f.painted else colors.HexColor("#0a8a3a"))
        c.setLineWidth(1.3)
        if f.painted:
            c.setDash(2, 1.2)
        for sa, sb in f.segs:
            c.line(X(sa[0]), Y(sa[1]), X(sb[0]), Y(sb[1]))
        c.setDash()
    # centre line
    if axisym_dims and x0 < 0 < x1:
        c.setStrokeColor(colors.HexColor("#555555"))
        c.setLineWidth(0.2)
        c.setDash([6, 1.5, 1, 1.5])
        c.line(X(0), Y(y0) - 4 * mm, X(0), Y(y1) + 4 * mm)
        c.setDash()
    # balloons: in a column beside the part, in the faces' order, spread so they don't overlap
    c.setFont("Helvetica-Bold", 6.5)
    sp = 5.6 / k
    for side in (1, -1):
        fs = [f for f in fits if (f.at[0] >= (x0 + x1) / 2) == (side > 0)]
        fs.sort(key=lambda f: -f.at[1])
        ys = []
        for f in fs:
            ys.append(min(f.at[1], ys[-1] - sp) if ys else f.at[1])
        if ys:  # centre the column on its targets, inside the view
            shift = sum(f.at[1] - y_ for f, y_ in zip(fs, ys)) / len(ys)
            shift = min(shift, y1 + 8 / k - ys[0])
            ys = [y_ + shift for y_ in ys]
        bx = (x1 if side > 0 else x0) + side * 8 / k
        for f, by in zip(fs, ys):
            u, v = f.at
            col = colors.HexColor("#1f4e9c") if f.painted else colors.HexColor("#0a8a3a")
            c.setStrokeColor(col)
            c.setLineWidth(0.3)
            c.line(X(u), Y(v), X(bx) - side * 2.2 * mm, Y(by))
            c.setFillColor(colors.white)
            c.circle(X(bx), Y(by), 2.2 * mm, stroke=1, fill=1)
            c.setFillColor(col)
            c.drawCentredString(X(bx), Y(by) - 0.8 * mm, str(f.no))
    placed = fits
    # overall dimensions
    c.setStrokeColor(colors.HexColor("#1f4e9c"))
    c.setFillColor(colors.HexColor("#1f4e9c"))
    c.setLineWidth(0.25)
    c.setFont("Helvetica", 7)
    _dim_h(c, X(x0), X(x1), Y(y0), Y(y0) - 9 * mm, (f"Ø{x1 - x0:.1f}" if axisym_dims and abs(x0 + x1) < 0.2 else f"{x1 - x0:.1f}"))
    _dim_v(c, Y(y0), Y(y1), X(x1), X(x1) + 14 * mm + 14 * mm * (len(placed) > 0), f"{y1 - y0:.1f}")
    # fit diameters: up to five, stacked above the part
    if axisym_dims:
        seen = []
        level = 0
        for f in sorted([f for f in fits if f.kind == "cyl" and f.size > 0.3 and f.hole is None
                         and f.mate in fr.PART_NAMES], key=lambda f: -f.length):
            if any(abs(f.size - s) < 0.05 for s in seen) or len(seen) >= 5:
                continue
            seen.append(f.size)
            level += 1
            _dim_h(c, X(-f.size), X(f.size), Y(f.at[1]), Y(y1) + (4 + 6 * level) * mm,
                   f"Ø{2 * f.size:.2f} (fit {f.no})")
    c.setFillColor(colors.HexColor("#1a1a1a"))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(X(x0), Y(y0) - 17 * mm, label)


def _arrowhead(c, x, y, ang):
    s = 1.6 * 2.835
    p = c.beginPath()
    p.moveTo(x, y)
    p.lineTo(x - s * math.cos(ang - 0.3), y - s * math.sin(ang - 0.3))
    p.lineTo(x - s * math.cos(ang + 0.3), y - s * math.sin(ang + 0.3))
    p.close()
    c.drawPath(p, stroke=0, fill=1)


def _dim_h(c, xa, xb, y_feature, y, text):
    c.line(xa, y_feature, xa, y - 1.5 * 2.835 * math.copysign(1, y - y_feature) * -1)
    c.line(xb, y_feature, xb, y - 1.5 * 2.835 * math.copysign(1, y - y_feature) * -1)
    c.line(xa, y, xb, y)
    _arrowhead(c, xa, y, math.pi)
    _arrowhead(c, xb, y, 0)
    from reportlab.pdfbase.pdfmetrics import stringWidth

    if stringWidth(text, "Helvetica", 7) + 6 > abs(xb - xa):
        c.drawString(max(xa, xb) + 2.5 * 2.835, y - 1.0 * 2.835, text)
    else:
        c.drawCentredString((xa + xb) / 2, y + 1.2 * 2.835, text)


def _dim_v(c, ya, yb, x_feature, x, text):
    c.line(x_feature, ya, x + 1.5 * 2.835, ya)
    c.line(x_feature, yb, x + 1.5 * 2.835, yb)
    c.line(x, ya, x, yb)
    _arrowhead(c, x, ya, -math.pi / 2)
    _arrowhead(c, x, yb, math.pi / 2)
    c.saveState()
    c.translate(x - 1.2 * 2.835, (ya + yb) / 2)
    c.rotate(90)
    c.drawCentredString(0, 0, text)
    c.restoreState()


def _sc(s: float) -> str:
    return f"{s:g}:1" if s >= 1 else f"1:{1 / s:g}"


def _frame(c, pv: PartViews, pno: str, sheet: int, scale: tuple[float, float]):
    from reportlab.lib import colors
    from reportlab.lib.units import mm

    c.setStrokeColor(colors.HexColor("#1a1a1a"))
    c.setLineWidth(0.6)
    c.rect(10 * mm, 10 * mm, (PAGE_W - 20) * mm, (PAGE_H - 20) * mm)
    # title block
    x, y, w, h = PAGE_W - 190, 10, 180, 38
    c.rect(x * mm, y * mm, w * mm, h * mm)
    mat, fin = MATERIALS[pv.key]
    qty = next(p["qty"] for p in fr.PARTS if p["key"] == pv.key)
    c.setFillColor(colors.HexColor("#1a1a1a"))
    c.setFont("Helvetica-Bold", 12)
    c.drawString((x + 3) * mm, (y + h - 7) * mm, f"{pno}  {fr.PART_NAMES[pv.key]}")
    c.setFont("Helvetica", 7)
    rows = [
        f"Faro prototype kit (Bathsheva London). Qty per kit: {qty}. Sheet {sheet} of 2.",
        f"Size {pv.size[0]:.1f} x {pv.size[1]:.1f} x {pv.size[2]:.1f} mm (W x D x H as assembled). "
        f"Volume {pv.volume_ml:.1f} cm³.",
        (f"Scale A-A {_sc(scale[0])}, B-B {_sc(scale[1])} on A3. Dimensions in mm. Don't scale the drawing: "
         "the STEP file is the master geometry."),
        "Tolerances: ISO 2768-m unless stated; fit faces as given in the fits table (sheet 2).",
        f"STEP: step/{pno}_{pv.key}.step   Drawing {date.today():%d %b %Y}, for quotation.",
    ]
    for i, r in enumerate(rows):
        c.drawString((x + 3) * mm, (y + h - 13 - 4.6 * i) * mm, r)
    # material strip above the title block
    fin_h = _wrapped(_Null(), fin, 0, 0, 165, 3.3)
    mat_h = _wrapped(_Null(), mat, 0, 0, 165, 3.3)
    y_fin = y + h + 3 + fin_h - 3.3
    y_mat = y_fin + 2 + mat_h
    c.setFont("Helvetica-Bold", 7)
    c.drawString(x * mm, y_mat * mm, "Material:")
    c.drawString(x * mm, y_fin * mm, "Finish:")
    _wrapped(c, mat, (x + 14) * mm, y_mat * mm, 165, 3.3)
    _wrapped(c, fin, (x + 14) * mm, y_fin * mm, 165, 3.3)


class _Null:
    """A canvas that draws nothing (to measure wrapped text)."""

    def setFont(self, *a):
        pass

    def drawString(self, *a):
        pass


def _wrapped(c, text, x, y, width_mm, lead_mm, size=7, font="Helvetica", max_lines=8) -> float:
    from reportlab.lib.units import mm
    from reportlab.pdfbase.pdfmetrics import stringWidth

    words, line, lines = text.split(), "", []
    for wd in words:
        t = (line + " " + wd).strip()
        if stringWidth(t, font, size) > width_mm * mm:
            lines.append(line)
            line = wd
        else:
            line = t
    if line:
        lines.append(line)
    c.setFont(font, size)
    for i, ln in enumerate(lines[:max_lines]):
        c.drawString(x, y - i * lead_mm * mm, ln)
    return len(lines[:max_lines]) * lead_mm


def drawing_pdf(pv: PartViews, pno: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W * mm, PAGE_H * mm))
    c.setTitle(f"{pno} {fr.PART_NAMES[pv.key]}")
    c.setAuthor("Bathsheva London")
    ea, eb = _extent(pv.a, pv.key), _extent(pv.b, pv.key)
    box_a, box_b = (175.0, 150.0), (125.0, 115.0)
    sa = _scale_for([(ea[1] - ea[0], ea[3] - ea[2])], [box_a])
    sb = _scale_for([(eb[1] - eb[0], eb[3] - eb[2])], [box_b])
    scale = (sa, sb)
    # sheet 1: views
    _frame(c, pv, pno, 1, scale)
    ax = 25 + (box_a[0] - (ea[1] - ea[0]) * sa) / 2 - ea[0] * sa
    ay = 62 + (box_a[1] - (ea[3] - ea[2]) * sa) / 2 - ea[2] * sa
    _draw_cut(c, pv.a, pv.key, ax, ay, sa, pv.fits_a, pv.axisymmetric, f"{pv.a.title}  (scale {_sc(sa)})")
    bx = 262 + (box_b[0] - (eb[1] - eb[0]) * sb) / 2 - eb[0] * sb
    by = 148 + (box_b[1] - (eb[3] - eb[2]) * sb) / 2 - eb[2] * sb
    _draw_cut(c, pv.b, pv.key, bx, by, sb, [], pv.axisymmetric, "")
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.HexColor("#1a1a1a"))
    _wrapped(c, f"{pv.b.title}  (scale {_sc(sb)})", 262 * mm, 134 * mm, 140, 3.6, size=8, font="Helvetica-Bold")
    # legend
    lx, ly = 262, 118
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(lx * mm, ly * mm, "Key")
    items = [("#0a8a3a", False, "Fit or bearing face: leave bare (mask before priming)"),
             ("#1f4e9c", True, "Fit face that may be primed: the clearance allows for primer and paint"),
             ("#c9d6ea", None, "Neighbouring parts (for reference)"),
             ("#f1d8b0", None, "Screws, nuts and rod (bought in)")]
    for i, (col, dashed, txt) in enumerate(items):
        yy = (ly - 5 - 4.5 * i) * mm
        c.setStrokeColor(colors.HexColor(col))
        c.setFillColor(colors.HexColor(col))
        if dashed is None:
            c.rect(lx * mm, yy - 1 * mm, 6 * mm, 2.6 * mm, stroke=0, fill=1)
        else:
            c.setLineWidth(1.3)
            if dashed:
                c.setDash(2, 1.2)
            c.line(lx * mm, yy, (lx + 6) * mm, yy)
            c.setDash()
        c.setFillColor(colors.HexColor("#1a1a1a"))
        c.setFont("Helvetica", 7)
        c.drawString((lx + 8) * mm, yy - 0.8 * mm, txt)
    c.setFont("Helvetica", 7)
    c.drawString(lx * mm, (ly - 25) * mm, "Numbered balloons: the fits table on sheet 2.")
    c.setFillColor(colors.HexColor("#8a5a00"))
    _wrapped(c, "UNVERIFIED: clearances are designed for the printed resin, primed, then brush-painted by us; confirm them on the "
                "joint test pieces (STL, in the full pack or on request) or a first part before a full set.",
             lx * mm, (ly - 30) * mm, 140, 3.3)
    c.setFillColor(colors.HexColor("#1a1a1a"))
    c.showPage()
    # sheet 2: tables
    _frame(c, pv, pno, 2, scale)
    y = PAGE_H - 20
    c.setFont("Helvetica-Bold", 11)
    c.drawString(20 * mm, y * mm, f"{pno} {fr.PART_NAMES[pv.key]}: fits, fasteners, faces to leave bare")
    y -= 9
    y = _table(c, 20, y, ["No.", "Feature (section A-A)", "Mates with", "Clearance (mm)", "Primer"],
               [[str(f.no), fit_feature(f, pv.axisymmetric), mate_name(f.mate),
                 "contact" if f.gap < 0.02 else f"{f.gap:.2f}",
                 "none (part not primed)" if pv.key in NO_PAINT else
                 "may be primed" if f.painted else "leave bare"] for f in pv.fits_a] or
               [["-", "no fits in this section", "", "", ""]], [12, 70, 70, 30, 35])
    y -= 5
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y * mm, "Threads and fasteners")
    y -= 5
    rows = []
    for text, role, n in pv.fasteners:
        what = {"nut": "Captive hex-nut pocket: the nut is pressed in at assembly (no thread in the part)",
                "screw": "Clearance hole for the screw (head seat as modelled)",
                "rod": "Clearance hole for the tie rod",
                "loose": "Bearing face for the rod nut / washer"}.get(role, "")
        rows.append([text, str(n), what])
    if pv.key in BRASS_PARTS:
        rows.append(["(brass option)", "", "In brass you may tap the thread into the part instead of using a captive "
                                           "nut pocket, if you prefer: tell us in your quote. Outside shape unchanged."])
    if not rows:
        rows = [["None", "", "No threads and no fasteners in this part"]]
    y = _table(c, 20, y, ["Fastener", "Qty", "Feature in this part"], rows, [60, 12, 145])
    y -= 5
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y * mm, "Faces to leave bare (mask before priming)")
    y -= 5
    c.setFont("Helvetica", 8)
    y -= _wrapped(c, unpainted_text(pv.key) or "All faces as the finish says.", 20 * mm, y * mm, 380, 4.2, size=8) + 2
    y -= _wrapped(c, "Mask these before priming and leave them bare: primer on a fit, and our paint over it, would stop "
                     "the parts going together. The green faces on sheet 1 are the fit faces in that section.",
                  20 * mm, y * mm, 380, 4.2, size=8) + 4
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y * mm, "Material and finish options")
    y -= 5
    mat, fin = MATERIALS[pv.key]
    y -= _wrapped(c, mat, 20 * mm, y * mm, 380, 4.2, size=8) + 1
    y -= _wrapped(c, "Finish: " + fin, 20 * mm, y * mm, 380, 4.2, size=8) + 4
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y * mm, "Notes")
    y -= 5
    notes = ["The STEP file is the master geometry; this drawing gives the fits and finishes. Quote to the STEP.",
             "Break sharp edges 0.2 max except on the fit faces. No visible layer lines or support marks on the outside faces: "
             "sanded smooth and primed, ready for brush or roller painting."]
    if pv.key == "lantern_glass":
        notes.insert(1, "The outside diameter is the critical fit (it slides past the frame's mullions and the ring bore). "
                        "Tell us the nearest standard tube if Ø50 x 1.2 wall is not stocked; a thicker wall inward is acceptable "
                        "down to an inside diameter of 46 (the LED puck is Ø45).")
    for n_ in notes:
        y -= _wrapped(c, "- " + n_, 20 * mm, y * mm, 380, 4.2, size=8) + 1
    c.showPage()
    c.save()
    return buf.getvalue()


def _table(c, x, y, header, rows, widths) -> float:
    from reportlab.lib import colors
    from reportlab.lib.units import mm

    lead = 3.6
    c.setFont("Helvetica-Bold", 7.5)
    xx = x
    c.setFillColor(colors.HexColor("#eef0f3"))
    c.rect(x * mm, (y - 1.6) * mm, sum(widths) * mm, 5 * mm, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#1a1a1a"))
    for h, w in zip(header, widths):
        c.drawString((xx + 1) * mm, y * mm, h)
        xx += w
    y -= 5
    for r in rows:
        xx, used = x, 1
        for cell, w in zip(r, widths):
            used = max(used, _wrapped(c, cell, (xx + 1) * mm, y * mm, w - 2, lead, size=7) / lead)
            xx += w
        c.setStrokeColor(colors.HexColor("#cccccc"))
        c.setLineWidth(0.2)
        c.line(x * mm, (y - lead * used + 2.2) * mm, (x + sum(widths)) * mm, (y - lead * used + 2.2) * mm)
        y -= lead * used + 1.2
        if y < 60:
            c.setFont("Helvetica", 7)
            c.drawString(x * mm, y * mm, "(continued in the STEP model)")
            break
    return y


# ---------------------------------------------------------------------------
# STEP, parts list, RFQ, zip
# ---------------------------------------------------------------------------


def part_step(m: fr.ResinModel, key: str) -> bytes:
    shape = fr.print_pose(key, m.parts[key])
    shape.label = f"{part_numbers()[key]} {fr.PART_NAMES[key]}"
    buf = io.BytesIO()
    export_step(shape, buf)
    return buf.getvalue()


def assembly_step(m: fr.ResinModel) -> bytes:
    from build123d import Color

    pn = part_numbers()
    kids = []
    for k, s in m.parts.items():
        c = Compound(children=[s.translate((0, 0, 0))])
        c.label = f"{pn[k]} {fr.PART_NAMES[k]}"
        kids.append(c)
    hw = []
    for k, s in m.hardware.items():
        h = Compound(children=[s.translate((0, 0, 0))])
        h.label = fastener_of(k)[0] + f" ({k})"
        h.color = Color(0.45, 0.47, 0.5)
        hw.append(h)
    hwc = Compound(children=hw)
    hwc.label = "Hardware (bought in)"
    puck = Compound(children=[m.extras["led_puck"].translate((0, 0, 0))])
    puck.label = "LED puck (bought in, reference)"
    top = Compound(children=kids + [hwc, puck])
    top.label = "Faro prototype kit (assembled)"
    buf = io.BytesIO()
    export_step(top, buf)
    return buf.getvalue()


def parts_rows(views: dict[str, PartViews]) -> list[dict[str, str]]:
    pn = part_numbers()
    rows = []
    for p in fr.PARTS:
        k = p["key"]
        pv = views[k]
        mat, fin = MATERIALS[k]
        if k in BRASS_PARTS:
            pref, cheap = f"{BRASS_MARK}: real brass (CW614N or similar)", "Tough resin, primed, unpainted"
        elif k in GLASS_PARTS:
            pref, cheap = f"{GLASS_MARK}: frosted borosilicate glass tube", "Frosted clear resin"
        else:
            pref, cheap = mat, ""
        rows.append(dict(item=pn[k], part=fr.PART_NAMES[k], qty=str(p["qty"]), material_preferred=pref,
                         cheaper_option=cheap, finish=fin,
                         size_mm=f"{pv.size[0]:.1f} x {pv.size[1]:.1f} x {pv.size[2]:.1f}",
                         step=f"step/{pn[k]}_{k}.step", drawing=f"drawings/{pn[k]}_{k}.pdf",
                         fasteners="; ".join(f"{n} x {t}" for t, r, n in pv.fasteners) or "-"))
    return rows


def parts_csv(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Item", "Part", "Qty per kit", "Material (preferred)", "Cheaper option", "Finish", "Size W x D x H (mm)",
                "STEP", "Drawing", "Fasteners at this part"])
    for r in rows:
        w.writerow([r["item"], r["part"], r["qty"], r["material_preferred"], r["cheaper_option"], r["finish"], r["size_mm"],
                    r["step"], r["drawing"], r["fasteners"]])
    w.writerow([])
    w.writerow(["Hardware (please quote and supply with the kit)", "Size", "Qty per kit", "Where"])
    for item, size, qty, where in hardware_quoted():
        w.writerow([item, size, qty, where + (" (optional: quote as a separate line)" if item in OPTIONAL_HARDWARE else "")])
    w.writerow([])
    w.writerow(["Supplied by us (not in your quote)", "Size", "Qty per kit", "Where"])
    for item, size, qty, where in hardware_ours():
        w.writerow([item, size, qty, where])
    return buf.getvalue()


def rfq_blocks(rows: list[dict[str, str]], email: bool = False) -> list[Block]:
    """The RFQ. `email`: for the email-sized zip, which leaves out the STLs and test pieces."""
    B = Block
    brass_names = ", ".join(fr.PART_NAMES[k] for k in BRASS_PARTS)
    resin_painted = ", ".join(fr.PART_NAMES[k] for k in ("base", "band_cream", "band_red", "tower", "cap"))
    instead = {2: "Rod onto the tower, tower lying on its side so both ends are in view: thread the M5 rod down "
                  "through the spider into the pocketed nut, add the large washer and the second M5 nut on top and "
                  f"tighten with an 8 mm socket. Check with a ruler: held against the tower's foot, "
                  f"{fr.ROD_BELOW_FOOT:.1f} mm of rod ({fr.ROD_BELOW_FOOT - 0.5:.1f} to {fr.ROD_BELOW_FOOT + 0.5:.1f}) "
                  "sticks out below it; laid across the top rim, the ruler clears the rod end by about "
                  f"{fr.ROD_UNDER_RIM:.1f} mm. If not, loosen the top nut, turn the rod and tighten again.",
               3: "Slide the sleeve into the tower from the bottom, over the rod, until it stops under the spider "
                  "(or leave it out until step 8 and stand it on the red band there).",
               7: "Light former: stand it in its seat on the red band's baffle (we fit the fairy lights later).",
               8: "Tower: only the spider above holds the sleeve, so it slides out of the foot once the tower is "
                  "upright. Easiest: stand the sleeve on the red band's spigot ring first, over the former, then "
                  "lower the tower straight down over it. Or press the sleeve up with two fingers through the foot "
                  "and let go only as the foot meets the spigot. The rod goes down through the former, the baffle "
                  "and the base; the red band's key tab finds the notch in the tower's foot.",
               10: "Glow test: skip (it needs the lights).",
               13: "LED puck: skip.",
               16: "Bottom plate: lamp upside down on a soft cloth; set the plate in the base rebate and drive the 4 x "
                   "M3 x 8 countersunk screws until flush. Skip the optional ballast and the felt."}
    steps = [f"{st['n']}. " + instead.get(st["n"], st["text"]) for st in fr.STEPS]
    fits = [[a.replace("(tower inside painted black)", "(inside painted later by us)"), f"{c_:g} ({b})"]
            for a, b, c_ in fr.FITS]

    def short(fin: str) -> str:   # the parts table: the Finish section below has the full wording
        s_ = "sanded smooth and primed, fit faces bare (we paint it)"
        return fin.replace(PRIMED, s_[0].upper() + s_[1:]).replace(PRIMED[0].lower() + PRIMED[1:], s_)

    return [
        B("h1", TITLE),
        B("p", f"Bathsheva London, {date.today():%d %B %Y}. {CONTACT_LINE}"),
        B("p", "We are making one prototype kit of Faro, a lighthouse table lamp about 300 mm tall. Please quote for "
               "ONE kit: the 15 parts below, made to the STEP files and drawings in this pack and finished as stated, "
               "with the screws, nuts, washers and the cut rod, test-fitted by you and delivered in parts. We paint "
               "the resin parts ourselves, so they come primed, not painted."),
        B("h2", "What to quote"),
        B("bullets", items=[
            "A price per part for one kit, the hardware, the test fit, and the total, in GBP (or USD), with the lead "
            "time and delivery cost.",
            f"For the {brass_names}: two prices each. Real brass is preferred; primed resin, unpainted, is the cheaper "
            "option.",
            "For the lantern cylinder: two prices. Frosted glass is preferred; frosted clear resin is the cheaper option.",
            f"The other resin parts ({resin_painted}): printed, sanded smooth and primed, ready for brush or roller "
            "painting. No paint and no clear coat. The bottom plate, window sleeve and light former are not primed.",
            "The hardware below, cut and ready: the M5 rod cut to 180 mm with deburred ends, and every screw, nut and "
            "washer. The ballast washers are optional: a separate line, please.",
            "Tell us which process you would use for each part (for example SLA or MJF resin, CNC brass, glass tube "
            "cut and frosted), and anything in the design that would be cheaper or more reliable to make another way. "
            "Please don't change the design without asking: the outside shape and the fits are fixed.",
        ]),
        B("h2", "Parts (one kit)"),
        B("table", header=["Item", "Part", "Qty", "Material (preferred)", "Cheaper option", "Finish", "Size (mm)"],
          rows=[[r["item"], r["part"], r["qty"], r["material_preferred"], r["cheaper_option"] or "-", short(r["finish"]),
                 r["size_mm"]] for r in rows], widths=[8, 13, 6, 24, 14, 24, 14]),
        B("h2", "Finish"),
        B("bullets", items=[
            "Resin parts to be painted (" + resin_painted + ", and any brass part quoted in resin): sanded smooth, "
            "with no layer lines, support marks or pits on the outside, then primed with an even, thin coat of a "
            "primer suited to brush-on water-based enamel. Fit faces masked and left bare. We paint them.",
            "Inside the tower and the cap: primed only. We paint it.",
            "Real brass parts: an even brushed satin grain running round the part, then clear lacquer against tarnish. "
            "Fit faces hold the drawn size under the lacquer. On the real-brass nameplate, please fill the etched FARO "
            "letters black (a black enamel or lacquer fill, wiped back flush) before lacquering.",
            "Frosted glass or clear resin: an even frost, no paint.",
        ]),
        B("h2", "Hardware (please quote and supply with the kit)"),
        B("table", header=["Item", "Size", "Qty", "Where"],
          rows=[[i, s_, str(q), w + (" (optional)" if i in OPTIONAL_HARDWARE else "")]
                for i, s_, q, w in hardware_quoted()], widths=[28, 30, 6, 36]),
        B("p", "Supplied by us, not in your quote: " + "; ".join(f"{i} ({s_})" for i, s_, _, _ in hardware_ours())
               + "."),
        B("h2", "Test fit before delivery (required)"),
        B("bullets", items=[
            "When the parts are finished, assemble the complete kit once with the real hardware, in the order below. "
            "Every joint should go together by hand without force, each key should find its notch, the lantern floor "
            "should turn and lock, and the cap should twist on and off.",
            "Tighten the screws only until snug: they go into nuts held in resin. The M5 nyloc nut: snug, then stop.",
            "Send us photos of the assembled kit before it ships: front, back, both sides, the lantern close up and "
            "the underside. Tell us about any joint that was tight or loose, and what you did about it.",
            "Then take it apart and deliver it disassembled: each part wrapped or bagged on its own and labelled with "
            "its item number and name (for example FR-10 Gallery and railing), and the hardware bagged and labelled by "
            "size. The glass cylinder and the gallery travel in their own padded boxes.",
            "Primer and our paint together may add about 0.15 mm a face on the faces not masked, and the fits allow "
            "for it: keep the primer thin, and if a joint is already tight when primed it will bind once painted, so "
            "please tell us rather than forcing it.",
        ]),
        B("h2", "Assembly order for the test fit"),
        B("bullets", items=steps),
        B("h2", "Fragile or difficult features: please flag"),
        B("p", "Please tell us anything you think is fragile, hard to make or likely to break in finishing, the test "
               "fit or transport, and what you would change or how you would protect it. In particular:"),
        B("bullets", items=FRAGILE),
        B("h2", "Fits and faces to leave bare"),
        B("p", "Each drawing shows the fit faces found in the assembled model: green faces are fits or bearing faces "
               "and must stay bare (mask them before priming); blue dashed faces are fits whose clearance already "
               "allows for primer and our paint. Sheet 2 of each drawing lists every fit with its clearance, the "
               "fasteners and the faces to leave bare."),
        B("table", header=["Fit", "Clearance (mm)"], rows=fits, widths=[60, 40]),
        B("warn", "UNVERIFIED: the clearances are designed for printed resin, primed and then brush-painted by us. "
                  "In brass, please hold the fits as drawn (the brass faces are lacquered only). A set of joint test "
                  "pieces (STL) is " + ("available on request" if email else "included") + " if you want to check the fits first."),
        B("h2", "Tolerances"),
        B("bullets", items=[
            "ISO 2768-m unless a drawing states otherwise. The STEP files are the master geometry.",
            "Fit faces: as the fits tables say. Lantern cylinder: outside diameter 50.0 +0 / -0.4, length ±0.3.",
            f"M5 rod: {fr.ROD_LENGTH} ±0.5 mm.",
            "Threads: none in the resin parts. Screws go into hex nuts pressed into pockets in the parts. In brass you "
            "may tap the thread instead of the nut pocket; tell us.",
        ]),
        B("h2", "Safety"),
        B("p", "SAFETY: the lamp is lit by a USB fairy-light string and a battery LED puck, both bought in by us: "
               "no mains wiring is in this kit. Resin parts near the lights stay well below their heat limit, but tell us "
               "the heat deflection temperature of the resins you propose."),
        B("h2", "What is in this pack"),
        B("bullets", items=[
            "RFQ (this document): rfq.pdf and rfq.md.",
            "parts-list.csv: parts, materials, options, finishes, sizes, and the hardware you supply and we supply.",
            "step/: one STEP file per part (FR-01 to FR-15), each placed upright with its underside at z = 0, "
            "and Faro_prototype_kit_assembled.step with all parts and hardware in place.",
            "drawings/: one PDF per part (sheet 1 views, fits and overall sizes; sheet 2 fits, fasteners, "
            "faces to leave bare, material options).",
        ] + ([] if email else [
            "stl/: the print-ready STL of each part (within 0.005 mm of the model), for the resin options.",
            "test-pieces/: small STL prints of each joint, to check the fits.",
        ])),
        *([B("p", "STL files of every part and a set of joint test pieces (STL) are available on request.")]
          if email else []),
    ]


def build(out: Path = OUT, m: fr.ResinModel | None = None, log=print) -> Path:
    """Write the quote pack's two zips (full, and email-sized without the STLs) to `out`; returns the full one."""
    m = m or fr.build()
    pn = part_numbers()
    views = {}
    files: dict[str, bytes] = {}
    for p in fr.PARTS:
        k = p["key"]
        pv = views[k] = part_views(m, k)
        files[f"drawings/{pn[k]}_{k}.pdf"] = drawing_pdf(pv, pn[k])
        files[f"step/{pn[k]}_{k}.step"] = part_step(m, k)
        log(f"{pn[k]} {k}: {len(pv.fits_a)} fits, {sum(n for _, _, n in pv.fasteners)} fasteners")
    files["step/Faro_prototype_kit_assembled.step"] = assembly_step(m)
    rows = parts_rows(views)
    files["parts-list.csv"] = parts_csv(rows).encode()
    prints: dict[str, bytes] = {}
    for f in sorted((PRINT_SET / "stl").glob("*.stl")):
        prints[f"stl/{f.name}"] = f.read_bytes()
    for f in sorted((PRINT_SET / "test-pieces").glob("*.stl")):
        prints[f"test-pieces/{f.name}"] = f.read_bytes()
    out.mkdir(parents=True, exist_ok=True)
    path = None
    for name, email in ((ZIP_NAME, False), (EMAIL_ZIP_NAME, True)):
        blocks = rfq_blocks(rows, email=email)
        docs = dict(files, **{"rfq.md": rfq_markdown(blocks).encode(), "rfq.pdf": rfq_pdf(blocks, TITLE)})
        if not email:
            docs.update(prints)
        for n, data in docs.items():
            if n.endswith((".md", ".csv")) and "£" in data.decode():
                raise ValueError(f"{n} contains a £ amount: nothing sent to suppliers may carry our costs")
        zp = out / name
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for n, data in sorted(docs.items()):
                z.writestr(f"Faro_prototype_kit/{n}", data)
        if email and zp.stat().st_size > EMAIL_ZIP_MAX_MB * 1e6:
            raise ValueError(f"{name} is {zp.stat().st_size / 1e6:.1f} MB, over the {EMAIL_ZIP_MAX_MB} MB email limit")
        log(f"wrote {zp.name} ({zp.stat().st_size / 1e6:.1f} MB)")
        path = path or zp
    return path
