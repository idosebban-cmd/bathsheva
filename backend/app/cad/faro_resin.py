"""Faro resin reprint: the approved prototype's outside, rebuilt with keyed, screwed joints and no glue.

Source: the prototype on branch claude/rocket-speaker-3d-model-xav3pn (faro/lamp.py, faro/params.py), the
user's resin rules (Dec 2026) and the approved joint plan. The outside is the prototype's, except the
production knob (knurled, engraved emblem) and the etched nameplate, and the rows in DEPARTURES.

Joints (see JOINTS): J1 M5 tie rod clamps base, cream band, red band and tower; J2 one clear sleeve behind the
windows; J3 gallery screwed to the tower spider; J4 lantern floor twist-locked into the frame and screwed to
the gallery; J5 the prototype's cap bayonet; J6 finial screwed from inside the cap; J7 knob D-spigot pinned by
a screw; J8 nameplate tab pinned by a screw; J9 bottom plate screwed into the base bosses.

Coordinates: mm, Z up, the front faces -Y, built with the base underside at z = 0 and lifted by LIFT at the
end so the felt stands on the ground (as the prototype). This module never imports the database.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    Compound,
    Cylinder,
    Edge,
    Face,
    GeomType,
    Helix,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    RegularPolygon,
    Rot,
    Shape,
    SlotOverall,
    Sphere,
    Solid,
    Torus,
    Vector,
    Wire,
    extrude,
    fillet,
    revolve,
    sweep,
)

MIN = (Align.CENTER, Align.CENTER, Align.MIN)

# ---------------------------------------------------------------------------
# Prototype dimensions (faro/params.py at 300 mm)
# ---------------------------------------------------------------------------
RB, HB = 56.5, 27.0  # base radius and height
BASE_TOP_ROUND, BASE_BOTTOM_ROUND = 6.0, 1.5
BASE_WALL, BASE_TOP_WALL = 4.0, 3.5
Z_CAV = HB - BASE_TOP_WALL  # underside of the base top
PLATE_T, PLATE_REBATE, PLATE_CLEAR = 3.0, 2.0, 0.2
FELT_T, FELT_RECESS, FELT_INSET = 1.5, 0.7, 3.0
LIFT = FELT_T - FELT_RECESS  # the felt stands 0.8 proud: it is the foot
USBC_W, USBC_H, USBC_Z = 8.94 + 0.7, 3.26 + 0.7, 11.0

NAMEPLATE_Z = 14.0
NAMEPLATE_W, NAMEPLATE_H = 36.8, 11.3  # the plate (prototype 36.8 x 11.3, 1.2 thick, 0.6 proud)
NAMEPLATE_T, NAMEPLATE_RECESS = 1.2, 0.6
NAMEPLATE_SEAT_W, NAMEPLATE_SEAT_H = 37.5, 12.0  # recess (prototype 37 x 11.5): room for paint on the plate edge
NAMEPLATE_ETCH = 0.3  # etched lettering (production artwork); 0.3 deep so brushed paint doesn't fill it

CB_R, CB_H, CB_ROUND, CB_RING = 48.5, 6.0, 1.0, 8.0  # cream band
Z_CB0, Z_CB1 = HB, HB + CB_H
Z_RED, Z_T1 = 69.0, 197.0
R_T0, R_T1 = 46.0, 32.5  # tower cone outer radius at z = 33 and z = 197
WALL = 2.5
WINDOW_W, WINDOW_H = 11.7, 21.0
WINDOWS = [(113.0 + i * 13.0, i * 90.0) for i in range(5)]  # (centre z, angle from the front)

KNOB_D, KNOB_Z = 20.0, 52.0
KNOB_PROUD = 6.0  # knurled, engraved (production); plus the prototype's 1 mm heel into the band

RG = 45.0  # gallery
Z_G0, Z_G1 = Z_T1, Z_T1 + 9.7
GALLERY_ROUND = 1.0
RAIL_R = 44.0 - 0.8
RAIL_H, RAIL_POSTS, RAIL_POST_D, RAIL_BAR_D = 14.0, 16, 1.6, 1.6

RL = 27.5  # lantern
Z_L1 = 248.0
RING_H = 2.5
MULLIONS, MULLION_W, MULLION_DEPTH = 8, 2.2, 2.2
TOP_BAND_H, LIP_H = 6.0, 2.5
GROOVE_R = 26.3
LOCK_LUGS, LOCK_LUG_W, LOCK_TURN_DEG = 4, 6.0, -20.0
LOCK_LUG_H = 2.0  # prototype 2.6: lowered so the glass stop ring fits under the lugs
SPIGOT_WALL, FIT = 1.5, 0.2
R_LIP = RL - 3.0
Z_TB = Z_L1 - TOP_BAND_H
RING_BORE = RL - MULLION_DEPTH - 0.1 + FIT  # 25.4, the frame's bottom ring bore (prototype)
MULLION_IN = RL - MULLION_DEPTH  # 25.3

CAP_RIM_R, CAP_RIM_H = 35.5, 6.0
CAP_DOME_R, CAP_TOP_Z = 29.25, 281.0
CAP_BOSS_R, CAP_BOSS_H = 7.0, 4.5
FINIAL_R, Z_TOP = 7.0, 300.0
STEM_R = FINIAL_R * 0.45

# ---------------------------------------------------------------------------
# Resin joints
# ---------------------------------------------------------------------------
CLEAR = 0.2  # radial clearance, unpainted faces sliding into a socket
CLEAR_PAINTED = 0.35  # a painted face entering a socket (about 0.15 mm of brushed paint)
SLEEVE_CLEAR = 0.4  # sleeve in the tower, whose inside is painted black

ROD_D = 5.0
M5_AF, M5_NUT_H, NYLOC_H = 8.0, 4.0, 5.0
M5_WASHER = (5.3, 15.0, 1.2)  # DIN 9021 (id, od, t): spreads the load on the resin
M3_AF, M3_NUT_H = 5.5, 2.4
M25_AF, M25_NUT_H = 5.0, 2.0
M2_AF, M2_NUT_H = 4.0, 1.6

BAFFLE_Z = (66.5, 69.0)  # light baffle at the top of the red band
SPIGOT_UP = (69.0, 75.0)  # red band spigot into the tower foot; the sleeve stands on it
SPIDER_Z = (182.0, 188.5)  # tower spider: hub with the M5 nut pocket, three arms with columns
COLUMN_TOP = 196.5  # tower columns (gallery screws), kept below the tower rim (197)
COLUMN_R, COLUMN_ANGLES = 19.5, (0.0, 120.0, 240.0)
FLOOR_SCREW_ANGLES = (60.0, 180.0, 300.0)
GALLERY_BORE = 25.0
RECESS_R = RL + CLEAR_PAINTED  # gallery seat for the frame ring
RECESS_FLOOR = 202.7
LUG_BOTTOM = 197.2  # gallery lugs under the lantern floor
LUG_TOP = 203.2
FLOOR_Z = (203.7, Z_G1)  # lantern floor (its top is the prototype's puck ledge, flush with the gallery)
FLOOR_R = (17.0, RING_BORE - CLEAR)
FLOOR_LUGS = ((0.0, 6.0), (120.0, 4.0), (240.0, 4.0))  # (angle, width): the wide one keys it
FLOOR_TURN = 15.0
FLOOR_GROOVE = (204.0, 205.5, 26.6)  # z0, z1, outer radius
FLOOR_LUG_Z = (204.02, 205.2)
FLOOR_LUG_R = 26.4
FRAME_KEY_ANGLE = 90.0
GLASS = (23.8, 25.0, 206.8, 241.9)  # ri, ro, z0, z1 (prototype 24.0 / 25.2: room past the mullions)
STOP_RING = (23.6, 242.0, 242.8)  # glass stop inside the top band (ri, z0, z1)
NECK_FLOOR = 280.5  # cap: floor of the finial hole
SCREW_SEAT = 278.5  # cap: flat under the neck where the finial screw's head bears

PEG_R, PEG_D, PEG_KEY_D, PEG_L = 44.5, 4.0, 5.0, 3.0
PEG_ANGLES = (30.0, 150.0, 270.0)  # the one at 270 is the oversize key
BOSS_R, BOSS_D, BOSS_ANGLES = 40.0, 9.0, (45.0, 135.0, 225.0, 315.0)
WIRE_HOLE = (15.0, 180.0)  # fairy-light wire: radius and angle, in the base top and the baffle

SLEEVE_T = 1.5
FORMER_R, FORMER_BORE = 10.0, 4.5
FORMER_Z = (68.22, 180.0)
HELIX = dict(pitch=6.0, z0=82.0, z1=178.0, per_turn=8, slot_l=4.0, slot_w=1.6, slot_d=1.3)  # fairy-light clip slots
# (a row of short slots on the helix, each tilted to the helix angle: the string clips into them. A continuous swept
# groove was tried first; OpenCASCADE could not mesh its surface at the STL tolerance.)
PUCK = (22.5, 15.0)  # LED puck envelope: radius, height

ROD_BOTTOM = Z_CAV - M5_WASHER[2] - NYLOC_H - 2.0  # 2 mm of thread past the nyloc
ROD_TOP = SPIDER_Z[1] + M5_WASHER[2] + M5_NUT_H + 1.6
ROD_BELOW_FOOT = Z_RED - ROD_BOTTOM   # ruler check after step 2: rod showing below the tower's foot
ROD_UNDER_RIM = Z_T1 - ROD_TOP        # and its top end below the tower's rim
ROD_LENGTH = round(ROD_TOP - ROD_BOTTOM)

KEYS = dict(cream_down=90.0, tower_foot=180.0, gallery=90.0)


def _dir(angle_deg: float) -> Vector:
    """Unit vector in XY at an angle from the front (-Y), positive towards +X (as the prototype)."""
    a = math.radians(angle_deg)
    return Vector(math.sin(a), -math.cos(a), 0)


def _at(r: float, angle: float, z: float = 0.0) -> Pos:
    d = _dir(angle)
    return Pos(d.X * r, d.Y * r, z)


def _rot(angle: float) -> Rot:
    """Turns a feature built on the front (-Y) to `angle` (the same sense as _dir)."""
    return Rot(0, 0, angle)


def r_out(z: float) -> float:
    return R_T0 + (R_T1 - R_T0) * (z - Z_CB1) / (Z_T1 - Z_CB1)


def r_in(z: float) -> float:
    return r_out(z) - WALL


def _xz(r, z):
    return Vector(r, 0, z)


def _revolve(points) -> Shape:
    return revolve(Face(Wire.make_polygon([_xz(r, z) for r, z in points], close=True)), Axis.Z, 360)


def _one(shape) -> Shape:
    sols = shape.solids()
    return sols[0] if len(sols) == 1 else max(sols, key=lambda s: s.volume)


def _front_prism(face_on_xz, depth: float = 400.0) -> Shape:
    return extrude(Plane.XZ * face_on_xz, amount=depth)


def _safe_fillet(shape, edges, r):
    try:
        return fillet(edges, r)
    except Exception:
        return shape


def _ann(ro: float, ri: float, z0: float, h: float) -> Shape:
    return Pos(0, 0, z0) * (Cylinder(ro, h, align=MIN) - Cylinder(ri, h + 2, align=MIN).moved(Pos(0, 0, -1)))


def _cone_shell(za: float, zb: float, w: float = WALL) -> Shape:
    return _revolve([(r_out(za) - w, za), (r_out(za), za), (r_out(zb), zb), (r_out(zb) - w, zb)])


def _radial_box(angle: float, r0: float, r1: float, width: float, z0: float, z1: float) -> Shape:
    """A box from radius r0 to r1 along the direction `angle`, `width` across, z0..z1."""
    b = Pos(0, -(r0 + r1) / 2, (z0 + z1) / 2) * Box(width, r1 - r0, z1 - z0)
    return _rot(angle) * b


def _sector_box(half_deg: float, r: float, z0: float, h: float) -> Shape:
    a = math.radians(half_deg)
    pts = [(0, 0), (r * math.sin(-a), -r * math.cos(a)), (0, -r * 1.05), (r * math.sin(a), -r * math.cos(a))]
    return Pos(0, 0, z0) * extrude(Polygon(*pts, align=None), amount=h)


def _sector(a0: float, a1: float, r: float, z0: float, h: float) -> Shape:
    """A wedge from the axis between angles a0 and a1 (degrees, _dir sense), z0..z0+h."""
    n = max(2, int(abs(a1 - a0) / 2) + 1)
    pts = [(0.0, 0.0)] + [((r * 1.1) * _dir(a0 + (a1 - a0) * i / n).X, (r * 1.1) * _dir(a0 + (a1 - a0) * i / n).Y)
                          for i in range(n + 1)]
    return Pos(0, 0, z0) * extrude(Polygon(*pts, align=None), amount=h)


def _nut_slot(af: float, t: float, z0: float, length: float) -> Shape:
    """A captive-nut slot at the origin opening along +X: the nut slides in flats-first, and the screw on the
    Z axis pulls it against the slot's top or bottom face. length: from the axis to past the outside."""
    rc = af / math.sqrt(3)
    return Pos(-(rc + 0.15), 0, z0) * Box(length + rc + 0.15, af + 0.2, t + 0.2, align=(Align.MIN, Align.CENTER, Align.MIN))


