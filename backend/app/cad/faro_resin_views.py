"""Section views of every Faro resin joint: true sections through the assembled CAD, drawn with PIL.

Each view cuts the lamp on a vertical plane through its axis at an angle chosen so the joint's features sit
on the cut (r > 0 is the direction `angle`, r < 0 the opposite side), crops to the joint, colours every part
and fastener, labels them and notes the fits."""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from build123d import Face, Plane, Rectangle, Vector

from app.cad import faro_resin as fr

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

COLOURS = {
    "base": (40, 40, 44), "base_plate": (110, 110, 116), "nameplate": (196, 161, 90), "band_cream": (236, 226, 196),
    "band_red": (138, 28, 21), "knob": (206, 170, 96), "tower": (226, 214, 184), "sleeve": (170, 205, 235),
    "light_former": (150, 225, 210), "gallery": (186, 150, 80), "lantern_floor": (214, 180, 110),
    "lantern_frame": (176, 140, 70), "lantern_glass": (140, 190, 230), "cap": (160, 36, 28), "finial": (222, 186, 106),
    "led_puck": (255, 236, 150), "felt": (90, 90, 90),
}
HARDWARE_COLOUR = (70, 110, 200)
LIFT = fr.LIFT


@dataclass
class View:
    key: str
    title: str
    angle: float  # section plane direction (r > 0)
    r: tuple[float, float]
    z: tuple[float, float]  # before the felt lift
    notes: list[str]


VIEWS = [
    View("overview", "Whole lamp: section through the front (knob, nameplate) and the rear window", 0.0, (-62, 62), (-2, 301),
         ["J1 tie rod, J2 sleeve, J3 gallery, J4 lantern floor, J5 cap, J6 finial, J7 knob, J8 nameplate, J9 plate.",
          "Light: the fairy lights on the former glow through the sleeve and out of the windows only; the baffle at "
          "the top of the red band and the lapped joints block every other path."]),
    View("J1_bottom", "J1 tie rod, bottom: base, cream band (pegs), red band (keyed down-spigot), nyloc", 90.0, (-60, 60), (-2, 44),
         ["Right: red band key tab in the cream band notch (90°). Left: the oversize Ø5 peg (270°).",
          f"Spigot and pegs: {fr.CLEAR} mm radial clearance, unpainted. Nyloc + DIN 9021 washer under the base top.",
          "Rod ends 2 mm past the nyloc and 12 mm above the bottom plate."]),
    View("J1_J2_red_top", "J1/J2: red band top (baffle, up-spigot), tower foot, sleeve, light former", 180.0, (-50, 50), (30, 95),
         ["Right (rear): red band key tab in the tower foot notch. Left (front): knob boss and the screwdriver hole in the baffle.",
          f"Up-spigot in the tower: {fr.CLEAR} mm. Sleeve in the tower: {fr.SLEEVE_CLEAR} mm (tower inside painted black).",
          "The sleeve stands on the spigot ring; the former stands in its seat on the baffle."]),
    View("J1_J3_J4_top", "J1 top, J3 gallery, J4 floor screws: spider, columns, gallery lugs", 180.0, (-50, 50), (176, 214),
         ["Right (180°): M2.5 x 10 floor screw into the nut in the gallery lug. Left (0°): M3 x 12 gallery screw into the column nut.",
          "Middle: the rod clamped to the spider by a nut each side; rod end 1.7 mm and columns 0.5 mm below the tower rim.",
          f"Gallery spigot in the tower top: {fr.CLEAR} mm; frame ring in the gallery seat: {fr.CLEAR_PAINTED} mm (painted)."]),
    View("J4_twist_lock", "J4 lantern floor twist-lock: wide lug locked in the frame ring's groove", 0.0, (-32, 32), (199, 214),
         ["Right (0°): the wide lug in the groove, pulled down onto the groove's lower face by the floor screws.",
          f"Lug in groove: {round(fr.FLOOR_GROOVE[2] - fr.FLOOR_LUG_R, 2)} mm radial, 0.3 mm above; floor in the ring bore: "
          f"{round(fr.RING_BORE - fr.FLOOR_R[1], 2)} mm.", "The glass stands on the floor; the floor's top is the prototype's puck ledge."]),
    View("J5_bayonet", "J5 cap bayonet (prototype): lug locked under the lip, glass stop ring", fr.LOCK_TURN_DEG, (-40, 40), (236, 258),
         [f"Lug under the lip, spigot in the lip: {fr.FIT} mm (unpainted). Lugs 2.0 mm tall; the stop ring holds the glass top."]),
    View("J6_finial", "J6 finial: stem bottoms on the hole floor; M2 screw from inside the cap into the stem's nut", 90.0, (-22, 22), (268, 302),
         [f"Stem in the collar: {fr.CLEAR} mm. The nut's slot faces the side (90°): it is trapped once the stem is in."]),
    View("J7_knob", "J7 knob: D-spigot through the red band, pinned by the M3 screw", 0.0, (18, 56), (34, 70),
         [f"Knob in its pocket: {fr.CLEAR_PAINTED} mm (painted knob). D-spigot in the D-hole: {fr.CLEAR} mm.",
          "Screw from above through the baffle hole, through the spigot's cross-hole, into the captive nut."]),
    View("J8_nameplate", "J8 nameplate: tab through the recess floor, pinned by the M3 screw from below", 0.0, (36, 60), (-1, 30),
         [f"Plate in the recess: {round((fr.NAMEPLATE_SEAT_W - fr.NAMEPLATE_W) / 2, 2)} mm each side (painted plate). Tab in its slot: 0.2 mm."]),
    View("J9_plate", "J9 bottom plate: M3 countersunk screw into the nut in a base boss (ballast washers go over the boss)", 45.0, (24, 58), (-2, 30),
         ["Plate in the rebate: 0.2 mm. The felt covers the screw heads."]),
]


