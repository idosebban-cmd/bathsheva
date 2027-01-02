"""The build manual's render studio, ported from the approved prototype's manual
(branch claude/rocket-speaker-3d-model-xav3pn: render.py, faro/studio.py, faro/manual/illustrate.py).

One style throughout: clean studio renders on the manual's warm off-white paper colour (so they sit on the
page without a box), fine dark outlines, serif labels with thin gold leader lines. Parts already in place
keep their real colours, a little lighter; the part added in a step is drawn in full colour with a deep
red outline.

Needs pyvista (pip install pyvista); off-screen rendering uses OSMesa or EGL.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pyvista as pv
import vtk
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"

# ---- the manual's palette ---------------------------------------------------
PAPER = "#F8F4EC"                  # page colour; images use it as their background
INK = (43, 36, 32)                 # body text
GREY_INK = (110, 95, 82)
GOLD_RULE = (176, 138, 62)         # leader lines, rules, number rings
ACCENT = "#9B1B14"                 # highlight outline / arrows (the Faro red, a touch deeper)
OUTLINE = "#4A3E34"                # fine outlines
ARROW_INK = "#15110F"

# finishes (approved colours; water-based satin enamel, brushed and rolled, no clear coat)
CREAM = "#F9F2E1"
RED = "#8A1C15"
BLACK_SATIN = "#121212"
MATTE_BLACK = "#1F1D1C"
BRASS = "#C4A15A"
PRIMER = "#A6A5A0"                 # the kit arrives primed grey
FROST = "#F3F1EC"                  # frosted clear resin
GLOW = "#FFD7A0"                   # lit frosted panels
MASK = "#4F86C6"                   # faces to leave unpainted (masking-tape blue)
STEEL = "#8E9095"
COPPER = "#B8733A"
BEAD = "#FFD27A"
FELT = "#6A6560"

LIGHT_KEY, LIGHT_FILL, LIGHT_RIM = 1.9, 0.8, 0.9
LIGHT_GAIN = 1.27
S = 2                               # render scale for crisp lines and text


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lin(h):
    """VTK's PBR shader takes linear colour: an sRGB hex code must be linearised first."""
    return tuple(c ** 2.2 for c in hexrgb(h))


def rgb255(h):
    return tuple(int(round(c * 255)) for c in hexrgb(h))


def font(size, kind="regular"):
    f = {"regular": "EBGaramond-Regular.ttf", "medium": "EBGaramond-Medium.ttf",
         "italic": "EBGaramond-Italic.ttf", "display": "CormorantGaramond-SemiBold.ttf"}[kind]
    return ImageFont.truetype(str(FONTS / f), int(size * S))


# ---- meshing ------------------------------------------------------------------
_MESH_CACHE: dict = {}