def _nut(af: float, t: float, d: float, z0: float) -> Shape:
    """A hex nut envelope on the Z axis, flats facing +-Y (matching _nut_slot), z0..z0+t."""
    hexa = Pos(0, 0, z0) * extrude(RegularPolygon(af / math.sqrt(3), 6), amount=t)
    return hexa - Pos(0, 0, z0 - 1) * Cylinder(d / 2 + 0.05, t + 2, align=MIN)


def _countersink(d_head: float, d_hole: float, z_top: float) -> Shape:
    """A 90 degree countersink with its wide end at z_top, pointing down."""
    k = (d_head - d_hole) / 2
    # one cone through the head diameter at z_top (no kink on the face it is cut into: a kink there left
    # 0.2 mm-tolerant edges that the mesher can't follow)
    return _revolve([(0, z_top + 1.0), (d_head / 2 + 1.0, z_top + 1.0), (d_hole / 2, z_top - k), (0, z_top - k)])


def _cs_screw(d: float, length: float, d_head: float, z_top: float, down: bool = True) -> Shape:
    """Countersunk screw envelope (overall length `length`), head flush at z_top, pointing down (or up)."""
    k = (d_head - d) / 2
    shank_d = d - 0.1
    prof = [(0, 0), (d_head / 2 - 0.05, 0), (shank_d / 2, k - 0.05), (shank_d / 2, length), (0, length)]
    s = _revolve([(r, -z) for r, z in prof])
    return Pos(0, 0, z_top) * s if down else Pos(0, 0, z_top) * Rot(180, 0, 0) * s


def _shcs(d: float, length: float, d_head: float, k: float, z_head: float, down: bool) -> Shape:
    """Socket-head cap screw envelope: head from z_head (its bearing face) outwards, shank `length` the other way."""
    head = Cylinder(d_head / 2, k, align=MIN)
    shank = Pos(0, 0, -length) * Cylinder(d / 2 - 0.05, length, align=MIN)
    s = head + shank
    return Pos(0, 0, z_head) * s if down else Pos(0, 0, z_head) * Rot(180, 0, 0) * s


@dataclass
class ResinModel:
    parts: dict[str, Shape]  # printed parts, assembled position
    hardware: dict[str, Shape]  # bought fasteners etc. (envelopes), assembled position
    extras: dict[str, Shape]  # placeholders: LED puck, fairy-light path
    info: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Parts
# ---------------------------------------------------------------------------


def _base() -> tuple[Shape, Shape, dict[str, Shape]]:
    hw: dict[str, Shape] = {}
    base = Cylinder(RB, HB, align=MIN)
    base = _safe_fillet(base, base.edges().filter_by(GeomType.CIRCLE).sort_by(Axis.Z)[-1:], BASE_TOP_ROUND)
    base = _safe_fillet(base, base.edges().filter_by(GeomType.CIRCLE).sort_by(Axis.Z)[:1], BASE_BOTTOM_ROUND)
    r_reb, r_cav = RB - PLATE_REBATE, RB - BASE_WALL
    base = base - Pos(0, 0, -1) * Cylinder(r_reb, PLATE_T + 1, align=MIN)
    base = base - Pos(0, 0, PLATE_T - 0.01) * Cylinder(r_cav, Z_CAV - PLATE_T + 0.01, align=MIN)
    # plate bosses: M3 nut slots open towards the middle; ballast washers slide over them
    for a in BOSS_ANGLES:
        col = _at(BOSS_R, a, PLATE_T) * Cylinder(BOSS_D / 2, Z_CAV - PLATE_T + 0.5, align=MIN)
        base = base + col
    for a in BOSS_ANGLES:
        p = _at(BOSS_R, a)
        base = base - p * Pos(0, 0, PLATE_T - 0.5) * Cylinder(3.4 / 2, 8.5, align=MIN)
        base = base - p * Rot(0, 0, a + 90) * _nut_slot(M3_AF, M3_NUT_H, 4.5, BOSS_D / 2 + 2)  # opens inwards
        hw[f"plate_nut_{int(a)}"] = p * Rot(0, 0, a + 90) * _nut(M3_AF, M3_NUT_H, 3.0, 4.6)
    # nameplate column (front), tab slot and screw
    col = Pos(0, -48.5, PLATE_T) * Box(16, 10, Z_CAV - PLATE_T + 0.5, align=MIN) & Cylinder(r_cav + 0.5, HB, align=MIN)
    base = base + col
    # nameplate recess and the slot for its tab
    shell = lambda r0, r1: Cylinder(r1, HB, align=MIN) - Cylinder(r0, HB + 1, align=MIN)
    seat = RectangleRounded(NAMEPLATE_SEAT_W, NAMEPLATE_SEAT_H, 1.35)
    base = base - (shell(RB - NAMEPLATE_RECESS, RB + 2) & Pos(0, 0, NAMEPLATE_Z) * _front_prism(seat))
    base = base - Pos(0, -(RB + 45.8) / 2 - 0.5, NAMEPLATE_Z) * Box(10.4, RB - 45.8 + 1, 5.4)
    sx, sy = 0.0, -48.5
    base = base - Pos(sx, sy, PLATE_T - 0.01) * Cylinder(6.2 / 2, 3.2, align=MIN)  # counterbore (head from below)
    base = base - Pos(sx, sy, PLATE_T) * Cylinder(3.4 / 2, 19.5, align=MIN)
    base = base - Pos(sx, sy, 0) * _nut_slot(M3_AF, M3_NUT_H, 18.5, 9.0)
    hw["nameplate_nut"] = Pos(sx, sy, 0) * _nut(M3_AF, M3_NUT_H, 3.0, 18.6)
    hw["nameplate_screw"] = Pos(sx, sy, 0) * _shcs(3.0, 16.0, 5.5, 3.0, PLATE_T + 3.1, down=False)
    # holes in the top: tie rod, fairy-light wire, cream band pegs
    base = base - Pos(0, 0, Z_CAV - 1) * Cylinder(7.0 / 2, BASE_TOP_WALL + 2, align=MIN)
    base = base - _at(*WIRE_HOLE, Z_CAV - 1) * Cylinder(8.0 / 2, BASE_TOP_WALL + 2, align=MIN)
    for a in PEG_ANGLES:
        d = (PEG_KEY_D if a == PEG_ANGLES[-1] else PEG_D) + 2 * CLEAR
        base = base - _at(PEG_R, a, Z_CAV - 1) * Cylinder(d / 2, BASE_TOP_WALL + 2, align=MIN)
    # USB-C-shaped port on the rear: the fairy lights' lead comes out here
    base = base - Pos(0, 0, USBC_Z) * extrude(Plane.XZ * SlotOverall(USBC_W, USBC_H), amount=-RB - 5)

    # bottom plate: flush in the rebate, felt recess underneath, 4 countersunk M3 screws into the bosses
    rp = r_reb - PLATE_CLEAR
    plate = Cylinder(rp, PLATE_T, align=MIN)
    r_felt = rp - FELT_INSET
    plate = plate - Pos(0, 0, -1) * Cylinder(r_felt + 0.3, FELT_RECESS + 1, align=MIN)
    for a in BOSS_ANGLES:
        p = _at(BOSS_R, a)
        plate = plate - p * Pos(0, 0, -1) * Cylinder(3.4 / 2, PLATE_T + 2, align=MIN)
        plate = plate - p * Rot(180, 0, 0) * _countersink(6.3, 3.4, -FELT_RECESS)
        hw[f"plate_screw_{int(a)}"] = p * _cs_screw(3.0, 8.0, 6.0, FELT_RECESS, down=False)
    return _one(base), _one(plate), hw


def _nameplate() -> tuple[Shape, Shape]:
    """Curved plate in the base recess, etched lettering (production artwork), tab through the wall."""
    from app.cad import faro
    from app.factory import nameplate as art

    ri, ro = RB - NAMEPLATE_RECESS + 0.02, RB - NAMEPLATE_RECESS + NAMEPLATE_T
    half = math.degrees(NAMEPLATE_W / 2 / RB) + 3
    outline = Pos(0, 0, NAMEPLATE_Z) * _front_prism(RectangleRounded(NAMEPLATE_W, NAMEPLATE_H, 1.1))
    plate = _one(faro._arc_shell(ri, ro, 0, HB, -90 - half, -90 + half) & outline)
    etch_shell = faro._arc_shell(ro - NAMEPLATE_ETCH, ro + 0.5, 0, HB, -90 - half, -90 + half)
    letters = []
    for face in art.shapes()[1].faces():
        letters += (etch_shell & (Pos(0, 0, NAMEPLATE_Z) * _front_prism(face))).solids()
    for sol in letters:
        plate = plate - sol
    tab = Pos(0, -(ri + 46.0) / 2 - 0.05, NAMEPLATE_Z) * Box(10.0, ri - 46.0 + 0.1, 5.0)
    tab = tab - Pos(0, -48.5, 0) * Cylinder(3.4 / 2, 60, align=MIN)
    return _one(plate + tab), Compound(letters)


def _cream_band() -> Shape:
    band = Pos(0, 0, Z_CB0) * Cylinder(CB_R, CB_H, align=MIN)
    band = _safe_fillet(band, band.edges().filter_by(GeomType.CIRCLE).sort_by(Axis.Z)[-1:], CB_ROUND)
    band = band - Pos(0, 0, Z_CB0 - 1) * Cylinder(CB_R - CB_RING, CB_H + 2, align=MIN)
    band = band - _radial_box(KEYS["cream_down"], CB_R - CB_RING - 0.5, 41.4, 3.4, Z_CB0 - 1, Z_CB1 + 1)
    for a in PEG_ANGLES:
        d = PEG_KEY_D if a == PEG_ANGLES[-1] else PEG_D
        band = band + _at(PEG_R, a, Z_CB0 - PEG_L) * Cylinder(d / 2, PEG_L + 0.5, align=MIN)
    return _one(band)


