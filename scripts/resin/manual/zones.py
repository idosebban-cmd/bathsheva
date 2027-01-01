"""Where each part is painted, found from the assembled resin lamp (backend/app/cad/faro_resin.py).

Every part's surface is cut into small triangles (edges up to 1 mm) and each is put in one class:

* mask   - leave unpainted: within PAINT_GAP of another part or fastener (a fit or bearing face), or hidden
           inside the lamp;
* paint  - the part's colour: seen from outside the assembled lamp (depth-buffer renders from 80 directions,
           every other part, fastener, the felt and the LED puck in place as occluders);
* black  - matte black: the hidden inside of the tower and the cap (the light block).

The results are then checked against the resin README's list of faces to leave unpainted
(faro_resin.UNPAINTED), which is the source of truth: a few faces it names explicitly are set by rule
(`_rules`). Results are cached in .cache/ next to this file.
"""
from __future__ import annotations

import math
import pickle
from pathlib import Path

import numpy as np
import pyvista as pv

import studio

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
MAX_EDGE = 1.0
DIRS = 80
RES = 1600

MASK, PAINT, BLACK = 0, 1, 2


def _fibonacci(n):
    out = []
    g = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        out.append((r * math.cos(g * i), r * math.sin(g * i), z))
    return np.array(out)


def bodies(m):
    """Every body of the assembled lamp: printed parts, fasteners, felt and LED puck."""
    out = dict(m.parts)
    out.update({f"hw:{k}": v for k, v in m.hardware.items()})
    out.update({f"x:{k}": v for k, v in m.extras.items()})
    return out


def _near(b1, b2, pad):
    return all(b1[2 * i] - pad <= b2[2 * i + 1] and b2[2 * i] - pad <= b1[2 * i + 1] for i in range(3))


def part_mesh(m, key):
    """The part's render mesh, subdivided so no edge is longer than MAX_EDGE (classification resolution)."""
    base = studio.to_mesh(m.parts[key])
    return base.subdivide_adaptive(max_edge_len=MAX_EDGE, max_tri_area=MAX_EDGE ** 2)


def _visible(m, key, mesh, occluders, normals):
    """Cells of `mesh` seen from outside: each cell centre is projected into depth-buffer renders of the
    assembly from DIRS directions, and is seen when it faces the camera and lies on the nearest surface."""
    cen = mesh.cell_centers().points
    lo, hi = studio.bbox(mesh)
    ctr = (lo + hi) / 2
    half = np.linalg.norm(hi - lo) / 2 * 1.02
    px = 2 * half / RES
    seen = np.zeros(mesh.n_cells, bool)
    pl = pv.Plotter(off_screen=True, window_size=[RES, RES], lighting="none")
    pl.ren_win.SetMultiSamples(0)
    pl.set_background("black")
    pl.add_mesh(mesh, color="white", lighting=False)
    for o in occluders:
        pl.add_mesh(o, color="white", lighting=False)
    pl.enable_parallel_projection()
    for d in _fibonacci(DIRS):
        up = np.array((0, 0, 1.0) if abs(d[2]) < 0.95 else (0, 1.0, 0))
        c = pl.camera
        pos = ctr + d * 2000
        c.focal_point = tuple(ctr)
        c.position = tuple(pos)
        c.up = tuple(up)
        c.parallel_scale = half
        pl.reset_camera_clipping_range()
        pl.screenshot(return_img=True)
        depth = -pl.get_image_depth(fill_value=np.inf)
        dop = -d
        upv = up - (up @ dop) * dop
        upv /= np.linalg.norm(upv)
        right = np.cross(dop, upv)
        rel = cen - ctr
        ix = np.round((rel @ right) / half * RES / 2 + RES / 2 - 0.5).astype(int)
        iy = np.round(RES / 2 - (rel @ upv) / half * RES / 2 - 0.5).astype(int)
        nd = normals @ d
        ok = (nd > 0.1) & (ix >= 0) & (ix < RES) & (iy >= 0) & (iy < RES)
        dist = (pos - cen) @ d
        tol = 0.15 + 1.5 * px * np.sqrt(np.clip(1 - nd ** 2, 0, 1)) / np.maximum(nd, 0.1)
        i = np.nonzero(ok)[0]
        seen[i] |= dist[i] <= depth[iy[i], ix[i]] + tol[i]
    pl.close()
    return seen