def to_mesh(shape, tol=0.03, angle_deg=4.0):
    """Triangulate a CAD solid for rendering, with exact surface normals from the CAD surface (averaged
    normals make curved metal look hammered). Cached per shape."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepLib import BRepLib_ToolTriangulatedShape
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.IMeshTools import IMeshTools_Parameters
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location

    key = (id(shape), tol)
    if key in _MESH_CACHE:
        return _MESH_CACHE[key][1].copy()
    BRepTools.Clean_s(shape.wrapped)          # re-mesh at these settings, whatever was meshed before
    prm = IMeshTools_Parameters()
    prm.Deflection = tol
    prm.Angle = math.radians(angle_deg)
    prm.Relative = False
    prm.InParallel = True
    BRepMesh_IncrementalMesh(shape.wrapped, prm)
    pts, nrm, tris, fid, off = [], [], [], [], 0
    for k, face in enumerate(shape.faces()):
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face.wrapped, loc)
        if tri is None:
            continue
        BRepLib_ToolTriangulatedShape.ComputeNormals_s(face.wrapped, tri)
        trsf = loc.Transformation()
        rev = face.wrapped.Orientation() == TopAbs_REVERSED
        n_nodes = tri.NbNodes()
        for i in range(1, n_nodes + 1):
            q = tri.Node(i).Transformed(trsf)
            pts.append((q.X(), q.Y(), q.Z()))
            d = tri.Normal(i).Transformed(trsf)
            s = -1.0 if rev else 1.0
            nrm.append((s * d.X(), s * d.Y(), s * d.Z()))
        for i in range(1, tri.NbTriangles() + 1):
            a, b, c = tri.Triangle(i).Get()
            if rev:
                b, c = c, b
            tris.append((3, a - 1 + off, b - 1 + off, c - 1 + off))
            fid.append(k)
        off += n_nodes
    m = pv.PolyData(np.array(pts, float), np.array(tris).ravel())
    m.point_data["Normals"] = np.array(nrm)
    m.cell_data["face"] = np.array(fid)
    _MESH_CACHE[key] = (shape, m)          # keep the shape alive so its id isn't reused
    return m.copy()


def bbox(m):
    b = m.bounds
    return np.array([b[0], b[2], b[4]]), np.array([b[1], b[3], b[5]])


def tube(points, r, n=24):
    spline = pv.Spline(np.asarray(points, dtype=float), max(200, 6 * len(points)))
    return spline.tube(radius=r, n_sides=n)


# ---- the studio -------------------------------------------------------------------
def _studio_environment(size=(512, 1024)):
    """An equirectangular 'photo studio': warm walls, a big soft box up front-left, strip lights either
    side and a light floor."""
    h, w = size
    lat = np.linspace(math.pi / 2, -math.pi / 2, h)[:, None]
    lon = np.linspace(-math.pi, math.pi, w)[None, :]
    wall = 0.15 + 0.15 * np.clip(np.sin(lat), -0.5, 1)
    img = np.repeat(wall[..., None], 3, axis=2) * np.array([1.0, 0.95, 0.88])
    img = np.broadcast_to(img, (h, w, 3)).copy()

    def box(lat0, lat1, lon0, lon1, level, soft=0.08):
        la = np.clip(np.minimum(lat - math.radians(lat0), math.radians(lat1) - lat) / soft, 0, 1)
        dl = (lon - math.radians(lon0) + math.pi) % (2 * math.pi) - math.pi
        dl1 = (math.radians(lon1) - lon + math.pi) % (2 * math.pi) - math.pi
        lo = np.clip(np.minimum(dl, dl1) / soft, 0, 1)
        return (la * lo)[..., None] * level

    img += box(20, 65, -150, -95, 1.0)
    img += box(-5, 55, 20, 32, 0.9)
    img += box(-5, 55, -35, -25, 0.6)
    img += box(10, 50, 120, 175, 0.55)
    img += box(70, 90, -180, 180, 0.25)
    floor = lat[:, 0] < -0.05
    img[floor] = img[floor] * 0.55 + np.array([0.42, 0.39, 0.34])
    tex = pv.Texture((np.clip(img, 0, 1) * 255).astype(np.uint8))
    tex.mipmap = True
    tex.interpolate = True
    return tex


_ENV = None


def material(kind, soft=False):
    """PBR style for a finish. soft: parts already in place, a little lighter."""
    st = {
        "cream": dict(color=lin(CREAM), pbr=True, metallic=0.0, roughness=0.32),
        "red": dict(color=lin(RED), pbr=True, metallic=0.0, roughness=0.32),
        "black": dict(color=lin(BLACK_SATIN), pbr=True, metallic=0.0, roughness=0.38),
        "matte_black": dict(color=lin(MATTE_BLACK), pbr=True, metallic=0.0, roughness=0.9),
        "brass": dict(color=lin(BRASS), pbr=True, metallic=1.0, roughness=0.42),
        "primer": dict(color=lin(PRIMER), pbr=True, metallic=0.0, roughness=0.8),
        "frost": dict(color=lin(FROST), opacity=0.55, pbr=True, metallic=0.0, roughness=0.3),
        "clear": dict(color=lin("#E9EEF0"), opacity=0.45, pbr=True, metallic=0.0, roughness=0.15),
        "glow": dict(color=hexrgb(GLOW), lighting=False),
        "mask": dict(color=lin(MASK), pbr=True, metallic=0.0, roughness=0.6),
        "steel": dict(color=lin(STEEL), pbr=True, metallic=1.0, roughness=0.35),
        "copper": dict(color=lin(COPPER), pbr=True, metallic=0.8, roughness=0.35),
        "bead": dict(color=hexrgb(BEAD), lighting=False),
        "felt": dict(color=lin(FELT), pbr=True, metallic=0.0, roughness=1.0),
        "puck": dict(color=lin("#F2F0EA"), pbr=True, metallic=0.0, roughness=0.4),
        "paper_lens": dict(color=hexrgb("#FFE3A8"), lighting=False),
    }[kind]
    st = dict(st)
    if soft and st.get("lighting", True) is not False:
        c = np.array(st["color"]) ** (1 / 2.2)                 # mix in sRGB, or reds go pink
        paper = np.array(lin(PAPER)) ** (1 / 2.2)
        st["color"] = tuple((c * 0.82 + paper * 0.18) ** 2.2)
    return st


class Scene:
    """A studio plotter on the manual's paper colour, with outline helpers and world -> image projection."""

    def __init__(self, size=(1400, 1000), lights=1.0):
        global _ENV
        self.size = (size[0] * S, size[1] * S)
        pl = pv.Plotter(off_screen=True, window_size=list(self.size), lighting="none")
        pl.set_background(PAPER)
        pl.enable_anti_aliasing("ssaa")
        if _ENV is None:
            _ENV = _studio_environment()
        pl.set_environment_texture(_ENV)
        pl.renderer.GetEnvMapPrefiltered().SetPrefilterMaxSamples(256)
        pl.renderer.SetEnvironmentUp(0, 0, 1)
        pl.renderer.SetEnvironmentRight(1, 0, 0)
        for pos, k in (((-500, -700, 700), LIGHT_KEY), ((700, -350, 250), LIGHT_FILL), ((150, 800, 600), LIGHT_RIM)):
            pl.add_light(pv.Light(position=pos, focal_point=(0, 0, 150), intensity=k * LIGHT_GAIN * lights))
        self.pl = pl
        self.bounds = []

    def add(self, m, style, outline=True, highlight=False, smooth=True, cull=False, fit=True):
        if m is None or m.n_cells == 0:
            return None
        if fit:
            self.bounds.append(m.bounds)
        a = self.pl.add_mesh(m, smooth_shading=smooth, **style)
        if cull is not None:
            a.GetProperty().SetBackfaceCulling(bool(cull))
        if highlight or outline:
            clean = pv.PolyData(m.points, m.faces).clean(tolerance=1e-4)
            self.pl.add_silhouette(clean, color=ACCENT if highlight else OUTLINE,
                                   line_width=(3.0 if highlight else 1.1) * S)
        return a

    def shadow(self, x, y, r, strength=0.35, z=0.05):
        g = pv.Disc(center=(x, y, z), inner=0, outer=r * 1.9, normal=(0, 0, 1), r_res=40, c_res=96)
        d = np.linalg.norm(g.points[:, :2] - np.array([x, y]), axis=1)
        a = strength * np.exp(-(np.maximum(d - r * 0.75, 0) / (r * 0.28 + 3)) ** 2)
        rgba = np.zeros((len(d), 4))
        rgba[:, :3] = np.array([0.30, 0.24, 0.19]) * 255
        rgba[:, 3] = np.clip(a, 0, 1) * 255
        g["rgba"] = rgba.astype(np.uint8)
        self.pl.add_mesh(g, scalars="rgba", rgba=True, lighting=False, show_scalar_bar=False)

    def camera(self, focal, direction, dist=1000, view_angle=22, parallel_scale=None, up=(0, 0, 1)):
        d = np.array(direction, dtype=float)
        d /= np.linalg.norm(d)
        c = self.pl.camera
        c.focal_point = tuple(focal)
        c.position = tuple(np.array(focal) + d * dist)
        c.up = up
        if parallel_scale:
            self.pl.enable_parallel_projection()
            c.parallel_scale = parallel_scale
        else:
            c.view_angle = view_angle
        self.pl.reset_camera_clipping_range()

    def fit(self, direction, up=(0, 0, 1), margin=1.1, bounds=None):
        """Orthographic view along `direction`, framed to everything added (or `bounds`)."""
        bl = bounds or self.bounds
        lo = np.min([[b[0], b[2], b[4]] for b in bl], axis=0)
        hi = np.max([[b[1], b[3], b[5]] for b in bl], axis=0)
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        d = np.array(direction, float)
        d /= np.linalg.norm(d)
        right = np.cross(-d, np.array(up, float))
        right /= np.linalg.norm(right)
        tup = np.cross(right, -d)
        ctr = (lo + hi) / 2
        rel = corners - ctr
        r_ = rel @ right
        u_ = rel @ tup
        ctr = ctr + right * (r_.max() + r_.min()) / 2 + tup * (u_.max() + u_.min()) / 2
        aspect = self.size[0] / self.size[1]
        half = max((u_.max() - u_.min()) / 2, (r_.max() - r_.min()) / 2 / aspect) * margin
        self.camera(ctr, d, dist=3000, parallel_scale=half, up=tuple(tup))

    def project(self, pts):
        self.pl.render()
        co = vtk.vtkCoordinate()
        co.SetCoordinateSystemToWorld()
        out = []
        for q in pts:
            co.SetValue(*[float(v) for v in q])
            x, y = co.GetComputedDoubleDisplayValue(self.pl.renderer)
            out.append((x, self.size[1] - y))
        return out

    def image(self):
        img = Image.fromarray(self.pl.screenshot(return_img=True))
        self.pl.close()
        return img