def _red_band() -> tuple[Shape, dict[str, Shape]]:
    hw: dict[str, Shape] = {}
    red = _cone_shell(Z_CB1, Z_RED)
    r_bore = CB_R - CB_RING  # 40.5, the cream band bore
    # down-spigot into the cream band, with its key tab, on an inner flange
    red = red + _revolve([(r_bore - 1.7, Z_CB1), (r_in(Z_CB1) + 0.5, Z_CB1), (r_in(Z_CB1 + 2.5) + 0.5, Z_CB1 + 2.5),
                          (r_bore - 1.7, Z_CB1 + 2.5)])
    red = red + _ann(r_bore - CLEAR, r_bore - 1.7, Z_CB0 + 0.6, CB_H - 0.6 + 0.01)
    red = red + _radial_box(KEYS["cream_down"], r_bore - CLEAR - 0.3, 41.2, 3.0, Z_CB0 + 0.6, Z_CB1 + 0.01)
    # light baffle across the top, with the up-spigot (and its key) the tower sits on
    z0, z1 = BAFFLE_Z
    red = red + Pos(0, 0, z0) * Cylinder(r_in(z0) + 0.4, z1 - z0, align=MIN)
    su0, su1 = SPIGOT_UP
    red = red + _revolve([(38.5, su0 - 0.01), (r_in(su0) - CLEAR, su0), (r_in(su1) - CLEAR, su1), (38.5, su1)])
    red = red + _radial_box(KEYS["tower_foot"], 39.0, 41.3, 3.0, su0, su1 - 0.5)
    red = red - Pos(0, 0, z0 - 1) * Cylinder(7.0 / 2, 5, align=MIN)  # tie rod
    red = red - _at(*WIRE_HOLE, z0 - 1) * Cylinder(6.5 / 2, 5, align=MIN)  # fairy-light wire
    red = red - _at(34.0, 0.0, z0 - 1) * Cylinder(7.0 / 2, 5, align=MIN)  # screwdriver to the knob screw
    red = red - Pos(0, 0, z1 - 0.8) * Cylinder(FORMER_R + 0.3, 2, align=MIN)  # seat for the light former
    # knob: seat pocket, D-hole through the wall, boss with the cross screw and its nut
    y_seat = -(r_out(KNOB_Z) - 1.0)
    boss = Pos(0, -37.75, 40.0) * Box(12, 16.5, 20.0, align=MIN)
    boss = boss & _revolve([(0, 30), (r_out(30) - 1.0, 30), (r_out(70) - 1.0, 70), (0, 70)])
    red = red + boss
    red = red - Pos(0, y_seat, KNOB_Z) * Rot(90, 0, 0) * Cylinder(KNOB_D / 2 + CLEAR_PAINTED, 20, align=MIN)
    red = red - Pos(0, y_seat - 0.5, KNOB_Z) * Rot(-90, 0, 0) * extrude(_d_profile(7.0 + 2 * CLEAR, 2.8 + CLEAR), 15.5)
    ks = (0.0, -34.0)
    red = red - Pos(*ks, 57.0) * Cylinder(6.2 / 2, 4, align=MIN)
    red = red - Pos(*ks, 39.0) * Cylinder(3.4 / 2, 19, align=MIN)
    red = red - Pos(*ks, 0) * _nut_slot(M3_AF, M3_NUT_H, 43.5, 8.0)
    hw["knob_nut"] = Pos(*ks, 0) * _nut(M3_AF, M3_NUT_H, 3.0, 43.6)
    hw["knob_screw"] = Pos(*ks, 0) * _shcs(3.0, 16.0, 5.5, 3.0, 57.0, down=True)
    return _one(red), hw


def _d_profile(d: float, flat: float):
    """A D shape in the XY plane: a circle of diameter d with the part above y = flat cut off."""
    return Circle(d / 2) - Pos(0, flat + 5) * Rectangle(d + 2, 10)


def _knob() -> tuple[Shape, Shape]:
    """The production knob (knurled, emblem engraved 0.2 mm), 1 mm heel into the band and the D-spigot."""
    from app.cad import faro
    from app.factory import logo as art

    rk, L = KNOB_D / 2, KNOB_PROUD + 1.0
    knob = Rot(90, 0, 0) * Cylinder(rk, L, align=MIN)  # back at y = 0, front at y = -L
    knob = fillet(knob.edges().filter_by(GeomType.CIRCLE).sort_by(Axis.Y)[:1], art.EDGE_FILLET)
    n = faro.knurl_teeth(KNOB_D)
    pts = [((rk if i % 2 == 0 else rk - faro.KNURL_DEPTH) * math.cos(math.pi * i / n),
            (rk if i % 2 == 0 else rk - faro.KNURL_DEPTH) * math.sin(math.pi * i / n)) for i in range(2 * n)]
    knob = _one(knob & (Rot(90, 0, 0) * extrude(Polygon(*pts, align=None), amount=L)))
    cutter = Pos(0, -L + art.ENGRAVE_DEPTH, 0) * faro._front_prism(art.grooves(art.logo_radius(KNOB_D)),
                                                                  depth=art.ENGRAVE_DEPTH + 1.0)
    floor = knob & cutter
    knob = knob - cutter
    # D-spigot: flat underneath, so the emblem can only sit upright; cross-hole for the screw
    spigot = Rot(-90, 0, 0) * extrude(_d_profile(7.0, 2.8), 12.44)
    spigot = spigot - Pos(0, 9.44, -10) * Cylinder(3.4 / 2, 20, align=MIN)
    knob = _one(knob + spigot)
    y_back = -(r_out(KNOB_Z) - 1.0) - 0.02  # seated on the pocket floor
    return Pos(0, y_back, KNOB_Z) * knob, Pos(0, y_back, KNOB_Z) * Compound(floor.solids())


def _tower() -> tuple[Shape, dict[str, Shape]]:
    hw: dict[str, Shape] = {}
    tower = _cone_shell(Z_RED, Z_T1)

    def arch(wd, ht):
        rr = wd / 2
        rect = Pos(0, -(ht / 2) + (ht - rr) / 2) * Rectangle(wd, ht - rr)
        top = Pos(0, ht / 2 - rr) * Circle(rr)
        return rect + top

    for zw, ang in WINDOWS:
        tower = tower - _rot(ang) * Pos(0, 0, zw) * _front_prism(arch(WINDOW_W, WINDOW_H), depth=200)
    # key notches: foot (red band spigot) and top (gallery spigot)
    tower = tower - _radial_box(KEYS["tower_foot"], 39.5, 41.5, 3.4, Z_RED - 0.1, SPIGOT_UP[1] + 0.5)
    tower = tower - _radial_box(KEYS["gallery"], 29.0, 31.0, 3.4, 190.5, Z_T1 + 0.1)
    # spider: hub with the pocket for the tie rod's lower nut, three arms, columns for the gallery screws
    s0, s1 = SPIDER_Z
    inner = _revolve([(0, s0 - 1), (r_in(s0 - 1) + 1.0, s0 - 1), (r_in(s1 + 1) + 1.0, s1 + 1), (0, s1 + 1)])
    spider = Pos(0, 0, s0) * Cylinder(10.0, s1 - s0, align=MIN)
    for a in COLUMN_ANGLES:
        spider = spider + (_radial_box(a, 0, 40, 10.0, s0, s1) & inner)
        spider = spider + _at(COLUMN_R, a, s0) * Cylinder(4.5, COLUMN_TOP - s0, align=MIN)
    tower = tower + spider
    tower = tower - Pos(0, 0, s0 - 1) * Cylinder(5.5 / 2, s1 - s0 + 2, align=MIN)
    tower = tower - Pos(0, 0, s0 - 0.01) * extrude(RegularPolygon((M5_AF + 0.1) / math.sqrt(3), 6), amount=M5_NUT_H + 0.2)
    hw["rod_nut_lower"] = _nut(M5_AF, M5_NUT_H, ROD_D, s0 + 0.1)
    for a in COLUMN_ANGLES:
        p = _at(COLUMN_R, a)
        tower = tower - p * Pos(0, 0, s0 - 1) * Cylinder(3.4 / 2, COLUMN_TOP - s0 + 2, align=MIN)
        tower = tower - p * Pos(0, 0, COLUMN_TOP) * _countersink(5.0, 3.4, 0.0)  # lead-in
        tower = tower - p * Rot(0, 0, a) * _nut_slot(M3_AF, M3_NUT_H, 192.5, 6.0)  # opens sideways
        hw[f"column_nut_{int(a)}"] = p * Rot(0, 0, a) * _nut(M3_AF, M3_NUT_H, 3.0, 192.6)
    return _one(tower), hw


def _sleeve() -> Shape:
    z0, z1 = SPIGOT_UP[1] + 0.05, SPIDER_Z[0] - 0.5
    ro = lambda z: r_in(z) - SLEEVE_CLEAR
    return _revolve([(ro(z0) - SLEEVE_T, z0), (ro(z0), z0), (ro(z1), z1), (ro(z1) - SLEEVE_T, z1)])


def _former() -> tuple[Shape, list[Vector]]:
    """Clear light former standing on the baffle: the fairy lights wind up a helical row of clip slots round the rod."""
    z0, z1 = FORMER_Z
    f = Pos(0, 0, z0) * (Cylinder(FORMER_R, z1 - z0, align=MIN) - Pos(0, 0, -1) * Cylinder(FORMER_BORE, z1 - z0 + 2, align=MIN))
    f = f - _revolve([(0, z1 - 3.0), (FORMER_BORE, z1 - 3.0), (7.5, z1 + 0.01), (0, z1 + 0.01)])  # lead-in for the rod
    h = HELIX
    path = Helix(pitch=h["pitch"], height=h["z1"] - h["z0"], radius=FORMER_R, center=(0, 0, h["z0"]))
    turns = (h["z1"] - h["z0"]) / h["pitch"]
    n = int(round(turns * h["per_turn"]))
    tilt = math.degrees(math.atan2(h["pitch"], 2 * math.pi * FORMER_R))
    slot = Box(h["slot_d"] * 2, h["slot_l"], h["slot_w"])  # centred on the surface: half of it cuts in
    slots = []
    for i in range(n + 1):
        t = i / n
        q = path @ t
        a_deg = math.degrees(math.atan2(q.Y, q.X))
        slots.append(Pos(0, 0, q.Z) * Rot(0, 0, a_deg) * Pos(FORMER_R, 0, 0) * Rot(tilt, 0, 0) * slot)
    f = f - Compound(slots)
    if len(f.faces()) < 4 * n:
        raise RuntimeError("the light former's clip slots were not cut")
    end = path @ 1
    f = f - Rot(0, 0, math.degrees(math.atan2(end.Y, end.X))) * Pos(0, 0, end.Z) * Rot(0, 90, 0) * \
        Cylinder(1.2, FORMER_R + 1, align=MIN)  # hole to tuck the end of the string into
    leds = [path @ (i / 40) for i in range(41)]
    return _one(f), leds


def _gallery() -> tuple[Shape, dict[str, Shape]]:
    hw: dict[str, Shape] = {}
    gal = Pos(0, 0, Z_G0) * Cylinder(RG, Z_G1 - Z_G0, align=MIN)
    gal = _safe_fillet(gal, gal.edges().filter_by(GeomType.CIRCLE), GALLERY_ROUND)
    gal = gal - Pos(0, 0, Z_G0 - 1) * Cylinder(GALLERY_BORE, Z_G1 - Z_G0 + 2, align=MIN)
    gal = gal - Pos(0, 0, RECESS_FLOOR) * Cylinder(RECESS_R, Z_G1 - RECESS_FLOOR + 1, align=MIN)
    # spigot into the tower top, with its key
    gal = gal + _ann(r_in(Z_G0) - CLEAR, 27.5, 191.0, Z_G0 - 191.0 + 0.01)  # straight: the tower narrows upwards
    gal = gal + _radial_box(KEYS["gallery"], 29.0, 30.8, 3.0, 191.0, Z_G0 + 0.01)
    # lugs: three screwed down to the tower columns, three hold the nuts for the lantern floor screws
    for a in COLUMN_ANGLES + FLOOR_SCREW_ANGLES:
        gal = gal + (_radial_box(a, COLUMN_R - 4.0, GALLERY_BORE + 0.5, 8.0, LUG_BOTTOM, LUG_TOP)
                     + _at(COLUMN_R, a, LUG_BOTTOM) * Cylinder(4.0, LUG_TOP - LUG_BOTTOM, align=MIN))
    for a in COLUMN_ANGLES:
        p = _at(COLUMN_R, a)
        gal = gal - p * Pos(0, 0, LUG_BOTTOM - 1) * Cylinder(3.4 / 2, 10, align=MIN)
        gal = gal - p * _countersink(6.3, 3.4, LUG_TOP)
        hw[f"gallery_screw_{int(a)}"] = p * _cs_screw(3.0, 12.0, 6.0, LUG_TOP)
    for a in FLOOR_SCREW_ANGLES:
        p = _at(COLUMN_R, a)
        gal = gal - p * Pos(0, 0, LUG_BOTTOM - 1) * Cylinder(2.9 / 2, 10, align=MIN)
        gal = gal - p * Pos(0, 0, LUG_TOP - 0.5) * _countersink(4.0, 2.9, 0.51)  # lead-in
        gal = gal - p * Rot(0, 0, a) * _nut_slot(M25_AF, M25_NUT_H, 199.5, 6.0)
        hw[f"floor_nut_{int(a)}"] = p * Rot(0, 0, a) * _nut(M25_AF, M25_NUT_H, 2.5, 199.6)
    # the lugs stop at the bore; the frame's ring seat and its key tooth
    gal = gal - _ann(RECESS_R, GALLERY_BORE + 0.2, RECESS_FLOOR, 10)
    gal = gal + _radial_box(FRAME_KEY_ANGLE, 25.6, 27.3, 3.0, RECESS_FLOOR - 0.01, RECESS_FLOOR + 1.1)
    # railing (prototype)
    rr = RAIL_R
    for k in range(RAIL_POSTS):
        d = _dir(k * 360 / RAIL_POSTS + 180 / RAIL_POSTS)
        gal = gal + Pos(d.X * rr, d.Y * rr, Z_G1 - 0.5) * Cylinder(RAIL_POST_D / 2, RAIL_H + 0.5, align=MIN)
    for zr in (Z_G1 + RAIL_H - RAIL_BAR_D / 2, Z_G1 + RAIL_H * 0.5):
        gal = gal + Pos(0, 0, zr) * Torus(rr, RAIL_BAR_D / 2)
    return _one(gal), hw