def classify(m, key, fr):
    """(mesh, classes) for one part; cached."""
    CACHE.mkdir(exist_ok=True)
    cf = CACHE / f"zones_{key}.pkl"
    if cf.exists():
        with open(cf, "rb") as f:
            return pickle.load(f)
    mesh = part_mesh(m, key)
    cells = mesh.cell_centers()
    nb = mesh.compute_normals(cell_normals=True, point_normals=False, split_vertices=False,
                              consistent_normals=False, auto_orient_normals=False)
    cell_n = nb.cell_data["Normals"]
    b = m.parts[key].bounding_box()
    box = (b.min.X, b.max.X, b.min.Y, b.max.Y, b.min.Z, b.max.Z)
    others = []
    occl = []
    for k, s in bodies(m).items():
        if k == key:
            continue
        ob = s.bounding_box()
        obox = (ob.min.X, ob.max.X, ob.min.Y, ob.max.Y, ob.min.Z, ob.max.Z)
        if _near(box, obox, 2.0):
            others.append(studio.to_mesh(s))
        occl.append(studio.to_mesh(s, tol=0.08, angle_deg=8))
    gap = np.full(mesh.n_cells, 99.0)
    if others:
        merged = pv.merge(others).clean()
        d = cells.compute_implicit_distance(merged)
        gap = np.abs(d.point_data["implicit_distance"])
    seen = _visible(m, key, mesh, occl, cell_n)
    contact = gap < fr.CLEAR_PAINTED - 0.01
    cls = np.where(contact, MASK, np.where(seen, PAINT, MASK))
    cls = _rules(key, cls, cells.points, cell_n, seen, contact, fr)
    cls = _smooth(mesh, cls)
    out = (mesh, cls)
    with open(cf, "wb") as f:
        pickle.dump(out, f)
    return out


def _rules(key, cls, p, n, seen, contact, fr):
    """The README's list where the geometry alone can't say (faro_resin.UNPAINTED)."""
    r = np.hypot(p[:, 0], p[:, 1])
    z = p[:, 2] - fr.LIFT
    hidden = ~seen & ~contact
    if key == "tower":
        # inside the cone wall (not the spider or columns): matte black, except the 7 mm fits at each end
        wall = r < np.array([fr.r_in(zz) for zz in z]) + 0.6
        inside = hidden & wall & (z > fr.Z_RED + 7.0) & (z < fr.Z_T1 - 7.0)
        cls = np.where(inside, BLACK, cls)
        ends = wall & ~seen & ((z <= fr.Z_RED + 7.0) | (z >= fr.Z_T1 - 7.0))
        cls = np.where(ends, MASK, cls)
    if key == "cap":
        # the inside is matte black; the spigot, lugs, rim underside and collar hole stay bare
        inside = hidden & (z > fr.Z_L1 + 0.5) & (r < fr.CAP_DOME_R - 1.0)
        cls = np.where(inside, BLACK, cls)
        rim_under = (n[:, 2] < -0.9) & (np.abs(z - fr.Z_L1) < 0.3)           # "the rim's underside": all of it
        cls = np.where(rim_under, MASK, cls)
    if key == "lantern_floor":
        top = (n[:, 2] > 0.95) & (z > fr.FLOOR_Z[1] - 0.05)
        cls = np.where(top, PAINT, MASK)
    if key == "base":
        cav = (r < fr.RB - fr.BASE_WALL + 0.05) & (z < fr.Z_CAV + 0.05)     # everything inside
        cls = np.where(cav, MASK, cls)
    if key == "nameplate":
        back = r < fr.RB - fr.NAMEPLATE_RECESS + 0.1                      # the back and the tab
        cls = np.where(back, MASK, cls)
        ro = fr.RB - fr.NAMEPLATE_RECESS + fr.NAMEPLATE_T
        letters = (r > ro - fr.NAMEPLATE_ETCH - 0.05) & (r < ro - 0.05) & seen       # etched lettering: black
        cls = np.where(letters, BLACK, cls)
    return cls


def _smooth(mesh, cls, passes=2):
    """Specks: a cell whose neighbours (sharing a point) are all of one other class joins them."""
    cells = mesh.faces.reshape(-1, 4)[:, 1:]
    npt = mesh.n_points
    for _ in range(passes):
        votes = np.zeros((npt, 3))
        for c in range(3):
            np.add.at(votes[:, c], cells[cls == c].ravel(), 1)
        nv = votes[cells].sum(axis=1)           # per cell: class votes of its points' cells
        own = nv[np.arange(len(cls)), cls]
        best = nv.argmax(axis=1)
        flip = (own <= 3) & (best != cls) & (nv[np.arange(len(cls)), best] >= 6)
        cls = np.where(flip, best, cls)
    return cls