def _plane(angle: float) -> Plane:
    d = fr._dir(angle)
    return Plane(origin=(0, 0, 0), x_dir=(d.X, d.Y, 0), z_dir=(-d.Y, d.X, 0))


def _loops(face: Face, d: Vector) -> list[list[tuple[float, float]]]:
    out = []
    for wire in [face.outer_wire(), *face.inner_wires()]:
        pts = []
        for e in wire.edges():
            n = 1 if e.geom_type.name == "LINE" else max(8, int(e.length / 0.3))
            for i in range(n):
                q = e.position_at(i / n)
                pts.append((q.X * d.X + q.Y * d.Y, q.Z - LIFT))
        out.append(pts)
    return out


def sections(view: View, m: fr.ResinModel):
    """(name, is_hardware, [loops per face]) for every body the cut passes through, inside the window."""
    pl = _plane(view.angle)
    cutter = pl * Rectangle(1000, 1000)
    d = fr._dir(view.angle)
    bodies = [(k, False, v) for k, v in m.parts.items()] + [(k, False, m.extras["led_puck"]) for k in ["led_puck"]] + \
             [(k, True, v) for k, v in m.hardware.items()]
    out = []
    for name, hw, shape in bodies:
        bb = shape.bounding_box()
        if bb.max.Z - LIFT < view.z[0] or bb.min.Z - LIFT > view.z[1]:
            continue
        cut = shape & cutter
        if cut is None:
            continue
        faces = [_loops(f, d) for f in cut.faces()]
        faces = [f for f in faces if any(view.r[0] <= r <= view.r[1] and view.z[0] <= z <= view.z[1]
                                          for r, z in f[0])]
        if faces:
            out.append((name, hw, faces))
    return out