def _floor_lugs(turn: float) -> Shape:
    out = None
    z0, z1 = FLOOR_LUG_Z
    for a, w in FLOOR_LUGS:
        lug = _radial_box(a + turn, FLOOR_R[1] - 0.3, FLOOR_LUG_R, w, z0, z1)
        out = lug if out is None else out + lug
    return out


def _lantern_floor(turn: float = 0.0) -> tuple[Shape, dict[str, Shape]]:
    hw: dict[str, Shape] = {}
    z0, z1 = FLOOR_Z
    fl = _ann(FLOOR_R[1], FLOOR_R[0], z0, z1 - z0) + _floor_lugs(0.0)
    for a in FLOOR_SCREW_ANGLES:
        p = _at(COLUMN_R, a)
        fl = fl - p * Pos(0, 0, z0 - 1) * Cylinder(2.9 / 2, 6, align=MIN)
        fl = fl - p * _countersink(5.0, 2.9, z1)
        hw[f"floor_screw_{int(a)}"] = p * _cs_screw(2.5, 10.0, 4.7, z1)
    return Rot(0, 0, turn) * _one(fl), hw


def _frame() -> Shape:
    rl, z_l0, tb, lip = RL, Z_G1, TOP_BAND_H, LIP_H
    frame = _ann(rl, RING_BORE, RECESS_FLOOR + 0.02, z_l0 + RING_H - RECESS_FLOOR - 0.02)  # ring + hidden extension
    frame = frame + _ann(rl, GROOVE_R, Z_TB, tb)
    frame = frame + _ann(GROOVE_R + 0.01, R_LIP, Z_L1 - lip, lip)
    ri, zs0, zs1 = STOP_RING
    frame = frame + _ann(GROOVE_R + 0.05, ri, zs0, zs1 - zs0)
    lug_half = math.degrees(LOCK_LUG_W / 2 / R_LIP)
    slot_w = LOCK_LUG_W + 2 * FIT
    for k in range(LOCK_LUGS):
        a0 = k * 360 / LOCK_LUGS
        half = math.degrees(slot_w / 2 / R_LIP)
        seg = _ann(GROOVE_R, R_LIP - 0.5, Z_L1 - lip - 0.5, lip + 1.0)
        frame = frame - (seg & Rot(0, 0, a0) * _sector_box(half, GROOVE_R + 5, Z_L1 - lip - 1, lip + 2))
        a_stop = a0 + LOCK_TURN_DEG - (lug_half + math.degrees(1.0 / R_LIP))
        frame = frame + Rot(0, 0, a_stop) * Pos(0, -(GROOVE_R + R_LIP) / 2, Z_TB) * Box(
            1.5, GROOVE_R - R_LIP + 0.2, tb - lip + 0.2, align=MIN)
    for k in range(MULLIONS):
        ang = (k + 0.5) * 360 / MULLIONS
        frame = frame + Rot(0, 0, ang) * Pos(0, -(rl - MULLION_DEPTH / 2), z_l0) * Box(
            MULLION_W, MULLION_DEPTH, Z_TB - z_l0 + 0.5, align=MIN)
    # floor twist-lock: entry slots up from the bottom, groove round to a stop; key notch for the gallery tooth
    g0, g1, gr = FLOOR_GROOVE
    for a, w in FLOOR_LUGS:
        half = math.degrees((w / 2 + 0.2) / FLOOR_LUG_R)
        ring = _ann(gr, RING_BORE - 0.5, RECESS_FLOOR - 1, 10)
        frame = frame - (ring & _sector(a - FLOOR_TURN - half, a - FLOOR_TURN + half, gr, RECESS_FLOOR - 1, g1 - RECESS_FLOOR + 1))
        frame = frame - (ring & _sector(a - FLOOR_TURN - half, a + half, gr, g0, g1 - g0))
    frame = frame - _radial_box(FRAME_KEY_ANGLE, 25.2, 27.7, 3.4, RECESS_FLOOR - 0.1, RECESS_FLOOR + 1.3)
    return _one(frame)


def _glass() -> Shape:
    ri, ro, z0, z1 = GLASS
    return _ann(ro, ri, z0, z1 - z0)


def _cap_lugs(turn: float) -> Shape:
    r_sp = R_LIP - FIT
    z_sp0 = Z_L1 - LIP_H - FIT - LOCK_LUG_H
    out = None
    for k in range(LOCK_LUGS):
        lg = Rot(0, 0, k * 360 / LOCK_LUGS + turn) * Pos(0, -(r_sp - 0.2), z_sp0) * Box(
            LOCK_LUG_W, GROOVE_R - FIT - (r_sp - 0.2), LOCK_LUG_H, align=(Align.CENTER, Align.MAX, Align.MIN))
        out = lg if out is None else out + lg
    return out


def _cap(turn: float = LOCK_TURN_DEG) -> tuple[Shape, Shape, dict[str, Shape]]:
    hw: dict[str, Shape] = {}
    rim = Pos(0, 0, Z_L1) * Cylinder(CAP_RIM_R, CAP_RIM_H, align=MIN)
    rim = _safe_fillet(rim, rim.edges().filter_by(GeomType.CIRCLE), min(2.0, CAP_RIM_H / 2 - 0.1))
    z_d0, z_d1 = Z_L1 + CAP_RIM_H - 0.5, CAP_TOP_Z
    curve = Edge.make_spline([_xz(CAP_DOME_R, z_d0), _xz(0, z_d1)], tangents=[Vector(0, 0, 1), Vector(-1, 0, 0)])
    dome = revolve(Face(Wire([Edge.make_line(_xz(0, z_d0), _xz(CAP_DOME_R, z_d0)), curve,
                              Edge.make_line(_xz(0, z_d1), _xz(0, z_d0))])), Axis.Z, 360)
    rbo = CAP_BOSS_R
    boss = _revolve([(0, z_d1 - 2.0), (rbo, z_d1 - 2.0), (rbo, z_d1 - 0.5), (rbo * 0.6, z_d1 + CAP_BOSS_H),
                     (0, z_d1 + CAP_BOSS_H)])
    r_sp = R_LIP - FIT
    z_sp0 = Z_L1 - LIP_H - FIT - LOCK_LUG_H
    spigot = _ann(r_sp, r_sp - SPIGOT_WALL, z_sp0, Z_L1 - z_sp0 + 0.5)
    cap = rim + dome + boss + spigot + _cap_lugs(turn)
    # hollow: the finial screw goes in from underneath; the inside is painted black
    ri_d = CAP_DOME_R - 2.5
    inner_curve = Edge.make_spline([_xz(ri_d, z_d0), _xz(0, SCREW_SEAT - 1.0)], tangents=[Vector(0, 0, 1), Vector(-1, 0, 0)])
    hollow = revolve(Face(Wire([Edge.make_line(_xz(0, z_d0), _xz(ri_d, z_d0)), inner_curve,
                                Edge.make_line(_xz(0, SCREW_SEAT - 1.0), _xz(0, z_d0))])), Axis.Z, 360)
    hollow = hollow + Pos(0, 0, z_sp0 - 1) * Cylinder(r_sp - SPIGOT_WALL, z_d0 - z_sp0 + 1.01, align=MIN)
    hollow = hollow + Pos(0, 0, SCREW_SEAT - 3) * Cylinder(3.0, 3.0, align=MIN)
    cap = cap - hollow
    z_collar = z_d1 + CAP_BOSS_H
    cap = cap - Pos(0, 0, NECK_FLOOR) * Cylinder(STEM_R + CLEAR, z_collar - NECK_FLOOR + 1, align=MIN)
    cap = cap - Pos(0, 0, SCREW_SEAT - 1) * Cylinder(2.4 / 2, NECK_FLOOR - SCREW_SEAT + 2, align=MIN)
    # finial: ball and stem; the stem bottoms on the hole floor, M2 nut captive in its side
    finial = Pos(0, 0, Z_TOP - FINIAL_R) * Sphere(FINIAL_R) + Pos(0, 0, NECK_FLOOR + 0.02) * Cylinder(
        STEM_R, Z_TOP - FINIAL_R - NECK_FLOOR, align=MIN)
    finial = finial - Pos(0, 0, NECK_FLOOR - 1) * Cylinder(2.4 / 2, 5.5, align=MIN)
    finial = finial - _nut_slot(M2_AF, M2_NUT_H, 281.5, STEM_R + 1)
    hw["finial_nut"] = _nut(M2_AF, M2_NUT_H, 2.0, 281.6)
    hw["finial_screw"] = _shcs(2.0, 6.0, 3.8, 2.0, SCREW_SEAT, down=False)
    return _one(cap), _one(finial), hw


def _rod_hardware() -> dict[str, Shape]:
    wi, wo, wt = M5_WASHER
    s1 = SPIDER_Z[1]
    washer = lambda z0: _ann(wo / 2, wi / 2, z0, wt)
    return {
        "tie_rod": Pos(0, 0, ROD_BOTTOM) * Cylinder(ROD_D / 2 - 0.05, ROD_TOP - ROD_BOTTOM, align=MIN),
        "rod_washer_top": washer(s1),
        "rod_nut_top": _nut(M5_AF, M5_NUT_H, ROD_D, s1 + wt),
        "rod_washer_bottom": washer(Z_CAV - wt),
        "rod_nyloc": _nut(M5_AF, NYLOC_H, ROD_D, Z_CAV - wt - NYLOC_H),
    }


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def build() -> ResinModel:
    parts: dict[str, Shape] = {}
    hw: dict[str, Shape] = {}
    parts["base"], parts["base_plate"], h = _base()
    hw.update(h)
    parts["nameplate"], letters = _nameplate()
    parts["band_cream"] = _cream_band()
    parts["band_red"], h = _red_band()
    hw.update(h)
    parts["knob"], _ = _knob()
    parts["tower"], h = _tower()
    hw.update(h)
    parts["sleeve"] = _sleeve()
    parts["light_former"], leds = _former()
    parts["gallery"], h = _gallery()
    hw.update(h)
    parts["lantern_floor"], h = _lantern_floor()
    hw.update(h)
    parts["lantern_frame"] = _frame()
    parts["lantern_glass"] = _glass()
    parts["cap"], parts["finial"], h = _cap()
    hw.update(h)
    hw.update(_rod_hardware())
    extras = {"led_puck": Pos(0, 0, Z_G1 + 0.05) * Cylinder(PUCK[0], PUCK[1], align=MIN),
              "felt": Pos(0, 0, FELT_RECESS - FELT_T) * Cylinder(RB - PLATE_REBATE - PLATE_CLEAR - FELT_INSET, FELT_T, align=MIN)}
    lift = Pos(0, 0, LIFT)
    info = {"leds": [Vector(v.X, v.Y, v.Z + LIFT) for v in leds], "lift": LIFT, "rod_length": ROD_LENGTH,
            "rod_bottom": ROD_BOTTOM + LIFT, "rod_top": ROD_TOP + LIFT}
    return ResinModel({k: lift * v for k, v in parts.items()}, {k: lift * v for k, v in hw.items()},
                      {k: lift * v for k, v in extras.items()}, info)


