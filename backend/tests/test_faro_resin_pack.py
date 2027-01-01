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
    hw = rows[rows.index(["Hardware (bought in)", "Size", "Qty per kit", "Where"]) + 1:]
    assert len(hw) == len(fr.HARDWARE)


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