# ---- 2D annotation (drawn on the render at S x scale) -------------------------
def draw_label(d, text, at, anchor, align="left", size=17, sub=None, color=INK):
    """Label at `at` (image px) with a thin gold leader to `anchor`, ending in a dot. The leader starts at the
    side of the text that faces the anchor and is drawn under the text, so it never crosses it."""
    f = font(size)
    x, y = at
    tw = d.textlength(text, font=f)
    tx = x - tw if align == "right" else (x - tw / 2 if align == "center" else x)
    halo = rgb255(PAPER)
    if anchor is not None:
        if align == "center":
            lx, ly = x, (y + f.size * 0.55 if anchor[1] > y else y - f.size * 0.75)
        elif anchor[0] < tx:
            lx, ly = tx - 8 * S, y
        else:
            lx, ly = tx + tw + 8 * S, y
        d.line([(lx, ly), anchor], fill=GOLD_RULE, width=int(1.2 * S))
        r = 2.6 * S
        d.ellipse([anchor[0] - r, anchor[1] - r, anchor[0] + r, anchor[1] + r], fill=GOLD_RULE)
    d.text((tx, y - f.size * 0.62), text, font=f, fill=color, stroke_width=int(2.5 * S), stroke_fill=halo)
    if sub:
        fs = font(size * 0.78, "italic")
        sw = d.textlength(sub, font=fs)
        sx = x - sw if align == "right" else (x - sw / 2 if align == "center" else x)
        d.text((sx, y + f.size * 0.45), sub, font=fs, fill=GREY_INK, stroke_width=int(2 * S), stroke_fill=halo)