# ---------------------------------------------------------------------------
# What the prints are, how they go together
# ---------------------------------------------------------------------------

RESIN_TOUGH = "tough resin, opaque (grey or black)"
RESIN_CLEAR = "clear resin, sanded (frosted)"
# paint: the kit owner's finish, water-based satin enamel brushed or rolled, no clear coat. The brass parts are real
# brass (brushed, clear-lacquered) or primed resin painted gloss black then brush-on metallic brass.
PARTS: list[dict[str, Any]] = [
    dict(key="base", qty=1, resin=RESIN_TOUGH, paint="satin black, no clear coat"),
    dict(key="base_plate", qty=1, resin=RESIN_TOUGH, paint="none (under the felt)"),
    dict(key="nameplate", qty=1, resin=RESIN_TOUGH, paint="brass; FARO letters filled black"),
    dict(key="band_cream", qty=1, resin=RESIN_TOUGH, paint="cream satin"),
    dict(key="band_red", qty=1, resin=RESIN_TOUGH, paint="oxblood red satin"),
    dict(key="knob", qty=1, resin=RESIN_TOUGH, paint="brass (emblem groove left matte)"),
    dict(key="tower", qty=1, resin=RESIN_TOUGH, paint="cream satin outside; matte black inside"),
    dict(key="sleeve", qty=1, resin=RESIN_CLEAR, paint="none"),
    dict(key="light_former", qty=1, resin="clear resin", paint="none"),
    dict(key="gallery", qty=1, resin=RESIN_TOUGH, paint="brass"),
    dict(key="lantern_floor", qty=1, resin=RESIN_TOUGH, paint="brass (top face only)"),
    dict(key="lantern_frame", qty=1, resin=RESIN_TOUGH, paint="brass"),
    dict(key="lantern_glass", qty=1, resin=RESIN_CLEAR, paint="none"),
    dict(key="cap", qty=1, resin=RESIN_TOUGH, paint="oxblood red satin outside; matte black inside"),
    dict(key="finial", qty=1, resin=RESIN_TOUGH, paint="brass"),
]
PART_NAMES = {
    "base": "Base", "base_plate": "Bottom plate", "nameplate": "Nameplate", "band_cream": "Cream band",
    "band_red": "Red band", "knob": "Knob", "tower": "Tower", "sleeve": "Window sleeve",
    "light_former": "Light former", "gallery": "Gallery and railing", "lantern_floor": "Lantern floor",
    "lantern_frame": "Lantern frame", "lantern_glass": "Lantern glass", "cap": "Cap", "finial": "Finial",
}

# Bought parts: (item, size, quantity, where)
HARDWARE: list[tuple[str, str, int, str]] = [
    ("Threaded rod, stainless A2", f"M5 x {ROD_LENGTH} mm (cut from 1 m, ends deburred)", 1, "J1 tie rod"),
    ("Hex nut, stainless A2", "M5 (8 mm AF, 4 mm thick)", 2, "J1: one in the spider pocket, one on top"),
    ("Nyloc nut, stainless A2", "M5 (8 mm AF)", 1, "J1: under the base top"),
    ("Washer, DIN 9021 (large)", "M5: 5.3 x 15 x 1.2 mm", 2, "J1: on the spider and under the base top"),
    ("Countersunk screw, ISO 10642 / DIN 7991", "M3 x 12", 3, "J3 gallery to tower columns"),
    ("Hex nut", "M3 (5.5 mm AF, 2.4 mm)", 3, "J3: in the tower columns"),
    ("Countersunk screw, DIN 965 / ISO 7046", "M2.5 x 10", 3, "J4 lantern floor to gallery"),
    ("Hex nut", "M2.5 (5 mm AF, 2 mm)", 3, "J4: in the gallery lugs"),
    ("Socket cap screw, ISO 4762", "M2 x 6", 1, "J6 finial"),
    ("Hex nut", "M2 (4 mm AF, 1.6 mm)", 1, "J6: in the finial stem"),
    ("Socket cap screw, ISO 4762", "M3 x 16", 2, "J7 knob, J8 nameplate"),
    ("Hex nut", "M3 (5.5 mm AF, 2.4 mm)", 2, "J7, J8"),
    ("Countersunk screw, ISO 10642 / DIN 7991", "M3 x 8", 4, "J9 bottom plate"),
    ("Hex nut", "M3 (5.5 mm AF, 2.4 mm)", 4, "J9: in the base bosses"),
    ("Self-adhesive felt", f"disc Ø{2 * (RB - PLATE_REBATE - PLATE_CLEAR - FELT_INSET):.1f} mm, 1.5 mm thick", 1,
     "under the bottom plate"),
    ("USB copper-wire fairy lights, warm white", "LED section about 1 m (LEDs 3 mm or smaller), plain lead 0.5 m or more", 1,
     "tower glow, wound on the light former"),
    ("Battery LED puck light", "Ø45 mm or smaller, about 15 mm tall", 1, "lantern glow, rests on the lantern floor"),
    ("Washer, form A, steel (optional ballast)", "M10: 10.5 x 20 x 2 mm", 40, "10 over each plate boss, or none"),
]

JOINTS: list[dict[str, Any]] = [
    dict(id="J1", name="Tie rod stack", parts="base, cream band, red band, tower",
         how="M5 rod fixed to the tower spider by a nut each side; nyloc under the base top. Pegs (one oversize), "
             "a keyed down-spigot and a keyed up-spigot set the stack's orientation."),
    dict(id="J2", name="Window sleeve", parts="sleeve, tower, red band",
         how="One clear sleeve behind all five windows, standing on the red band's spigot ring, trapped under the spider."),
    dict(id="J3", name="Gallery to tower", parts="gallery, tower",
         how="Keyed spigot into the tower top; 3 M3 countersunk screws through the gallery lugs into nuts in the tower columns."),
    dict(id="J4", name="Lantern floor twist-lock", parts="lantern floor, lantern frame, glass, gallery",
         how="Glass in from below, floor twisted 15 degrees into the frame ring (one wide lug keys it); frame keyed "
             "into the gallery seat; 3 M2.5 countersunk screws through the floor into nuts in the gallery lugs."),
    dict(id="J5", name="Cap bayonet", parts="cap, lantern frame", how="The prototype's 4-lug bayonet (20 degree turn)."),
    dict(id="J6", name="Finial", parts="finial, cap",
         how="Stem through the collar, bottoming on the hole floor; M2 screw from inside the cap into a nut in the stem."),
    dict(id="J7", name="Knob", parts="knob, red band",
         how="D-spigot through the band wall (the emblem can only sit upright); M3 screw down through the boss and "
             "the spigot's cross-hole into a captive nut."),
    dict(id="J8", name="Nameplate", parts="nameplate, base",
         how="Tab through the recess floor into the front column; M3 screw up through the column and the tab into a captive nut."),
    dict(id="J9", name="Bottom plate", parts="base plate, base",
         how="Flush in the rebate; 4 M3 countersunk screws into captive nuts in the base bosses; felt covers them."),
]

# The assembly order. `present`: printed parts on the bench at that step; `tools`: (fastener, tool diameter,
# direction of the tool from the fastener: +1 up / -1 down). The access check sweeps each tool's cylinder
# along the fastener's axis past the parts present at that step.
STEPS: list[dict[str, Any]] = [
    dict(n=1, text="Push the captive nuts into their slots: 4 x M3 in the base bosses, M3 in the nameplate column, "
                   "M3 in the knob boss, 3 x M3 in the tower columns, 3 x M2.5 in the gallery lugs, M2 in the finial stem. "
                   "Press one M5 nut into the hex pocket under the tower spider.", present=[], tools=[]),
    dict(n=2, text="Tie rod onto the tower, on the bench, tower lying on its side so both ends are in view: thread the rod "
                   "down through the spider hub into the pocketed nut until it stands 1.6 mm above the top nut's place; "
                   "add the large washer and the top nut and tighten with an 8 mm socket from above. The rod is now "
                   "clamped by a nut each side and can't turn.",
         present=["tower"], tools=[("rod_nut_top", 12.5, +1)]),
    dict(n=3, text="Slide the sleeve into the tower from the bottom until it stops under the spider.",
         present=["tower", "sleeve"], tools=[]),
    dict(n=4, text="Nameplate: push its tab through the slot in the base front; from below (base upside down, plate off) "
                   "drive the M3 x 16 cap screw up through the column and the tab into its nut (2.5 mm hex key).",
         present=["base", "nameplate"], tools=[("nameplate_screw", 4.0, -1)]),
    dict(n=5, text="Stack base, cream band (pegs into the base; only fits one way) and red band (its key tab into the "
                   "cream band notch).", present=["base", "nameplate", "band_cream", "band_red"], tools=[]),
    dict(n=6, text="Knob: push the D-spigot through the red band's front (emblem upright); from above, through the "
                   "access hole in the baffle, drive the M3 x 16 cap screw down through the boss and the spigot into its nut.",
         present=["base", "nameplate", "band_cream", "band_red", "knob"], tools=[("knob_screw", 4.0, +1)]),
    dict(n=7, text="Fairy lights: stand the light former in its seat on the baffle. Feed the string's LED end in through "
                   "the rear port, up through the wire hole in the base top and out of the wire hole in the baffle "
                   "(beside the former). Wind it up the former in a spiral from the bottom, pressing the wire into each "
                   "clip slot in turn (8 per turn), and push the end into the hole at the top of the spiral. Leave the slack coiled in the "
                   "base; the plug stays outside at the back.",
         present=["base", "nameplate", "band_cream", "band_red", "knob", "light_former"], tools=[]),
    dict(n=8, text="Lower the tower (with its rod and sleeve) straight down over the former: the rod enters the "
                   "former's lead-in and goes on through the baffle and the base top; the red band's key tab finds the "
                   "tower's foot notch.",
         present=["base", "nameplate", "band_cream", "band_red", "knob", "light_former", "tower", "sleeve"], tools=[]),
    dict(n=9, text="Stand the stack upside down on the tower rim (the rod end, the top nut and the columns are all "
                   "below the rim). Fit the large washer and the nyloc on the rod end and tighten with an 8 mm socket "
                   "until snug (resin: don't overtighten).",
         present=["base", "nameplate", "band_cream", "band_red", "knob", "light_former", "tower", "sleeve"],
         tools=[("rod_nyloc", 12.5, -1)]),
    dict(n=10, text="Plug in the fairy lights and check the windows glow evenly (and nothing else does).",
         present=["base", "nameplate", "band_cream", "band_red", "knob", "light_former", "tower", "sleeve"], tools=[]),
    dict(n=11, text="Gallery: lower it onto the tower top (key tab into the notch), then drive the 3 x M3 x 12 "
                    "countersunk screws down through its lugs into the column nuts (2 mm hex key).",
         present=["base", "nameplate", "band_cream", "band_red", "knob", "light_former", "tower", "sleeve", "gallery"],
         tools=[(f"gallery_screw_{int(a)}", 4.0, +1) for a in COLUMN_ANGLES]),
    dict(n=12, text="Lantern: hold the frame upside down and drop the glass in through the bottom ring until it stops. "
                    "Push the floor in (wide lug into the wide slot) and turn it 15 degrees until it stops. Turn the "
                    "frame the right way up, set it in the gallery seat (its notch over the tooth) and drive the "
                    "3 x M2.5 x 10 countersunk screws down through the floor into the gallery nuts (1.5 mm hex key or "
                    "a slim No. 1 driver, through the open top).",
         present=["base", "nameplate", "band_cream", "band_red", "knob", "light_former", "tower", "sleeve", "gallery",
                  "lantern_frame", "lantern_glass", "lantern_floor"],
         tools=[(f"floor_screw_{int(a)}", 4.0, +1) for a in FLOOR_SCREW_ANGLES]),
    dict(n=13, text="Put the LED puck on the lantern floor.", present=[], tools=[]),
    dict(n=14, text="Finial: (nut already in the stem) push the stem into the cap's collar; with the cap upside down, "
                    "drive the M2 x 6 cap screw up into the stem from inside the cap (1.5 mm hex key).",
         present=["cap", "finial"], tools=[("finial_screw", 3.5, -1)]),
    dict(n=15, text="Cap: drop its lugs through the lip slots and turn it 20 degrees clockwise (seen from above) until it stops.",
         present=[], tools=[]),
    dict(n=16, text="Bottom: (optional) slide 10 steel washers over each of the 4 bosses. Put the bottom plate in the "
                    "rebate and drive the 4 x M3 x 8 countersunk screws (2 mm hex key). Stick the felt in the recess.",
         present=["base", "nameplate", "band_cream", "band_red", "knob", "light_former", "tower", "sleeve", "gallery",
                  "lantern_frame", "lantern_glass", "lantern_floor", "cap", "finial", "base_plate"],
         tools=[(f"plate_screw_{int(a)}", 4.0, -1) for a in BOSS_ANGLES]),
]