def render(view: View, m: fr.ResinModel, path: Path, width: int = 1600) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    ss = 2
    (r0, r1), (z0, z1) = view.r, view.z
    margin_top, margin_bottom, pad = 90, 60 + 26 * len(view.notes), 30
    k = (width - 2 * pad) / (r1 - r0)
    draw_h = int((z1 - z0) * k)
    W, H = width, draw_h + margin_top + margin_bottom
    dw = int((r1 - r0) * k)
    img = Image.new("RGB", (dw * ss, draw_h * ss), (255, 255, 255))  # the drawing area only (clips the cut)
    X = lambda r: ((r - r0) * k) * ss
    Y = lambda z: ((z1 - z) * k) * ss
    secs = sections(view, m)
    label_at = []
    for name, hw, faces in secs:
        col = HARDWARE_COLOUR if hw else COLOURS.get(name, (150, 150, 150))
        for loops in faces:
            mask = Image.new("L", img.size, 0)
            md = ImageDraw.Draw(mask)
            md.polygon([(X(r), Y(z)) for r, z in loops[0]], fill=255)
            for hole in loops[1:]:
                md.polygon([(X(r), Y(z)) for r, z in hole], fill=0)
            img.paste(col, mask=mask)
            ImageDraw.Draw(img).line([(X(r), Y(z)) for r, z in loops[0] + loops[0][:1]], fill=(20, 20, 20), width=ss)
            for hole in loops[1:]:
                ImageDraw.Draw(img).line([(X(r), Y(z)) for r, z in hole + hole[:1]], fill=(20, 20, 20), width=ss)
        # label: at the visible point of the biggest face nearest the window's middle
        big = max(faces, key=lambda f: len(f[0]))
        pts = [(r, z) for r, z in big[0] if r0 < r < r1 and z0 < z < z1]
        if pts:
            r_c = sum(p[0] for p in pts) / len(pts)
            z_c = sum(p[1] for p in pts) / len(pts)
            label_at.append((name, hw, r_c, z_c))
    sheet = Image.new("RGB", (W, H), (255, 255, 255))
    sheet.paste(img.resize((dw, draw_h), Image.LANCZOS), (pad, margin_top))
    ImageDraw.Draw(sheet).rectangle([pad, margin_top, pad + dw, margin_top + draw_h], outline=(190, 190, 190))
    img = sheet
    dr = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT_B, 26)
    f_lab = ImageFont.truetype(FONT, 17)
    f_note = ImageFont.truetype(FONT, 19)
    dr.text((pad, 18), view.title, fill=(0, 0, 0), font=f_title)
    dr.text((pad, 54), f"Section through the axis at {view.angle:g}° from the front (right of the axis) and "
                       f"{(view.angle + 180) % 360:g}° (left). Heights from the base underside. Hardware in blue.",
            fill=(80, 80, 80), font=f_lab)
    # axis
    if r0 < 0 < r1:
        xa = pad + (0 - r0) * k
        for yy in range(margin_top, margin_top + draw_h, 14):
            dr.line([(xa, yy), (xa, yy + 7)], fill=(120, 120, 120), width=1)
    # labels, spread so they don't pile up
    placed = []
    seen = set()
    for name, hw, r_c, z_c in sorted(label_at, key=lambda t: -t[3]):
        text = fr.PART_NAMES.get(name, name.replace("_", " "))
        if text in seen:
            continue
        seen.add(text)
        x, y = pad + (r_c - r0) * k, margin_top + (z1 - z_c) * k
        tw = dr.textlength(text, font=f_lab)
        tx, ty = min(max(pad + 4, x - tw / 2), W - pad - tw - 4), min(max(margin_top + 4, y - 10), margin_top + draw_h - 24)
        for _ in range(40):
            if all(abs(ty - py) > 20 or tx + tw < px or tx > px + pw for px, py, pw in placed):
                break
            ty += 21
        placed.append((tx, ty, tw))
        dr.rectangle([tx - 3, ty - 1, tx + tw + 3, ty + 19], fill=(255, 255, 255), outline=(150, 150, 150))
        dr.text((tx, ty), text, fill=(20, 60, 160) if hw else (0, 0, 0), font=f_lab)
    # scale bar: 10 mm
    y_sb = margin_top + draw_h + 18
    dr.line([(pad, y_sb), (pad + 10 * k, y_sb)], fill=(0, 0, 0), width=3)
    dr.text((pad + 10 * k + 8, y_sb - 10), "10 mm", fill=(0, 0, 0), font=f_lab)
    for i, n in enumerate(view.notes):
        dr.text((pad, y_sb + 22 + 26 * i), n, fill=(0, 0, 0), font=f_note)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


def render_all(out_dir: Path, m: fr.ResinModel | None = None) -> list[Path]:
    from PIL import Image

    m = m or fr.build()
    files = []
    for v in VIEWS:
        w = 1000 if v.key == "overview" else 1600
        files.append(render(v, m, out_dir / f"section_{v.key}.png", width=w))
    pages = [Image.open(f).convert("RGB") for f in files]
    pages[0].save(out_dir / "sections.pdf", save_all=True, append_images=pages[1:], resolution=150)
    return files
