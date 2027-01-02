"""Faro prototype kit quote pack (app/factory/faro_resin_pack.py, docs/resin-print/faro/quote-pack)."""
from __future__ import annotations

import csv
import io
import re
import zipfile

import pytest

from app.cad import faro_resin as fr
from app.factory import faro_resin_pack as qp


@pytest.fixture(scope="module")
def pack():
    path = qp.OUT / qp.ZIP_NAME
    if not path.exists():
        pytest.skip("quote pack not built (scripts/build_resin_quote_pack.py)")
    return zipfile.ZipFile(path)


def test_pack_has_a_step_and_drawing_per_part_and_the_assembly(pack):
    names = set(pack.namelist())
    pn = qp.part_numbers()
    for p in fr.PARTS:
        k = p["key"]
        assert f"Faro_prototype_kit/step/{pn[k]}_{k}.step" in names
        assert f"Faro_prototype_kit/drawings/{pn[k]}_{k}.pdf" in names
        assert f"Faro_prototype_kit/stl/faro_resin_{k}.stl" in names
    for f in ("step/Faro_prototype_kit_assembled.step", "parts-list.csv", "rfq.pdf", "rfq.md"):
        assert f"Faro_prototype_kit/{f}" in names
    for n in names:
        if n.endswith(".pdf"):
            assert pack.read(n).startswith(b"%PDF")
        if n.endswith(".step"):
            assert b"ISO-10303-21" in pack.read(n)[:200]


def test_parts_list_marks_the_material_options(pack):
    rows = list(csv.reader(io.StringIO(pack.read("Faro_prototype_kit/parts-list.csv").decode())))
    parts = {r[1]: r for r in rows[1:16]}
    assert len(parts) == 15
    for k in qp.BRASS_PARTS:
        assert qp.BRASS_MARK in parts[fr.PART_NAMES[k]][3]
    assert qp.GLASS_MARK in parts["Lantern glass"][3]
    others = set(fr.PART_NAMES) - set(qp.BRASS_PARTS) - set(qp.GLASS_PARTS)
    assert all("preferred" not in parts[fr.PART_NAMES[k]][3] for k in others)
    i = rows.index(["Hardware (please quote and supply with the kit)", "Size", "Qty per kit", "Where"])
    j = rows.index(["Supplied by us (not in your quote)", "Size", "Qty per kit", "Where"])
    quoted, ours = [r for r in rows[i + 1:j] if r], rows[j + 1:]
    assert len(quoted) + len(ours) == len(fr.HARDWARE)
    assert {r[0].split(",")[0] for r in ours} == {"USB copper-wire fairy lights", "Battery LED puck light",
                                                  "Self-adhesive felt"}
    rod = next(r for r in quoted if r[0].startswith("Threaded rod"))
    assert f"cut to {fr.ROD_LENGTH} mm" in rod[1]


def test_resin_parts_go_out_primed_not_painted(pack):
    """We paint the kit ourselves: no colours, gloss levels or clear coats go to the supplier."""
    rfq = pack.read("Faro_prototype_kit/rfq.md").decode()
    csv_ = pack.read("Faro_prototype_kit/parts-list.csv").decode()
    for text in (rfq, csv_):
        low = re.sub(r"no (paint (or|and) )?(no )?clear coat", "", text.lower())   # saying there is none is fine
        for word in ("gloss", "clear coat", "ral ", "#f9f2e1", "#8a1c15", "#121212", "oxblood", "cream #", "satin black",
                     "matte black"):
            assert word not in low, word
    assert "primed only" in rfq and "test fit" in rfq.lower() and "disassembled" in rfq
    assert "1.6 mm" in rfq                                                   # the railing flagged as fragile
    assert "FARO letters black" in rfq                                       # real brass nameplate filled by them
    for k in ("base", "band_cream", "band_red", "tower", "cap"):
        assert qp.MATERIALS[k][1].startswith("Sanded smooth and primed")


def test_no_costs_go_to_suppliers(pack):
    for n in pack.namelist():
        if n.endswith((".md", ".csv")):
            assert not re.search(r"£\s?\d", pack.read(n).decode()), n


def test_fits_are_found_and_classified():
    """The knob's D-spigot fit and its heel against the red band come out of the assembled section."""
    m = fr.build()
    pv = qp.part_views(m, "knob")
    mates = {(f.mate, f.painted) for f in pv.fits_a}
    assert ("band_red", False) in mates
    spigot = [f for f in pv.fits_a if f.mate == "band_red" and f.kind == "cyl"]
    assert spigot and abs(2 * spigot[0].size - 7.0) < 0.05 and abs(spigot[0].gap - fr.CLEAR) < 0.03


def test_email_pack_is_small_and_says_stls_on_request(pack):
    path = qp.OUT / qp.EMAIL_ZIP_NAME
    assert path.exists(), "email-sized zip not built"
    assert path.stat().st_size < qp.EMAIL_ZIP_MAX_MB * 1e6
    email = zipfile.ZipFile(path)
    names = email.namelist()
    assert not any("/stl/" in n or "/test-pieces/" in n for n in names)
    assert set(names) == {n for n in pack.namelist() if "/stl/" not in n and "/test-pieces/" not in n}
    rfq = email.read("Faro_prototype_kit/rfq.md").decode()
    assert "available on request" in rfq and "stl/:" not in rfq and "test-pieces/:" not in rfq
    assert "stl/:" in pack.read("Faro_prototype_kit/rfq.md").decode()


def test_no_personal_details_and_shared_test_fit_advice(pack):
    rfq = pack.read("Faro_prototype_kit/rfq.md").decode()
    assert qp.CONTACT_LINE in rfq
    for placeholder in ("[YOUR NAME]", "[EMAIL]", "[PHONE]", "[DELIVERY ADDRESS]", "@"):
        assert placeholder not in rfq
    assert f"{fr.ROD_BELOW_FOOT:.1f} mm of rod" in rfq and f"{fr.ROD_UNDER_RIM:.1f} mm" in rfq   # step 2, as the manual
    assert "spigot ring" in rfq and "two fingers" in rfq                                        # step 8
    assert "leave it out until step 8" in rfq                                                   # step 3


def test_tower_and_cap_insides_primed_only():
    for k in ("tower", "cap"):
        text = qp.unpainted_text(k)
        assert "black" not in text.lower() and "primed only" in text