FITS: list[tuple[str, str, float]] = [
    ("Spigots and keys (unpainted faces)", "radial clearance", CLEAR),
    ("Painted face into a socket (knob, nameplate, frame ring in the gallery seat)", "radial clearance", CLEAR_PAINTED),
    ("Sleeve in the tower (tower inside painted black)", "radial clearance", SLEEVE_CLEAR),
    ("Lantern glass past the mullions / through the ring", "radial clearance", round(MULLION_IN - GLASS[1], 2)),
    ("Lantern floor in the frame ring", "radial clearance", round(RING_BORE - FLOOR_R[1], 2)),
    ("Floor lugs in the groove", "radial / vertical", round(FLOOR_GROOVE[2] - FLOOR_LUG_R, 2)),
    ("Cap bayonet (prototype)", "radial clearance", FIT),
    ("Finial stem in the collar", "radial clearance", CLEAR),
    ("Pegs in the base", "radial clearance", CLEAR),
    ("Captive nuts in their slots", "across flats / thickness", 0.2),
]

UNPAINTED = [
    "Base: the rebate and everything inside; the top face under the cream band (inside Ø97); the nameplate recess floor and tab slot; the peg, rod and wire holes.",
    "Cream band: the bottom face, the bore and its notch, and the top face inside Ø92 (under the red band).",
    "Red band: the bottom face and down-spigot, the top rim and up-spigot, the baffle, the knob pocket floor and D-hole, everything inside.",
    "Tower: the foot (bottom rim and the first 7 mm inside, with the notch), the top rim and the top 7 mm inside, the spider and columns. The rest of the inside is painted matte black (the light block).",
    "Gallery: the spigot, the underside inside Ø65, the bore, the lugs, the frame seat (its floor, wall and tooth).",
    "Lantern frame: the ring's hidden extension below the gallery top (slots, groove, notch), the ring bore, the mullions' inner faces, the stop ring, the lip and the inside of the top band.",
    "Lantern floor: everything except its top face.",
    "Cap: the spigot, the lugs, the rim's underside, the collar hole. The inside is matte black.",
    "Finial: the stem below the collar.",
    "Knob: the back face, the heel and the D-spigot.",
    "Nameplate: the back and the tab.",
    "Sleeve, light former, glass and bottom plate: no paint.",
]

DEPARTURES: list[tuple[str, str]] = [
    ("Knob", "The later approved production knob: fine straight knurl and the emblem engraved 0.2 mm; D-spigot and screw behind it."),
    ("Nameplate", "The approved etched FARO lettering (production artwork), etched 0.3 mm instead of 0.15 so brushed paint can't fill it; recess 37.5 x 12 (was 37 x 11.5) so the painted plate edge clears."),
    ("Window diffusers", "Five glued diffusers replaced by one clear sleeve behind all the windows (sits 0.4 mm further in)."),
    ("Lantern glass", "Radius 23.8-25.0 (was 24.0-25.2) so it slides past the mullions; held by the floor and a stop ring."),
    ("Lantern floor", "The gallery's puck ledge is now a separate floor, twist-locked into the frame; its top is where the ledge was."),
    ("Cap bayonet", "Lugs 2.0 mm tall (were 2.6) to leave room for the glass stop ring."),
    ("Cap", "Hollow (2.5 mm wall) so the finial screw can be reached; the prototype's dome was solid."),
    ("Insides", "Bosses, spigots, baffle, spider, columns and lugs added inside; none shows from outside."),
]


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def _overlap(a: Shape, b: Shape) -> float:
    ba, bb = a.bounding_box(), b.bounding_box()
    if (ba.max.X < bb.min.X or bb.max.X < ba.min.X or ba.max.Y < bb.min.Y or bb.max.Y < ba.min.Y
            or ba.max.Z < bb.min.Z or bb.max.Z < ba.min.Z):
        return 0.0
    r = a & b
    return 0.0 if r is None else sum(s.volume for s in r.solids())


def clash_check(m: ResinModel | None = None, limit: float = 1e-3) -> list[tuple[str, str, float]]:
    """Every pair of printed parts, bought parts and the LED puck: overlapping volume (mm^3) above `limit`."""
    m = m or build()
    bodies = {**m.parts, **m.hardware, "led_puck": m.extras["led_puck"]}
    keys, out = list(bodies), []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            v = _overlap(bodies[a], bodies[b])
            if v > limit:
                out.append((a, b, v))
    return out


def _axis_of(shape: Shape) -> tuple[float, float]:
    bb = shape.bounding_box()
    return (bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2


def access_check(m: ResinModel | None = None) -> list[dict[str, Any]]:
    """For each fastener at its assembly step: a straight tool cylinder from the fastener out along its axis to
    past the lamp must not touch any part on the bench at that step."""
    m = m or build()
    out = []
    for st in STEPS:
        for key, dia, sense in st["tools"]:
            hw = m.hardware[key]
            bb = hw.bounding_box()
            x, y = _axis_of(hw)
            if sense > 0:
                tool = Pos(x, y, bb.max.Z + 0.05) * Cylinder(dia / 2, 400 - bb.max.Z, align=MIN)
            else:
                tool = Pos(x, y, -100) * Cylinder(dia / 2, bb.min.Z - 0.05 + 100, align=MIN)
            hits = {p: _overlap(tool, m.parts[p]) for p in st["present"]}
            hits = {p: v for p, v in hits.items() if v > 1e-3}
            out.append(dict(step=st["n"], fastener=key, tool_d=dia, direction="from above" if sense > 0 else "from below",
                            clear=not hits, hits=hits))
    return out


def sweep_checks(m: ResinModel | None = None, coarse: float = 1.0) -> list[dict[str, Any]]:
    """Parts that must slide into place: moved back along their path in 0.5 mm steps, they must not hit."""
    m = m or build()
    P = m.parts
    L = Pos(0, 0, LIFT)
    fl_entry, _ = _lantern_floor(turn=-FLOOR_TURN)
    cap_entry = _cap(turn=0.0)[0]
    checks = [
        ("Glass in through the frame's bottom ring", P["lantern_glass"], [P["lantern_frame"]], -1, 45.0),
        ("Lantern floor lugs up the entry slots", L * fl_entry, [P["lantern_frame"], P["lantern_glass"]], -1, 6.0),
        ("Sleeve in through the tower foot", P["sleeve"], [P["tower"]], -1, 110.0),
        ("Tower down onto the red band (rod through baffle and base)",
         [P["tower"], P["sleeve"], m.hardware["tie_rod"], m.hardware["rod_nut_lower"], m.hardware["rod_nut_top"],
          m.hardware["rod_washer_top"]],
         [P["band_red"], P["light_former"], P["band_cream"], P["base"], P["knob"], m.hardware["knob_screw"]], +1, 200.0),
        ("Gallery down over the tower columns", P["gallery"], [P["tower"], m.hardware["rod_nut_top"]], +1, 30.0),
        ("Lantern frame down into the gallery seat", [P["lantern_frame"], P["lantern_glass"], P["lantern_floor"]],
         [P["gallery"]] + [m.hardware[f"gallery_screw_{int(a)}"] for a in COLUMN_ANGLES], +1, 20.0),
        ("Cap lugs down through the lip slots", L * cap_entry, [P["lantern_frame"], P["lantern_glass"]], +1, 15.0),
        ("LED puck in through the cap opening", m.extras["led_puck"],
         [P["lantern_frame"], P["lantern_glass"], P["lantern_floor"]], +1, 60.0),
        ("Knob spigot in through the D-hole", P["knob"], [P["band_red"]], -1, 0.0),
        ("Nameplate tab in through the slot", P["nameplate"], [P["base"]], -1, 0.0),
        ("Light former down into its seat", P["light_former"], [P["band_red"]], +1, 120.0),
    ]
    out = []
    for name, moving, fixed, sense, dist in checks:
        moving = moving if isinstance(moving, list) else [moving]
        worst, at = 0.0, 0.0
        st = (0.5 if dist <= 20 else 1.0) * coarse
        steps = [i * st for i in range(1, int(dist / st) + 1)] if dist else []
        if name.startswith("Knob"):
            steps = [i * 0.5 for i in range(1, 30)]
            direction = Vector(0, -1, 0)
        elif name.startswith("Nameplate"):
            steps = [i * 0.5 for i in range(1, 30)]
            direction = Vector(0, -1, 0)
        else:
            direction = Vector(0, 0, sense)
        for s in steps:
            mv = Pos(direction * s)
            v = sum(_overlap(mv * a, b) for a in moving for b in fixed)
            if v > worst:
                worst, at = v, s
        out.append(dict(name=name, clear=worst <= 1e-3, worst=worst, at=at))
    return out


def rod_clearances(m: ResinModel | None = None) -> dict[str, float]:
    """Point 1 and 2 of the plan: the rod end, the top nut and the columns below the tower rim; the rod end below
    the lantern floor and the LED puck; the bottom end clear of the plate."""
    m = m or build()
    top = lambda k: m.hardware[k].bounding_box().max.Z
    rim = m.parts["tower"].bounding_box().max.Z
    cols = max(m.parts["tower"].bounding_box().max.Z, rim)
    floor_under = m.parts["lantern_floor"].bounding_box().min.Z
    return {
        "tower_rim_z": rim,
        "rod_end_below_rim": rim - top("tie_rod"),
        "top_nut_below_rim": rim - top("rod_nut_top"),
        "columns_below_rim": rim - (COLUMN_TOP + LIFT),
        "highest_thing_in_tower_below_rim": rim - max(top("tie_rod"), top("rod_nut_top"), COLUMN_TOP + LIFT),
        "rod_end_to_lantern_floor": floor_under - top("tie_rod"),
        "rod_end_to_led_puck": m.extras["led_puck"].bounding_box().min.Z - top("tie_rod"),
        "rod_bottom_to_plate": m.hardware["tie_rod"].bounding_box().min.Z - m.parts["base_plate"].bounding_box().max.Z,
        "rod_thread_past_nyloc": m.hardware["rod_nyloc"].bounding_box().min.Z - m.hardware["tie_rod"].bounding_box().min.Z,
        "rod_thread_past_top_nut": top("tie_rod") - top("rod_nut_top"),
        "columns_z_max": cols,
    }


# ---------------------------------------------------------------------------
# Export: STLs for the printer, joint test pieces
# ---------------------------------------------------------------------------

STL_TOLERANCE = 0.005  # mm, chord deviation
STL_ANGULAR = 0.05  # rad


def print_pose(key: str, shape: Shape) -> Shape:
    """The part as exported: centred on its axis (knob and nameplate on their own centre), bottom at z = 0."""
    bb = shape.bounding_box()
    cx, cy = (0.0, 0.0)
    if key in ("knob", "nameplate"):
        cx, cy = (bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2
    return Pos(-cx, -cy, -bb.min.Z) * shape



ALL_SURFACES = False  # see mesh()


def mesh(shape: Shape, tolerance: float = STL_TOLERANCE, angular: float = STL_ANGULAR) -> None:
    """Triangulate in place (OpenCASCADE). By default it checks the triangles' interiors against the surface only
    on freeform faces, so cones and cylinders with holes cut in them (the tower's windows) came out up to 0.04 mm
    off; switching the check on for every surface type (ALL_SURFACES) fixes those but meshes small fillet tori
    with 400,000+ triangles. So the check stays off, and refined_mesh() fixes every triangle that is off."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.IMeshTools import IMeshTools_Parameters

    prm = IMeshTools_Parameters()
    prm.Deflection, prm.Angle = tolerance, angular
    prm.DeflectionInterior, prm.AngleInterior = tolerance, angular
    prm.Relative, prm.InParallel = False, True
    prm.ControlSurfaceDeflection = True
    prm.EnableControlSurfaceDeflectionAllSurfaces = ALL_SURFACES
    BRepTools.Clean_s(shape.wrapped)
    BRepMesh_IncrementalMesh(shape.wrapped, prm)


def export_stl(shape: Shape, path, name: str = "Faro resin") -> dict[str, Any]:
    """Write the part's STL (refined to STL_TOLERANCE everywhere) and return its mesh report."""
    rm = refined_mesh(shape)
    write_stl(path, rm, name)
    return mesh_report(rm)


def _slab(z0: float, z1: float, r: float = 200.0) -> Shape:
    return Pos(0, 0, z0) * Cylinder(r, z1 - z0, align=MIN)


def test_pieces(m: ResinModel | None = None) -> dict[str, dict[str, Shape]]:
    """A small print for each joint type, cut from the real parts (so the fit is the real fit)."""
    m = m or build()
    P, L = m.parts, LIFT
    z = lambda v: v + L
    box = lambda x0, x1, y0, y1, z0, z1: Pos(x0, y0, z(z0)) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3)
    return {
        "TP1_pegs_and_down_spigot": {  # J1: base top, cream band, red band foot
            "base_top": P["base"] & _slab(z(19.0), z(HB + 1)),
            "band_cream": P["band_cream"],
            "band_red_foot": P["band_red"] & _slab(z(20.0), z(40.0)),
        },
        "TP2_up_spigot_sleeve_baffle": {  # J1/J2: red band top, tower foot, sleeve foot, former foot
            "band_red_top": P["band_red"] & _slab(z(62.0), z(80.0)),
            "tower_foot": P["tower"] & _slab(z(60.0), z(84.0)),
            "sleeve_foot": P["sleeve"] & _slab(z(60.0), z(90.0)),
            "light_former_foot": P["light_former"] & _slab(z(60.0), z(90.0)),
        },
        "TP3_spider_columns_gallery": {  # J1 top, J3: tower top, gallery without its railing
            "tower_top": P["tower"] & _slab(z(178.0), z(Z_T1 + 1)),
            "gallery_ring": P["gallery"] & _slab(z(185.0), z(Z_G1 + 0.6)),
        },
        "TP4_lantern_floor_twist_lock": {  # J4: frame ring, floor, gallery seat
            "lantern_frame_ring": P["lantern_frame"] & _slab(z(200.0), z(212.0)),
            "lantern_floor": P["lantern_floor"],
            "gallery_seat": P["gallery"] & _slab(z(RECESS_FLOOR - 3.0), z(Z_G1), r=34.0),
        },
        "TP5_cap_bayonet": {  # J5
            "lantern_frame_top": P["lantern_frame"] & _slab(z(238.0), z(Z_L1 + 1)),
            "cap_rim": P["cap"] & _slab(z(240.0), z(Z_L1 + CAP_RIM_H)),
        },
        "TP6_finial": {  # J6
            "cap_top": P["cap"] & _slab(z(272.0), z(Z_TOP)),
            "finial": P["finial"],
        },
        "TP7_knob": {  # J7
            "band_red_front": P["band_red"] & box(-16, 16, -60, -24, 36, 68),
            "knob": P["knob"],
        },
        "TP8_nameplate": {  # J8
            "base_front": P["base"] & box(-24, 24, -60, -38, 0, HB + 1),
            "nameplate": P["nameplate"],
        },
        "TP9_plate_boss": {  # J9
            "base_boss": P["base"] & (_at(BOSS_R, 45.0) * Pos(0, 0, -1) * Cylinder(11.0, 40, align=MIN)),
            "base_plate_piece": P["base_plate"] & (_at(BOSS_R, 45.0) * Pos(0, 0, -1) * Cylinder(11.0, 40, align=MIN)),
        },
    }


def triangles(shape: Shape, tolerance: float, angular: float):
    """(n, 3, 3) array of the shape's triangles (meshing it in place)."""
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location

    mesh(shape, tolerance, angular)
    out = []
    for f in shape.faces():
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f.wrapped, loc)
        if tri is None:
            continue
        tr = loc.Transformation()
        P = np.array([[q.X(), q.Y(), q.Z()] for q in (tri.Node(i).Transformed(tr) for i in range(1, tri.NbNodes() + 1))])
        T = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
        if f.wrapped.Orientation() == TopAbs_REVERSED:
            T = T[:, [0, 2, 1]]
        out.append(P[T])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