def badge(d, center, n, size=15, fill=(248, 244, 236), ring=GOLD_RULE, ink=INK):
    r = size * S
    x, y = center
    d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=ring, width=int(1.6 * S))
    f = font(size * 1.15, "medium")
    t = str(n)
    tw = d.textlength(t, font=f)
    d.text((x - tw / 2, y - f.size * 0.62), t, font=f, fill=ink)


def arrow(d, a, b, color=ARROW_INK, width=4.4, head=21, halo=True):
    col = rgb255(color) if isinstance(color, str) else color
    paper = rgb255(PAPER)
    if halo:
        d.line([a, b], fill=paper, width=int((width + 4) * S))
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    h = head * S
    p1 = (b[0] - h * math.cos(ang - 0.42), b[1] - h * math.sin(ang - 0.42))
    p2 = (b[0] - h * math.cos(ang + 0.42), b[1] - h * math.sin(ang + 0.42))
    if halo:
        d.polygon([b, p1, p2], outline=paper, width=int(2 * S))
    stem = (b[0] - h * 0.8 * math.cos(ang), b[1] - h * 0.8 * math.sin(ang))
    d.line([a, stem], fill=col, width=int(width * S))
    d.polygon([b, p1, p2], fill=col)


def polyline_arrow(d, pts, color=ARROW_INK, width=4.6, head=24):
    col = rgb255(color)
    paper = rgb255(PAPER)
    d.line(pts, fill=paper, width=int((width + 4) * S), joint="curve")
    d.line(pts, fill=col, width=int(width * S), joint="curve")
    arrow(d, pts[-2], pts[-1], color=color, width=width, head=head, halo=False)


def finish(img, path: Path):
    """Downsample from the S x working size and save."""
    path.parent.mkdir(parents=True, exist_ok=True)
    w, h = img.size
    img = img.resize((w // S, h // S), Image.LANCZOS)
    img.save(path)
    print("  ", path.name, img.size, flush=True)
    return path


def sheet(panels, gap=16, titles=None, title_h=70, cols=None, title_size=30):
    """Lay images side by side (or in a grid), each with an optional title above."""
    cols = cols or len(panels)
    rows = [panels[i:i + cols] for i in range(0, len(panels), cols)]
    pw = max(p.size[0] for p in panels)
    ph = max(p.size[1] for p in panels)
    th = title_h * S if titles else 0
    g = gap * S
    W = cols * pw + (cols - 1) * g
    H = len(rows) * (ph + th) + (len(rows) - 1) * g
    out = Image.new("RGB", (W, H), rgb255(PAPER))
    d = ImageDraw.Draw(out)
    for r, row in enumerate(rows):
        for c, im in enumerate(row):
            x, y = c * (pw + g), r * (ph + th + g)
            out.paste(im, (x + (pw - im.size[0]) // 2, y + th))
            if titles:
                t = titles[r * cols + c]
                f = font(title_size, "display")
                tw = d.textlength(t, font=f)
                d.text((x + (pw - tw) / 2, y + 8 * S), t, font=f, fill=INK)
                d.line([(x + 40 * S, y + th - 12 * S), (x + pw - 40 * S, y + th - 12 * S)], fill=GOLD_RULE,
                       width=int(2 * S))
    return out
