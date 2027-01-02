"""Illustrations for the Faro build manual (glue-free resin kit), rendered from the resin model
(backend/app/cad/faro_resin.py) in the approved prototype manual's style (see studio.py).

    backend/.venv/bin/python scripts/resin/manual/illustrate.py            # every image
    backend/.venv/bin/python scripts/resin/manual/illustrate.py step knob  # only images whose name has these

Images go to docs/resin-print/faro/manual/images/. Needs pyvista.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pyvista as pv
from PIL import ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(HERE))

from app.cad import faro_resin as fr  # noqa: E402

import studio  # noqa: E402
import zones  # noqa: E402
from studio import S, Scene, arrow, badge, draw_label, material, polyline_arrow  # noqa: E402

OUT = ROOT / "docs" / "resin-print" / "faro" / "manual" / "images"
M = fr.build()
LIFT = fr.LIFT
RB = fr.RB

FINISH = {"base": "black", "base_plate": "primer", "nameplate": "brass", "band_cream": "cream", "band_red": "red",
          "knob": "brass", "tower": "cream", "sleeve": "frost", "light_former": "clear", "gallery": "brass",
          "lantern_floor": "brass", "lantern_frame": "brass", "lantern_glass": "frost", "cap": "red",
          "finial": "brass"}
ORDER = list(FINISH)
BODY = ["base", "nameplate", "band_cream", "band_red", "knob"]
TOWER = ["tower", "sleeve"]
ROD = ["tie_rod", "rod_nut_lower", "rod_washer_top", "rod_nut_top"]
ROD_ALL = ROD + ["rod_washer_bottom", "rod_nyloc"]
ALL_NUTS = [k for k in M.hardware if "nut" in k and not k.startswith("rod")]
LIT = ("sleeve", "lantern_glass")


def out(name):
    return OUT / f"{name}.png"


# ---- meshes --------------------------------------------------------------------
def pmesh(key):
    return studio.to_mesh(M.parts[key])


def hmesh(key):
    return studio.to_mesh(M.hardware[key], tol=0.02)


def xmesh(key):
    return studio.to_mesh(M.extras[key])


def posed(m, pose):
    return pose(m) if pose else m


def flip_x(m):
    """Upside down (turned over front to back, about the X axis)."""
    return m.rotate_x(180, point=(0, 0, 0), inplace=False)


def on_side(m):
    """Lying on its side, top to the right."""
    return m.rotate_y(90, point=(0, 0, 0), inplace=False)


# ---- fairy lights, LED puck, ballast ------------------------------------------------
def helix_points(n=900, r=None):
    h = fr.HELIX
    r = fr.FORMER_R + 0.15 if r is None else r
    turns = (h["z1"] - h["z0"]) / h["pitch"]
    out_ = []
    for i in range(n + 1):
        t = i / n
        a = 2 * math.pi * turns * t
        out_.append((r * math.cos(a), r * math.sin(a), h["z0"] + (h["z1"] - h["z0"]) * t + LIFT))
    return out_


def feed_points():
    """Plug outside behind the lamp -> rear port -> slack loop in the base -> wire hole in the base top ->
    up the bands -> wire hole in the baffle -> to the bottom of the spiral."""
    zc = fr.USBC_Z + LIFT
    zt = fr.Z_CAV + LIFT
    wy = fr.WIRE_HOLE[0]            # angle 180: the hole is at (0, +15)
    start = helix_points()[0]
    pts = [(0, RB + 55, 1.2), (0, RB + 28, 1.5), (0, RB + 6, zc - 2), (0, RB - 1, zc), (0, RB - 10, zc + 0.5)]
    for a in np.linspace(0, 2 * math.pi, 14)[1:-1]:          # one loose loop of slack in the base
        pts.append((24 * math.sin(a), 30 + 16 * math.cos(a) - 16 + 24, zc + 1.5))
    pts += [(0, wy + 4, zt - 6), (0, wy, zt - 2), (0, wy, zt + 4), (0, wy, fr.BAFFLE_Z[0] + LIFT - 2),
            (0, wy, fr.BAFFLE_Z[1] + LIFT + 2), (2, wy - 1.5, start[2] - 8), start]
    return pts


def lights(coil=True, feed=True, beads=20):
    pts = (feed_points() if feed else []) + (helix_points()[1:] if coil else [])
    wire = studio.tube(pts, 0.45)
    bead = None
    if coil:
        hp = helix_points()
        for k in range(beads):
            q = hp[int((k + 0.5) / beads * (len(hp) - 1))]
            s = pv.Sphere(radius=1.4, center=q)
            bead = s if bead is None else bead.merge(s)
    return wire, bead


def plug():
    return pv.Box(bounds=(-6, 6, RB + 55, RB + 80, 0.8, 8.8)).triangulate()


def puck(z=None):
    z = fr.Z_G1 + LIFT + 0.05 if z is None else z
    body = pv.Cylinder(center=(0, 0, z + 7.5), direction=(0, 0, 1), radius=fr.PUCK[0] - 0.5, height=15, resolution=96)
    lens = pv.Cylinder(center=(0, 0, z + 15.2), direction=(0, 0, 1), radius=17, height=0.5, resolution=96)
    return body, lens


def ballast():
    out_ = None
    for a in fr.BOSS_ANGLES:
        d = fr._dir(a)
        for k in range(10):
            w = pv.Cylinder(center=(d.X * fr.BOSS_R, d.Y * fr.BOSS_R, fr.PLATE_T + LIFT + 1 + 2 * k),
                            direction=(0, 0, 1), radius=10, height=1.9, resolution=48)
            out_ = w if out_ is None else out_.merge(w)
    return out_


# ---- one step picture ---------------------------------------------------------------
FASTENER_LABEL = {
    "plate_screw": "M3 x 8 countersunk", "nameplate_screw": "M3 x 16 cap screw", "knob_screw": "M3 x 16 cap screw",
    "gallery_screw": "M3 x 12 countersunk", "floor_screw": "M2.5 x 10 countersunk", "finial_screw": "M2 x 6 cap screw",
    "rod_nut_top": "M5 nut", "rod_washer_top": "M5 large washer", "rod_nyloc": "M5 nyloc nut",
    "rod_washer_bottom": "M5 large washer", "tie_rod": "M5 rod, 180 mm", "rod_nut_lower": "M5 nut",
    "plate_nut": "M3 nut", "nameplate_nut": "M3 nut", "knob_nut": "M3 nut", "column_nut": "M3 nut",
    "floor_nut": "M2.5 nut", "finial_nut": "M2 nut",
}


def label_of(key):
    for k, v in FASTENER_LABEL.items():
        if key.startswith(k):
            return v
    return key


def nut_slot_dir(key):
    """Direction (model XY) a captive nut slides out of its slot: it goes in the opposite way."""
    if key.startswith("plate_nut"):
        a = float(key.rsplit("_", 1)[1]) + 90
    elif key.startswith(("column_nut", "floor_nut")):
        a = float(key.rsplit("_", 1)[1])
    elif key == "rod_nut_lower":
        return np.array([0, 0, -1.0])
    else:
        a = 0.0
    return np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])


WIDE = (1100, 650)          # the shape of a picture slot in the assembly pages


class Step:
    """done: parts in place (real colours, a little lighter); new: parts added now (full colour, red outline),
    each with an offset it hovers at; hw: fasteners (steel), each with an offset; arrows from each lifted
    item back to its place. pose: a transform applied to everything (turned over, on its side)."""

    def __init__(self, size=(1000, 760)):
        self.sc = Scene(size)
        self.arrows = []
        self.labels = []           # (text, anchor in model coords, side)
        self.arcs = []
        self.badges = []

    def part(self, key, pose=None, soft=False, offset=(0, 0, 0), highlight=False, opacity=None, clip=None,
             lit=False, mesh=None, style=None):
        m = mesh.copy() if mesh is not None else pmesh(key)
        m.translate(offset, inplace=True)
        if clip is not None:
            m = m.clip(normal=clip[0], origin=clip[1], invert=True)
        m = posed(m, pose)
        st = material(style or ("glow" if lit and key in LIT else FINISH.get(key, "primer")), soft=soft)
        if opacity is not None:
            st = dict(st, opacity=opacity)
        self.sc.add(m, st, highlight=highlight, outline=not (opacity is not None and opacity < 0.5),
                    cull=False if clip is not None else None)
        return m

    def hw(self, key, pose=None, offset=(0, 0, 0), highlight=True, soft=False, arrow_to=True, label=None, side=1):
        m = hmesh(key)
        m.translate(offset, inplace=True)
        m = posed(m, pose)
        self.sc.add(m, material("steel", soft=soft), highlight=highlight, outline=True)
        off = np.array(offset, float)
        lo, hi = studio.bbox(hmesh(key))
        ctr = (lo + hi) / 2
        if arrow_to and np.linalg.norm(off) > 1e-6:
            self.move(ctr + off, ctr, pose, key=key)
        if label:
            self.labels.append((label, self.tx(ctr + off, pose), side))
        return m

    def extra(self, mesh, style, pose=None, highlight=False, outline=True, fit=True):
        self.sc.add(posed(mesh, pose), material(style), highlight=highlight, outline=outline, fit=fit)

    @staticmethod
    def tx(p, pose):
        if pose is None:
            return np.array(p, float)
        q = pv.PolyData(np.array([p], float))
        return np.array(pose(q).points[0])

    def move(self, a, b, pose=None, key=None, frac=0.8):
        """An arrow for an item travelling from a to b (model coords), drawn beside the item's path."""
        a, b = np.array(a, float), np.array(b, float)
        v = b - a
        self.arrows.append((self.tx(a + v * 0.1, pose), self.tx(a + v * frac, pose)))

    def arrow_pair(self, key, offset, pose=None, spread=None, frac=0.75):
        """Two arrows either side of a lifted part, spanning its drop."""
        m = pmesh(key)
        lo, hi = studio.bbox(m)
        ctr = (lo + hi) / 2
        off = np.array(offset, float)
        u = off / np.linalg.norm(off)
        w = spread if spread is not None else (hi[0] - lo[0]) / 2 + 8
        side = np.array([1.0, 0, 0]) if abs(u[0]) < 0.9 else np.array([0, 1.0, 0])
        for sx in (-1, 1):
            p0 = ctr + off + side * sx * w
            z_edge = (lo[2] if u[2] > 0 else hi[2]) - ctr[2]
            p0 = p0 + np.array([0, 0, z_edge]) * abs(u[2])
            self.arrows.append((self.tx(p0, pose), self.tx(p0 - off * frac, pose)))

    def label(self, text, p, pose=None, side=1):
        self.labels.append((text, self.tx(p, pose), side))

    def render(self, name, view=(0.62, -1.0, 0.35), up=(0, 0, 1), margin=1.08, bounds=None, shadow=True,
               label_size=44):
        sc = self.sc
        if shadow:
            lo = np.min([[b[0], b[2], b[4]] for b in sc.bounds], axis=0)
            hi = np.max([[b[1], b[3], b[5]] for b in sc.bounds], axis=0)
            if lo[2] < 4:
                sc.shadow((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2,
                          min(max(hi[0] - lo[0], hi[1] - lo[1]) / 2, RB + 6), 0.32)
        sc.fit(view, up=up, margin=margin, bounds=bounds)
        arr = [sc.project([a, b]) for a, b in self.arrows]
        lab = sc.project([q for _, q, _ in self.labels]) if self.labels else []
        arcs = [sc.project(a) for a in self.arcs]
        bdg = sc.project([q for _, q in self.badges]) if self.badges else []
        img = sc.image()
        d = ImageDraw.Draw(img)
        for a, b in arr:
            arrow(d, a, b)
        for pts in arcs:
            polyline_arrow(d, pts)
        for (n, _), (x, y) in zip(self.badges, bdg):
            badge(d, (x, y), n, size=30)
        W = img.size[0]
        used = []
        for (text, _, side), (x, y) in sorted(zip(self.labels, lab), key=lambda t: t[1][1]):
            if side == 0:                         # straight above its anchor
                draw_label(d, text, (x, y - 90 * S), (x, y), align="center", size=label_size)
                continue
            lx = W - 30 * S if side > 0 else 30 * S
            ly = y
            for u in used:                       # keep labels apart
                if u[0] == side and abs(u[1] - ly) < label_size * 1.45 * S:
                    ly = u[1] + label_size * 1.45 * S
            used.append((side, ly))
            draw_label(d, text, (lx, ly), (x, y), align="right" if side > 0 else "left", size=label_size)
        return studio.finish(img, out(name))


# =============================================================================
# cover, views
# =============================================================================
def img_hero(name="00_hero", view=(0.62, -1.0, 0.2), size=(900, 1300), lit=True, angle=6.4):
    st = Step(size)
    for k in ORDER:
        if k in ("light_former",):
            continue
        st.part(k, lit=lit)
    st.extra(xmesh("felt"), "felt")
    st.sc.shadow(0, 0, RB, 0.45)
    st.sc.camera((0, 0, 150), view, dist=3000, view_angle=angle)
    return studio.finish(st.sc.image(), out(name))


def img_lantern():
    st = Step((700, 760))
    for k in ORDER:
        if k not in ("light_former",):
            st.part(k, lit=True)
    body, lens = puck()
    st.sc.camera((0, 0, 238), (0.62, -1.0, 0.25), dist=3000, view_angle=2.6)
    return studio.finish(st.sc.image(), out("09_view_lantern"))


def img_brass():
    """The six brass parts: real brass, or primed resin painted gloss black then brush-on metallic."""
    sc = Scene((1400, 560))
    keys = ["gallery", "lantern_frame", "lantern_floor", "knob", "finial", "nameplate"]
    x = 0.0
    labels = []
    for k in keys:
        m = pmesh(k).copy()
        lo, hi = studio.bbox(m)
        m.translate((x - lo[0], -(lo[1] + hi[1]) / 2 if k != "nameplate" else -lo[1] - 20, -lo[2]), inplace=True)
        sc.add(m, material("brass"))
        lo, hi = studio.bbox(m)
        sc.shadow((lo[0] + hi[0]) / 2, 0, max(hi[0] - lo[0], hi[1] - lo[1]) / 2, 0.25)
        labels.append((fr.PART_NAMES[k], ((lo[0] + hi[0]) / 2, lo[1] - 3, 0)))
        x = hi[0] + 16
    sc.fit((0, -1.0, 0.45), margin=1.08)
    pts = sc.project([q for _, q in labels])
    img = sc.image()
    d = ImageDraw.Draw(img)
    base = max(py for _, py in pts)
    for (t, _), (px, py) in zip(labels, pts):
        draw_label(d, t, (px, base + 34 * S), None, align="center", size=34)
    return studio.finish(img, out("05_brass"))


# =============================================================================
# the kit as it arrives; hardware; the rod
# =============================================================================
def img_kit():
    """The 15 parts as they arrive: primed grey (the brass parts may be real brass), the clear parts clear."""
    sc = Scene((1500, 1050))
    layout = [["tower", "sleeve", "light_former", "cap", "gallery"],
              ["base", "base_plate", "band_red", "band_cream", "lantern_frame"],
              ["lantern_glass", "lantern_floor", "nameplate", "knob", "finial"]]
    placed = []
    y_row = 0.0
    gap = 40
    for r, row in enumerate(reversed(layout)):
        meshes = []
        for k in row:
            shape = fr.print_pose(k, M.parts[k])
            meshes.append((k, studio.to_mesh(shape)))
        widths = [studio.bbox(m)[1][0] - studio.bbox(m)[0][0] for _, m in meshes]
        depth = max(studio.bbox(m)[1][1] - studio.bbox(m)[0][1] for _, m in meshes)
        if r:
            y_row += depth / 2 + 58
        x = -(sum(widths) + gap * (len(widths) - 1)) / 2
        for (k, m), w in zip(meshes, widths):
            lo, hi = studio.bbox(m)
            m.translate((x - lo[0], y_row - (lo[1] + hi[1]) / 2, 0), inplace=True)
            placed.append((k, m))
            x += w + gap
        y_row += depth / 2
    labels = []
    for k, m in placed:
        kind = {"sleeve": "frost", "light_former": "clear", "lantern_glass": "frost"}.get(k, "primer")
        sc.add(m, material(kind))
        lo, hi = studio.bbox(m)
        sc.shadow((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, max(hi[0] - lo[0], hi[1] - lo[1]) / 2, 0.22)
        labels.append((k, ((lo[0] + hi[0]) / 2, lo[1] - 4, 0)))
    sc.fit((0, -0.62, 1.0), margin=1.1)
    pts = sc.project([q for _, q in labels])
    img = sc.image()
    d = ImageDraw.Draw(img)
    num = zones_numbers()
    for (k, _), (x, y) in zip(labels, pts):
        draw_label(d, fr.PART_NAMES[k], (x, y + 30 * S), None, align="center", size=34, sub=num[k])
    return studio.finish(img, out("01_kit"))


def zones_numbers():
    return {p["key"]: f"FR-{i:02d}" for i, p in enumerate(fr.PARTS, 1)}


HW_SHOW = [  # (hardware key, label, qty text)
    ("rod_nut_top", "M5 hex nut", "x 2"),
    ("rod_nyloc", "M5 nyloc nut", "x 1"),
    ("rod_washer_top", "M5 large washer", "x 2"),
    ("gallery_screw_0", "M3 x 12 countersunk", "x 3"),
    ("plate_screw_45", "M3 x 8 countersunk", "x 4"),
    ("knob_screw", "M3 x 16 cap screw", "x 2"),
    ("column_nut_0", "M3 hex nut", "x 9"),
    ("floor_screw_60", "M2.5 x 10 countersunk", "x 3"),
    ("floor_nut_60", "M2.5 hex nut", "x 3"),
    ("finial_screw", "M2 x 6 cap screw", "x 1"),
    ("finial_nut", "M2 hex nut", "x 1"),
]


def img_hardware():
    """Every kind of fastener at the same scale, with its size and quantity."""
    panels = []
    for key, lab, qty in HW_SHOW:
        sc = Scene((330, 250))
        m = hmesh(key)
        lo, hi = studio.bbox(m)
        m.translate(-(lo + hi) / 2, inplace=True)
        if "screw" in key:
            m = m.rotate_y(90, inplace=False)              # screws lying down, head to the left
            if key.startswith(("plate_screw", "nameplate_screw", "finial_screw")):
                m = m.rotate_z(180, inplace=False)
        sc.add(m, material("steel"))
        lo, hi = studio.bbox(m)
        span = 30
        sc.fit((0.0, -0.35, 1.0), margin=1.0,
               bounds=[(-span / 2, span / 2, -span / 2 * 250 / 330 - 4, span / 2 * 250 / 330 - 4, lo[2], hi[2])])
        img = sc.image()
        d = ImageDraw.Draw(img)
        w, h = img.size
        draw_label(d, lab, (w / 2, h - 52 * S), None, align="center", size=30, sub=qty)
        panels.append(img)
    return studio.finish(studio.sheet(panels, cols=6, gap=4), out("02_hardware"))


def img_rod():
    """The M5 rod cut to 180 mm, with a nut on each end to clean the thread."""
    sc = Scene((1300, 380))
    rod = hmesh("tie_rod")
    lo, hi = studio.bbox(rod)
    rod.translate(-(lo + hi) / 2, inplace=True)
    rod = rod.rotate_y(90, inplace=False)
    sc.add(rod, material("steel"))
    for x in (-86, 86):
        n = hmesh("rod_nut_top")
        c = sum(studio.bbox(n)) / 2
        n.translate(-c, inplace=True)
        n = n.rotate_y(90, inplace=False).translate((x, 0, 0), inplace=False)
        sc.add(n, material("steel", soft=True))
    sc.fit((0, -0.25, 1.0), margin=1.0, bounds=[(-105, 105, -10, 10, -4, 4)])
    ends = sc.project([(-90, 0, 0), (90, 0, 0), (-90, 0, 3), (90, 0, 3)])
    img = sc.image()
    d = ImageDraw.Draw(img)
    (x0, y0), (x1, y1) = ends[0], ends[1]
    yd = min(y0, y1) - 70 * S
    ink = studio.INK
    for x in (x0, x1):
        d.line([(x, y0 - 14 * S), (x, yd - 10 * S)], fill=studio.GOLD_RULE, width=int(1.2 * S))
    arrow(d, ((x0 + x1) / 2, yd), (x0, yd), color="#2B2420", width=2.2, head=14, halo=False)
    arrow(d, ((x0 + x1) / 2, yd), (x1, yd), color="#2B2420", width=2.2, head=14, halo=False)
    f = studio.font(30, "medium")
    t = "180 mm"
    tw = d.textlength(t, font=f)
    d.rectangle([((x0 + x1) / 2 - tw / 2 - 12 * S, yd - 20 * S), ((x0 + x1) / 2 + tw / 2 + 12 * S, yd + 20 * S)],
                fill=studio.rgb255(studio.PAPER))
    d.text(((x0 + x1) / 2 - tw / 2, yd - f.size * 0.6), t, font=f, fill=ink)
    draw_label(d, "run a nut on and off each end", (x1 - 40 * S, y1 + 80 * S), (x1 - 8 * S, y1 + 10 * S),
               align="right", size=21)
    return studio.finish(img, out("03_rod"))


# =============================================================================
# paint: the faces to leave unpainted, one picture per part
# =============================================================================
ZONE_VIEWS = {  # (view A, view B, clip B through the axis)
    "base": ((0.5, -1, 0.55), (0.45, -0.8, -1.0), False),
    "nameplate": ((0.25, -1, 0.25), (-0.3, 1, 0.3), False),
    "band_cream": ((0.5, -1, 0.6), (0.5, -1, -0.8), False),
    "band_red": ((0.5, -1, 0.45), (0.6, -1, -0.3), True),
    "knob": ((0.35, -1, 0.25), (-0.5, 1, 0.35), False),
    "tower": ((0.5, -1, 0.45), (0.6, -1, -0.25), True),
    "gallery": ((0.5, -1, 0.6), (0.45, -0.8, -0.9), False),
    "lantern_floor": ((0.5, -1, 0.8), (0.45, -0.8, -0.9), False),
    "lantern_frame": ((0.5, -1, 0.35), (0.6, -1, -0.3), True),
    "cap": ((0.5, -1, 0.4), (0.45, -0.8, -0.9), False),
    "finial": ((0.5, -1, 0.3), (0.45, -0.8, -0.8), False),
}
PAINTED = list(ZONE_VIEWS)
CAPTION_B = {"base": "from below, plate off", "nameplate": "from behind", "band_cream": "from below",
             "band_red": "cut through, from below", "knob": "from behind", "tower": "cut through, from below",
             "gallery": "from below", "lantern_floor": "from below", "lantern_frame": "cut through",
             "cap": "from below", "finial": "from below"}


def img_zones(key):
    mesh, cls = zones.classify(M, key, fr)
    va, vb, clip_b = ZONE_VIEWS[key]
    ims = []
    for view, clip in ((va, False), (vb, clip_b)):
        sc = Scene((620, 600))
        mm = mesh.copy()
        mm.cell_data["cls"] = cls
        if clip:
            n = np.array([1.0, 0, 0])
            mm = mm.clip(normal=tuple(n), origin=(0, 0, 0), invert=True)
        c2 = mm.cell_data["cls"]
        for c, stname in ((zones.MASK, "mask"), (zones.PAINT, FINISH[key]), (zones.BLACK, "matte_black")):
            idx = np.nonzero(c2 == c)[0]
            if len(idx) == 0:
                continue
            sub = mm.extract_cells(idx).extract_surface(algorithm="dataset_surface")
            sc.add(sub, material(stname), outline=False, cull=False)
        outline = studio.to_mesh(M.parts[key])
        if clip:
            outline = outline.clip(normal=(1, 0, 0), origin=(0, 0, 0), invert=True)
        sc.pl.add_silhouette(pv.PolyData(outline.points, outline.faces).clean(tolerance=1e-4), color=studio.OUTLINE,
                             line_width=1.1 * S)
        sc.fit(view, up=(0, 0, 1), margin=1.08)
        ims.append(sc.image())
    return studio.finish(studio.sheet(ims, gap=4), out(f"04_zones_{key}"))


# =============================================================================
# assembly, one picture per step (the order of faro_resin.STEPS)
# =============================================================================
def img_step01_nuts():
    """Captive nuts into their slots, in five groups."""
    panels, titles = [], []

    def grp(parts, nuts, view, pose=None, opacity=None, bounds=None, title="", dist=9.0, size=(560, 520)):
        st = Step(size)
        for k in parts:
            st.part(k, pose=pose, soft=True, opacity=opacity)
        for k in nuts:
            off = nut_slot_dir(k) * dist
            st.hw(k, pose=pose, offset=tuple(off))
        st.sc.fit(view, margin=1.06, bounds=bounds)
        arr = [st.sc.project([a, b]) for a, b in st.arrows]
        img = st.sc.image()
        d = ImageDraw.Draw(img)
        for a, b in arr:
            arrow(d, a, b, width=3.4, head=16)
        panels.append(img)
        titles.append(title)

    grp(["base"], [k for k in ALL_NUTS if k.startswith("plate_nut")] + ["nameplate_nut"], (0.35, -0.7, -1.0),
        title="Base: 4 x M3 + 1 x M3", dist=12)
    grp(["band_red"], ["knob_nut"], (0.9, -0.6, -0.5), opacity=0.35, title="Red band: 1 x M3", dist=10,
        bounds=[(-20, 20, -48, -20, 35, 75)])
    grp(["tower"], [k for k in ALL_NUTS if k.startswith("column_nut")] + ["rod_nut_lower"], (0.4, -0.8, 0.9),
        title="Tower: 3 x M3 + 1 x M5", dist=10, bounds=[(-35, 35, -35, 35, 170, 200)], opacity=0.45)
    grp(["gallery"], [k for k in ALL_NUTS if k.startswith("floor_nut")], (0.4, -0.8, -0.9),
        title="Gallery: 3 x M2.5", dist=10)
    grp(["finial"], ["finial_nut"], (0.5, -1, 0.3), title="Finial: 1 x M2", dist=8, opacity=0.5)
    return studio.finish(studio.sheet(panels, titles=titles, cols=5, gap=10, title_h=90, title_size=54), out("06_01_nuts"))


def img_step02_rod():
    st = Step(WIDE)
    pose = on_side
    st.part("tower", pose=pose, soft=True, clip=((1, 0, 0), (0, 0, 0)))
    st.hw("rod_nut_lower", pose=pose, highlight=False, soft=True)
    st.hw("tie_rod", pose=pose, offset=(0, 0, 40), label="M5 rod, 180 mm", side=0)
    st.hw("rod_washer_top", pose=pose, offset=(0, 0, 60), arrow_to=False, label=None, side=1)
    st.hw("rod_nut_top", pose=pose, offset=(0, 0, 60), label="washer, M5 nut", side=0)
    return st.render("06_02_rod", view=(0.15, -1.0, 0.35), up=(0, 0, 1), margin=1.35)


def img_step03_sleeve():
    st = Step(WIDE)
    pose = on_side
    st.part("tower", pose=pose, soft=True, clip=((1, 0, 0), (0, 0, 0)))
    for k in ROD:
        st.hw(k, pose=pose, highlight=False, soft=True, arrow_to=False)
    st.part("sleeve", pose=pose, offset=(0, 0, -112), highlight=True)
    st.arrow_pair("sleeve", (0, 0, -112), pose=pose, frac=0.55)
    return st.render("06_03_sleeve", view=(0.15, -1.0, 0.35), margin=1.05)


def img_step04_nameplate():
    st = Step(WIDE)
    pose = flip_x
    st.part("base", pose=pose, soft=True, opacity=0.4)
    st.part("nameplate", pose=pose, offset=(0, -16, 0), highlight=True)
    npl = studio.bbox(pmesh("nameplate"))
    c = (npl[0] + npl[1]) / 2
    st.move(c + np.array([0, -16, 0]), c, pose)
    st.hw("nameplate_nut", pose=pose, highlight=False, soft=True)
    st.hw("nameplate_screw", pose=pose, offset=(0, 0, -26), label="M3 x 16", side=1)
    st.label("tab into slot", c + np.array([0, -16, 0]), pose, side=-1)
    return st.render("06_04_nameplate", view=(0.55, -1.0, 0.45), margin=1.12, shadow=False)


def img_step05_stack():
    st = Step(WIDE)
    st.part("base", soft=True)
    st.part("nameplate", soft=True)
    st.part("band_cream", offset=(0, 0, 22), highlight=True)
    st.part("band_red", offset=(0, 0, 50), highlight=True)
    st.arrow_pair("band_cream", (0, 0, 22), spread=RB + 6, frac=0.8)
    st.arrow_pair("band_red", (0, 0, 28), spread=RB + 2, frac=0.8)
    key_pegs = fr._dir(fr.PEG_ANGLES[-1])
    st.label("large peg", (key_pegs.X * fr.PEG_R, key_pegs.Y * fr.PEG_R, fr.Z_CB0 + LIFT + 20), side=-1)
    kd = fr._dir(fr.KEYS["cream_down"])
    st.label("key tab", (kd.X * 41, kd.Y * 41, fr.Z_CB1 + LIFT + 50), side=1)
    return st.render("06_05_stack", view=(0.55, -1.0, 0.5), margin=1.06)


def img_step06_knob():
    st = Step(WIDE)
    for k in ("base", "nameplate", "band_cream"):
        st.part(k, soft=True)
    st.part("band_red", soft=True, opacity=0.35)
    st.hw("knob_nut", highlight=False, soft=True)
    st.part("knob", offset=(0, -22, 0), highlight=True)
    kb = studio.bbox(pmesh("knob"))
    c = (kb[0] + kb[1]) / 2
    st.move(c + np.array([0, -22, 0]), c + np.array([0, -6, 0]))
    st.hw("knob_screw", offset=(0, 0, 40), label="M3 x 16", side=1)
    st.label("emblem upright", c + np.array([0, -28, 0]), side=-1)
    return st.render("06_06_knob", view=(0.55, -1.0, 0.55), margin=1.05,
                     bounds=[(-50, 50, -70, 50, 0, 120)])


def img_step07_lights():
    st = Step(WIDE)
    for k in ("base", "band_cream"):
        st.part(k, soft=True, opacity=0.3)
    st.part("nameplate", soft=True)
    st.part("band_red", soft=True, opacity=0.3)
    st.part("knob", soft=True)
    st.part("light_former", highlight=True)
    wire, beads = lights()
    st.extra(wire, "copper", highlight=True, outline=False)
    st.extra(beads, "bead", outline=False)
    st.extra(plug(), "puck")
    hp = helix_points()
    st.label("wind up", hp[len(hp) // 2], side=1)
    st.label("end in hole", hp[-1], side=-1)
    st.label("rear port", (0, RB, fr.USBC_Z + LIFT), side=1)
    return st.render("06_07_lights", view=(0.9, -0.7, 0.3), margin=1.04)


def img_step08_tower():
    st = Step(WIDE)
    for k in BODY:
        st.part(k, soft=True)
    st.part("light_former", soft=True)
    wire, beads = lights()
    st.extra(wire, "copper", outline=False)
    st.extra(beads, "bead", outline=False)
    off = (0, 0, 95)
    st.part("tower", offset=off, highlight=True)
    st.part("sleeve", offset=off, opacity=0.5)
    for k in ROD:
        st.hw(k, offset=off, highlight=False, arrow_to=False)
    st.arrow_pair("tower", (0, 0, 60), spread=52, frac=0.8)
    st.label("rod", (0, 0, fr.ROD_BOTTOM + LIFT + 95), side=1)
    return st.render("06_08_tower", view=(0.55, -1.0, 0.25), margin=1.03)


def img_step09_nyloc():
    st = Step(WIDE)
    pose = flip_x
    for k in BODY + ["light_former", "tower", "sleeve"]:
        st.part(k, pose=pose, soft=True, opacity=0.4 if k == "base" else None)
    for k in ROD:
        st.hw(k, pose=pose, highlight=False, soft=True, arrow_to=False)
    st.hw("rod_washer_bottom", pose=pose, offset=(0, 0, -22), arrow_to=False, label="washer", side=-1)
    st.hw("rod_nyloc", pose=pose, offset=(0, 0, -22), label="M5 nyloc", side=1)
    return st.render("06_09_nyloc", view=(0.55, -1.0, 0.75), margin=1.08, shadow=False,
                     bounds=[(-60, 60, -60, 60, -70, 20)])


def img_step10_glow():
    st = Step(WIDE)
    for k in BODY + ["light_former", "tower"]:
        st.part(k, soft=False)
    st.part("sleeve", lit=True)
    wire, _ = lights(coil=False)
    st.extra(wire, "copper", outline=False, fit=False)
    st.extra(plug(), "puck", fit=False)
    st.sc.shadow(0, 0, RB, 0.35)
    return st.render("06_10_glow", view=(0.35, -1.0, 0.18), margin=1.03, shadow=False,
                     bounds=[(-RB, RB, -RB, RB, 0, 200)])


def img_step11_gallery():
    st = Step(WIDE)
    for k in BODY + ["tower"]:
        st.part(k, soft=True)
    off = np.array([0, 0, 28.0])
    st.part("gallery", offset=tuple(off), highlight=True)
    st.arrow_pair("gallery", (0, 0, 24), spread=RG_SPREAD, frac=0.8)
    for a in fr.COLUMN_ANGLES:
        k = f"gallery_screw_{int(a)}"
        st.hw(k, offset=tuple(off + np.array([0, 0, 22])),
              label="M3 x 12, x 3" if a == 0 else None, side=1)
    kd = fr._dir(fr.KEYS["gallery"])
    st.label("key tab", (kd.X * 30, kd.Y * 30, 192 + LIFT + 28), side=-1)
    return st.render("06_11_gallery", view=(0.55, -1.0, 0.75), margin=1.05,
                     bounds=[(-50, 50, -50, 50, 150, 280)])


RG_SPREAD = 52


def img_step12_lantern():
    # (a) frame upside down: glass in, floor in and turned
    a = Step((640, 760))
    pose = flip_x
    a.part("lantern_frame", pose=pose, soft=True)
    a.part("lantern_glass", pose=pose, offset=(0, 0, -36), highlight=True)
    a.arrow_pair("lantern_glass", (0, 0, -36), spread=34, frac=0.7)
    turn = lambda m: m.rotate_z(-fr.FLOOR_TURN, point=(0, 0, 0), inplace=False)
    fl = turn(pmesh("lantern_floor"))
    a.part("lantern_floor", pose=pose, offset=(0, 0, -62), highlight=True, mesh=fl)
    zf = fr.FLOOR_Z[0] + LIFT - 62 - 4
    arc = [(31 * math.sin(math.radians(t)), -31 * math.cos(math.radians(t)), zf) for t in np.linspace(-40, 0, 24)]
    a.arcs.append([Step.tx(p, pose) for p in arc])
    a.label("turn 15°", (0, -26, zf), pose, side=1)
    a.sc.fit((0.5, -1.0, 0.55), margin=1.15)
    pa = a.render("06_12a_lantern", view=(0.5, -1.0, 0.55), margin=1.2, shadow=False, label_size=56)
    # (b) frame into the gallery seat, three screws down through the floor
    b = Step((1000, 760))
    for k in ("tower", "gallery"):
        b.part(k, soft=True)
    b.part("lantern_frame", highlight=True, opacity=0.45)
    b.part("lantern_glass", soft=True, opacity=0.3)
    b.part("lantern_floor", soft=True)
    for ang in fr.FLOOR_SCREW_ANGLES:
        b.hw(f"floor_screw_{int(ang)}", offset=(0, 0, 44),
             label="M2.5 x 10, x 3" if ang == 60 else None, side=1)
    kd = fr._dir(fr.FRAME_KEY_ANGLE)
    pb = b.render("06_12b_lantern", view=(0.55, -1.0, 0.8), margin=1.05, bounds=[(-46, 125, -46, 46, 170, 260)],
                  label_size=56)   # room on the right for the label
    from PIL import Image
    ia, ib = Image.open(pa), Image.open(pb)
    ia, ib = ia.resize((ia.size[0] * S, ia.size[1] * S)), ib.resize((ib.size[0] * S, ib.size[1] * S))
    sh = Image.new("RGB", (ia.size[0] + ib.size[0] + 10 * S, max(ia.size[1], ib.size[1])), studio.rgb255(studio.PAPER))
    sh.paste(ia, (0, 0))
    sh.paste(ib, (ia.size[0] + 10 * S, 0))
    pa.unlink()
    pb.unlink()
    return studio.finish(sh, out("06_12_lantern"))


def img_step13_puck():
    st = Step(WIDE)
    for k in ("tower", "gallery", "lantern_floor"):
        st.part(k, soft=True)
    st.part("lantern_frame", soft=True, opacity=0.45)
    st.part("lantern_glass", soft=True, opacity=0.3)
    body, lens = puck(fr.Z_G1 + LIFT + 60)
    st.extra(body, "puck", highlight=True)
    st.extra(lens, "paper_lens", outline=False)
    st.move((0, 34, fr.Z_G1 + LIFT + 60), (0, 34, fr.Z_G1 + LIFT + 20))
    st.move((0, -34, fr.Z_G1 + LIFT + 60), (0, -34, fr.Z_G1 + LIFT + 20))
    st.label("LED puck", (-fr.PUCK[0], 0, fr.Z_G1 + LIFT + 64), side=-1)
    return st.render("06_13_puck", view=(0.55, -1.0, 0.55), margin=1.05, bounds=[(-46, 46, -46, 46, 185, 300)])


def img_step14_finial():
    st = Step(WIDE)
    pose = flip_x
    st.part("cap", pose=pose, soft=True, clip=((1, 0, 0), (0, 0, 0)))
    st.part("finial", pose=pose, highlight=True)
    st.hw("finial_nut", pose=pose, highlight=False, soft=True)
    st.hw("finial_screw", pose=pose, offset=(0, 0, -24), label="M2 x 6", side=1)
    st.label("finial stem", (0, 0, fr.Z_TOP + LIFT - 6), pose, side=-1)
    return st.render("06_14_finial", view=(0.6, -1.0, 0.5), margin=1.1, shadow=False)


def img_step15_cap():
    st = Step(WIDE)
    for k in ("tower", "gallery", "lantern_floor", "lantern_frame", "lantern_glass"):
        st.part(k, soft=True)
    lift = 30.0
    entry = lambda m: m.rotate_z(-fr.LOCK_TURN_DEG, point=(0, 0, 0), inplace=False)
    st.part("cap", offset=(0, 0, lift), highlight=True, mesh=entry(pmesh("cap")))
    st.part("finial", offset=(0, 0, lift))
    z1 = fr.Z_L1 + LIFT
    rc = fr.CAP_RIM_R
    for sx in (-1, 1):
        st.arrows.append((np.array([sx * (rc + 7), -6, z1 + lift + 4]), np.array([sx * (rc + 7), -6, z1 + 10])))
    r_arc = rc + 6
    st.arcs.append([(r_arc * math.sin(math.radians(a_)), -r_arc * math.cos(math.radians(a_)), z1 + 1)
                    for a_ in np.linspace(50, -50, 40)])     # decreasing angle: clockwise from above
    st.badges += [(1, (rc + 16, -6, z1 + lift - 6)), (2, (0, -(r_arc + 6), z1 - 12))]
    st.label("lugs over slots", (0, -(fr.R_LIP - 1), z1 - fr.LIP_H - 2.4 + lift), side=-1)
    return st.render("06_15_cap", view=(0.45, -1.0, 0.32), margin=1.06,
                     bounds=[(-46, 46, -46, 46, z1 - 40, fr.Z_TOP + LIFT + lift + 2)])


def img_step16_bottom():
    st = Step(WIDE)
    pose = flip_x
    for k in ORDER:
        if k in ("base_plate", "light_former", "sleeve", "lantern_glass"):
            continue
        st.part(k, pose=pose, soft=True)
    st.extra(ballast(), "steel", pose=pose)
    off = np.array([0, 0, -26.0])
    st.part("base_plate", pose=pose, offset=tuple(off), highlight=True)
    for a in fr.BOSS_ANGLES:
        st.hw(f"plate_screw_{int(a)}", pose=pose, offset=tuple(off * 2.1),
              label="M3 x 8, x 4" if a == 45 else None, side=1)
    felt = xmesh("felt")
    felt.translate(tuple(off * 3.2), inplace=True)
    st.extra(felt, "felt", pose=pose)
    st.label("felt", (0, -40, fr.FELT_RECESS + LIFT - 1.5 + off[2] * 3.2), pose, side=-1)
    st.label("ballast (optional)", (fr._dir(315).X * 40, fr._dir(315).Y * 40, 14), pose, side=-1)
    return st.render("06_16_bottom", view=(0.5, -1.0, 0.8), margin=1.05, shadow=False,
                     bounds=[(-60, 60, -60, 60, -30, 95)])


# =============================================================================
# the fairy lights in detail; the light; the underside
# =============================================================================
def img_lights_detail():
    """Winding the lights: the former on its own with the spiral on it."""
    a = Step((1000, 1100))
    a.part("light_former", highlight=False)
    wire, beads = lights(feed=False)
    a.extra(wire, "copper", outline=False)
    a.extra(beads, "bead", outline=False)
    hp = helix_points()
    a.label("start at the bottom", hp[0], side=1)
    a.label("8 clip slots a turn", hp[len(hp) // 2], side=-1)
    a.label("end into the hole", hp[-1], side=1)
    return a.render("07_lights_detail", view=(1.0, -0.6, 0.15), margin=1.02, shadow=False, label_size=40)


def img_cutaway():
    """The assembled lamp cut in half: lights on the former, rod, puck on the floor, windows lit."""
    st = Step((900, 1300))
    clip = ((1, 0, 0), (0, 0, 0))
    for k in ORDER:
        st.part(k, clip=None if k in ("knob", "nameplate", "finial") else clip, lit=k in LIT)
    for k in ROD_ALL:
        st.hw(k, highlight=False, arrow_to=False)
    wire, beads = lights(feed=True)
    st.extra(wire.clip(normal=(1, 0, 0), origin=(0, 0, 0), invert=True), "copper", outline=False)
    st.extra(beads, "bead", outline=False)
    body, lens = puck()
    st.extra(body.clip(normal=(1, 0, 0), origin=(0, 0, 0), invert=True), "puck")
    st.extra(lens.clip(normal=(1, 0, 0), origin=(0, 0, 0), invert=True), "paper_lens", outline=False)
    st.sc.shadow(0, 0, RB, 0.35)
    return st.render("08_cutaway", view=(1.0, -0.35, 0.2), margin=1.04, shadow=False,
                     bounds=[(-60, 60, -60, 60, 0, 301)])


JOBS = {
    "00_hero": img_hero, "09_view_lantern": img_lantern, "05_brass": img_brass, "01_kit": img_kit, "02_hardware": img_hardware, "03_rod": img_rod,
    **{f"04_zones_{k}": (lambda k=k: img_zones(k)) for k in PAINTED},
    "06_01_nuts": img_step01_nuts, "06_02_rod": img_step02_rod, "06_03_sleeve": img_step03_sleeve,
    "06_04_nameplate": img_step04_nameplate, "06_05_stack": img_step05_stack, "06_06_knob": img_step06_knob,
    "06_07_lights": img_step07_lights, "06_08_tower": img_step08_tower, "06_09_nyloc": img_step09_nyloc,
    "06_10_glow": img_step10_glow, "06_11_gallery": img_step11_gallery, "06_12_lantern": img_step12_lantern,
    "06_13_puck": img_step13_puck, "06_14_finial": img_step14_finial, "06_15_cap": img_step15_cap,
    "06_16_bottom": img_step16_bottom, "07_lights_detail": img_lights_detail, "08_cutaway": img_cutaway,
}


def main(words):
    for name, fn in JOBS.items():
        if words and not any(w in name for w in words):
            continue
        fn()


if __name__ == "__main__":
    main(sys.argv[1:])