TRANSLUCENT = ("sleeve", "light_former", "lantern_glass")


def _silhouette(z: float) -> float:
    """Outer radius of the lamp at height z (lifted), for classifying where a ray leaves."""
    z -= LIFT
    if z < HB:
        return RB
    if z < Z_CB1:
        return CB_R
    if z < Z_T1:
        return r_out(z)
    if z < Z_G1:
        return RG
    if z < Z_L1:
        return RL
    if z < Z_L1 + CAP_RIM_H:
        return CAP_RIM_R
    return CAP_DOME_R


def _in_window(x: float, y: float, z: float, margin: float = 0.0) -> bool:
    z -= LIFT
    for zw, ang in WINDOWS:
        a = math.radians(ang)
        # into the window's own frame: front (-Y) view, u across, v up
        u = x * math.cos(a) + y * math.sin(a)
        facing = -x * math.sin(a) + y * math.cos(a)
        if facing >= 0:
            continue
        v = z - zw
        rr, h0 = WINDOW_W / 2 + margin, WINDOW_H / 2 - WINDOW_W / 2
        if abs(u) <= rr and -WINDOW_H / 2 - margin <= v <= h0:
            return True
        if v > h0 and u * u + (v - h0) ** 2 <= rr * rr:
            return True
    return False


def light_check(m: ResinModel | None = None, n_dirs: int = 1500, leds: int = 9) -> dict[str, Any]:
    """Rays from LED positions on the light former (and from the puck) in all directions, against every opaque
    part (the sleeve, the former and the glass let light through). A ray that gets out must leave through a
    window or the lantern glass; anything else is a leak. The parts' opacity itself is the resin and the
    matte black paint inside (see PARTS)."""
    import numpy as np

    m = m or build()
    opaque = [v for k, v in m.parts.items() if k not in TRANSLUCENT] + list(m.hardware.values()) + [m.extras["led_puck"]]
    tris = np.concatenate([triangles(Shape.cast(Compound([s]).wrapped), 0.05, 0.3) for s in opaque])
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    gold = math.pi * (3 - math.sqrt(5))
    dirs = np.array([[math.cos(gold * i + 0.37) * math.sqrt(1 - (1 - 2 * (i + 0.5) / n_dirs) ** 2),
                      math.sin(gold * i + 0.37) * math.sqrt(1 - (1 - 2 * (i + 0.5) / n_dirs) ** 2),
                      1 - 2 * (i + 0.5) / n_dirs] for i in range(n_dirs)])
    led_pts = m.info["leds"]
    step = max(1, len(led_pts) // leds)
    sources = [np.array([p.X, p.Y, p.Z]) for p in led_pts[::step]]
    # rays leaving the puck: from just above its top face (light that goes down is blocked by the puck itself)
    pz = m.extras["led_puck"].bounding_box().max.Z
    # (turned 0.37 rad off the x axis: a ray exactly in a revolved part's seam plane can slip between its triangles)
    sources_puck = [np.array([0.0, 0.0, pz + 0.3]), np.array([15.0 * math.cos(0.37), 15.0 * math.sin(0.37), pz + 0.3])]
    result = dict(rays=0, escaped=0, window=0, lantern=0, leaks=[])
    for src_list, tag in ((sources, "led"), (sources_puck, "puck")):
        for o in src_list:
            for c0 in range(0, n_dirs, 250):
                D = dirs[c0:c0 + 250]
                pvec = np.cross(D[:, None, :], e2[None, :, :])
                det = np.einsum("tk,rtk->rt", e1, pvec)
                with np.errstate(divide="ignore", invalid="ignore"):
                    inv = 1.0 / det
                    tvec = o[None, :] - v0
                    u = np.einsum("tk,rtk->rt", tvec, pvec) * inv
                    q = np.cross(tvec, e1)
                    v = np.einsum("rk,tk->rt", D, q) * inv
                    t = np.einsum("tk,tk->t", e2, q)[None, :] * inv
                hit = (np.abs(det) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
                blocked = hit.any(axis=1)
                for i in np.nonzero(~blocked)[0]:
                    d = D[i]
                    result["escaped"] += 1
                    # where it crosses the outer silhouette
                    where = "leak"
                    for s in np.arange(0.5, 400, 0.25):
                        p = o + d * s
                        if p[2] < 0 or p[2] > Z_TOP + LIFT + 1 or math.hypot(p[0], p[1]) >= _silhouette(p[2]):
                            zl = p[2] - LIFT
                            # 1 mm margin: the crossing is found in 0.25 mm steps on a 0.05 mm mesh
                            if Z_RED <= zl <= Z_T1 and _in_window(*p, margin=1.0):
                                where = "window"
                            elif Z_G1 <= zl <= Z_TB + 1.0:
                                where = "lantern"
                            break
                    if where == "leak":
                        result["leaks"].append((tag, o.round(1).tolist(), d.round(3).tolist(), p.round(1).tolist()))
                    else:
                        result[where] += 1
                result["rays"] += len(D)
    result["leak_count"] = len(result["leaks"])
    return result


def _face_mesh(f, tr_loc):
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location

    loc = TopLoc_Location()
    tri = BRep_Tool.Triangulation_s(f.wrapped, loc)
    if tri is None:
        return None, None
    tr = loc.Transformation()
    P = np.array([[q.X(), q.Y(), q.Z()] for q in (tri.Node(i).Transformed(tr) for i in range(1, tri.NbNodes() + 1))])
    T = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
    if f.wrapped.Orientation() == TopAbs_REVERSED:
        T = T[:, [0, 2, 1]]
    return P, T


def _project(surf, pts):
    """Nearest points on the surface and the distances to them (ShapeAnalysis_Surface: robust at seams and
    poles, where GeomAPI_ProjectPointOnSurf can return nothing)."""
    import numpy as np
    from OCP.gp import gp_Pnt
    from OCP.ShapeAnalysis import ShapeAnalysis_Surface

    sas = ShapeAnalysis_Surface(surf)
    out, dist = np.empty_like(pts), np.zeros(len(pts))
    for i, q in enumerate(pts):
        uv = sas.ValueOfUV(gp_Pnt(*q), 1e-7)
        n = surf.Value(uv.X(), uv.Y())
        out[i] = (n.X(), n.Y(), n.Z())
        dist[i] = sas.Gap()
    return out, dist


_DEBUG = False


def _edge_projector(shape: Shape):
    """For a point on a face boundary: the nearest point on the B-rep edges (3D curves)."""
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.gp import gp_Pnt

    curves = []
    for e in shape.edges():
        if BRep_Tool.Degenerated_s(e.wrapped):
            continue
        u0, u1 = BRep_Tool.Range_s(e.wrapped)
        c = BRep_Tool.Curve_s(e.wrapped, u0, u1)
        if c is not None:
            bb = e.bounding_box()
            curves.append((c, u0, u1, np.array([bb.min.X, bb.min.Y, bb.min.Z]) - 0.05,
                           np.array([bb.max.X, bb.max.Y, bb.max.Z]) + 0.05))

    def project(q):
        best, best_d = q, 1e9
        for c, u0, u1, lo, hi in curves:
            if (q < lo).any() or (q > hi).any():
                continue
            pr = GeomAPI_ProjectPointOnCurve(gp_Pnt(*q), c, u0, u1)
            if pr.NbPoints() and pr.LowerDistance() < best_d:
                n = pr.NearestPoint()
                best, best_d = np.array([n.X(), n.Y(), n.Z()]), pr.LowerDistance()
        return best

    return project


def _joined_mesh(shape: Shape, tolerance: float, angular: float):
    """OpenCASCADE's mesh of every face, joined into one (shared points merged)."""
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane

    mesh(shape, tolerance, angular)
    faces = list(shape.faces())
    Ps, Ts, F, planes, surfs = [], [], [], [], []
    off = 0
    for i, f in enumerate(faces):
        P, T = _face_mesh(f, None)
        planes.append(BRepAdaptor_Surface(f.wrapped).GetType() == GeomAbs_Plane)
        surfs.append(BRep_Tool.Surface_s(f.wrapped))
        if P is None or len(T) == 0:
            continue
        Ps.append(P)
        Ts.append(T + off)
        F.append(np.full(len(T), i))
        off += len(P)
    P, T, F = np.vstack(Ps), np.vstack(Ts), np.concatenate(F)
    # merge the faces' shared points (OpenCASCADE gives both faces the same edge points, to rounding)
    key = np.round(P / 2e-4).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    P, T = P[first], inv.ravel()[T]
    ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])
    T, F = T[ok], F[ok]
    return P, T, F, np.array(planes), surfs


def _folds(P, T, F, planes, min_turn: float = 60.0) -> int:
    """Pairs of neighbouring triangles on the same curved face that meet at more than min_turn degrees."""
    import numpy as np

    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    a = np.linalg.norm(n, axis=1)
    n = n / np.maximum(a, 1e-30)[:, None]
    solid = _heights(P, T) >= MIN_FACET_HEIGHT
    e = np.sort(np.stack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=1), axis=2).reshape(-1, 2)
    tid = np.repeat(np.arange(len(T)), 3)
    k = e[:, 0].astype(np.int64) * (len(P) + 1) + e[:, 1]
    o = np.argsort(k, kind="stable")
    ks, ts = k[o], tid[o]
    s = np.nonzero(ks[1:] == ks[:-1])[0]
    t1, t2 = ts[s], ts[s + 1]
    same = (F[t1] == F[t2]) & ~planes[F[t1]] & solid[t1] & solid[t2]
    c = np.einsum("ij,ij->i", n[t1], n[t2])
    return int((same & (c < np.cos(np.radians(min_turn)))).sum())


MIN_FACET_HEIGHT = 0.02  # mm: a thinner triangle (a sliver) has no meaningful direction and can't be seen


def _heights(P, T):
    """Each triangle's smallest height (twice its area over its longest edge)."""
    import numpy as np

    a = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
    L = np.stack([np.linalg.norm(P[T[:, i]] - P[T[:, (i + 1) % 3]], axis=1) for i in range(3)]).max(axis=0)
    return a / np.maximum(L, 1e-30)


def refined_mesh(shape: Shape, tolerance: float = STL_TOLERANCE, angular: float = STL_ANGULAR,
                 max_rounds: int = 16) -> dict[str, Any]:
    """The part's triangles, no further than `tolerance` from the true surface anywhere.

    OpenCASCADE meshes at tolerance / angular; the faces' meshes are joined into one (shared points merged).
    Then, round by round, any triangle whose centre or edge midpoints are more than `tolerance` from its CAD
    face, or that meets a neighbour on the same curved face at more than `angular`, has its longest edge split:
    an edge inside a face at a point projected onto that face, an edge on a
    face boundary at a point projected onto the B-rep edge (so the faces either side stay joined).
    Returns points P, triangles T, the CAD face index of each triangle, and which faces are planes."""
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane

    # OpenCASCADE occasionally stands a triangle on its edge at a sharp corner (a fold); re-mesh a little finer
    # until there is none
    for factor in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5):
        P, T, F, planes_a, surfs = _joined_mesh(shape, tolerance * factor, angular * factor)
        if _folds(P, T, F, planes_a) == 0:
            break
    else:
        raise RuntimeError("could not mesh the part without folded triangles")
    edge_proj = None

    def deviation(tris):
        """Worst distance (centre and edge midpoints) from each triangle's face, for the given triangle ids."""
        dev = np.zeros(len(tris))
        for fi in np.unique(F[tris]):
            if planes_a[fi]:
                continue
            sel = np.nonzero(F[tris] == fi)[0]
            tri = P[T[tris[sel]]]
            pts = np.concatenate([tri.mean(axis=1), (tri[:, 0] + tri[:, 1]) / 2, (tri[:, 1] + tri[:, 2]) / 2,
                                  (tri[:, 2] + tri[:, 0]) / 2])
            d = _project(surfs[fi], pts)[1].reshape(4, -1).max(axis=0)
            dev[sel] = d
        return dev

    def too_sharp():
        """Triangles meeting a neighbour on the same curved face at more than the angular limit."""
        n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
        solid = _heights(P, T) >= MIN_FACET_HEIGHT
        e = np.sort(np.stack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=1), axis=2).reshape(-1, 2)
        tid = np.repeat(np.arange(len(T)), 3)
        k = e[:, 0].astype(np.int64) * (len(P) + 1) + e[:, 1]
        o = np.argsort(k, kind="stable")
        ks, ts = k[o], tid[o]
        sp = np.nonzero(ks[1:] == ks[:-1])[0]
        t1, t2 = ts[sp], ts[sp + 1]
        sel = (F[t1] == F[t2]) & ~planes_a[F[t1]] & solid[t1] & solid[t2]
        c = np.einsum("ij,ij->i", n[t1], n[t2])
        sel &= c < np.cos(angular * 1.02)
        return np.unique(np.concatenate([t1[sel], t2[sel]]))

    check = np.arange(len(T))
    for rnd in range(max_rounds):
        dev = deviation(check)
        bad = np.union1d(check[dev > tolerance * 0.98], too_sharp())
        if _DEBUG:
            print("round", rnd, "bad", len(bad), "tris", len(T), "max", round(float(dev.max()), 4) if len(dev) else 0)
        if len(bad) == 0:
            break
        e_all = np.sort(np.stack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=1), axis=2)
        keys = e_all[:, :, 0].astype(np.int64) * (len(P) + 1) + e_all[:, :, 1]
        uniq, einv = np.unique(keys.ravel(), return_inverse=True)
        einv = einv.reshape(-1, 3)
        L = np.linalg.norm(P[e_all[:, :, 0]] - P[e_all[:, :, 1]], axis=2)
        pick = L[bad].argmax(axis=1)
        mk = np.unique(einv[bad, pick])
        # which faces each marked edge touches
        tri_of_edge: dict[int, list[int]] = {}
        hit = np.isin(einv, mk)
        for t_i, c in zip(*np.nonzero(hit)):
            tri_of_edge.setdefault(int(einv[t_i, c]), []).append(int(t_i))
        new_pts, new_idx = [], {}
        for e in mk:
            a, b = int(uniq[e] // (len(P) + 1)), int(uniq[e] % (len(P) + 1))
            q = (P[a] + P[b]) / 2
            fs = {int(F[t]) for t in tri_of_edge[int(e)]}
            if len(fs) == 1 and len(tri_of_edge[int(e)]) == 2:
                fi = fs.pop()
                if not planes_a[fi]:
                    q = _project(surfs[fi], q[None])[0][0]
            else:
                edge_proj = edge_proj or _edge_projector(shape)
                q = edge_proj(q)
            new_idx[int(e)] = len(P) + len(new_pts)
            new_pts.append(q)
        P = np.vstack([P, np.array(new_pts)])
        affected = np.nonzero(hit.any(axis=1))[0]
        keep = np.ones(len(T), bool)
        keep[affected] = False
        add_T, add_F = [], []
        for t_i in affected:
            v0, v1, v2 = T[t_i]
            ms = [new_idx.get(int(einv[t_i, c]), -1) for c in range(3)]
            k = sum(m_ >= 0 for m_ in ms)
            vs = [v0, v1, v2]
            if k == 3:
                tris = [(v0, ms[0], ms[2]), (ms[0], v1, ms[1]), (ms[2], ms[1], v2), (ms[0], ms[1], ms[2])]
            else:
                r = next(i for i in range(3) if ms[i] >= 0 and (k == 1 or ms[(i + 1) % 3] >= 0))
                vs, ms = vs[r:] + vs[:r], ms[r:] + ms[:r]
                if k == 1:
                    tris = [(vs[0], ms[0], vs[2]), (ms[0], vs[1], vs[2])]
                else:
                    tris = [(vs[0], ms[0], vs[2]), (ms[0], ms[1], vs[2]), (ms[0], vs[1], ms[1])]
            add_T += tris
            add_F += [F[t_i]] * len(tris)
        n_keep = int(keep.sum())
        T = np.vstack([T[keep], np.array(add_T)])
        F = np.concatenate([F[keep], np.array(add_F)])
        check = np.arange(n_keep, len(T))
        # unchanged triangles were already fine, or bad ones whose edge was split by a neighbour: re-check those
        still = bad[keep[bad]]
        if len(still):
            remap = np.cumsum(keep) - 1
            check = np.concatenate([remap[still], check])
    return dict(P=P, T=T, F=F, planes=planes_a, surfs=surfs)


def write_stl(path, rm: dict[str, Any], name: str = "Faro resin") -> int:
    """Binary STL from refined_mesh's output; returns the triangle count."""
    import numpy as np

    tri = rm["P"][rm["T"]].astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    n[ln > 0] /= ln[ln > 0, None]
    rec = np.zeros(len(tri), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as fh:
        fh.write(name.encode()[:80].ljust(80, b" "))
        fh.write(np.uint32(len(tri)).tobytes())
        fh.write(rec.tobytes())
    return len(tri)


def mesh_report(rm: dict[str, Any], tolerance: float = STL_TOLERANCE) -> dict[str, Any]:
    """Facet angle (between neighbouring triangles on the same curved CAD face: a facet's visible step; edges
    between CAD faces are the design's own edges) and deviation from the true surface (every triangle's centre
    and edge midpoints projected onto its face), plus whether the mesh is closed."""
    import numpy as np

    P, T, F, planes = rm["P"], rm["T"], rm["F"], rm["planes"]
    nrm = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    ln = np.linalg.norm(nrm, axis=1)
    good = _heights(P, T) >= MIN_FACET_HEIGHT  # slivers: their normals are noise, and they can't be seen
    nrm[good] /= ln[good, None]
    e = np.sort(np.stack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=1), axis=2).reshape(-1, 2)
    tid = np.repeat(np.arange(len(T)), 3)
    key = e[:, 0].astype(np.int64) * (len(P) + 1) + e[:, 1]
    order = np.argsort(key, kind="stable")
    ks, ts = key[order], tid[order]
    _, counts = np.unique(ks, return_counts=True)
    same = np.nonzero(ks[1:] == ks[:-1])[0]
    t1, t2 = ts[same], ts[same + 1]
    sel = good[t1] & good[t2] & (F[t1] == F[t2]) & ~planes[F[t1]]
    cos = np.clip(np.einsum("ij,ij->i", nrm[t1[sel]], nrm[t2[sel]]), -1, 1)
    turns = np.degrees(np.arccos(cos)) if sel.any() else np.zeros(1)
    devs = []
    for fi in np.unique(F):
        if planes[fi]:
            continue
        tri = P[T[F == fi]]
        pts = np.concatenate([tri.mean(axis=1), (tri[:, 0] + tri[:, 1]) / 2, (tri[:, 1] + tri[:, 2]) / 2,
                              (tri[:, 2] + tri[:, 0]) / 2])
        devs.append(_project(rm["surfs"][fi], pts)[1])
    d = np.concatenate(devs) if devs else np.zeros(1)
    return dict(triangles=int(len(T)), turn_max=float(turns.max()), turn_p95=float(np.percentile(turns, 95)),
                turn_median=float(np.median(turns)), dev_max=float(d.max()), dev_p99=float(np.percentile(d, 99)),
                over_tolerance=int((d > tolerance + 1e-4).sum()), points_checked=int(len(d)),
                folds=_folds(P, T, F, planes),
                open_edges=int((counts == 1).sum()), non_manifold_edges=int((counts > 2).sum()))
