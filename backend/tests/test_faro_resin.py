"""Faro resin reprint (app/cad/faro_resin.py): the assembled lamp has no clashes, every screw can be reached in
assembly order, the parts slide into place, the tie rod ends below the tower rim, light gets out only through the
windows and the lantern, and the exported meshes stay within the STL tolerance."""
from __future__ import annotations

import numpy as np
import pytest

from app.cad import faro_resin as fr


@pytest.fixture(scope="module")
def m():
    return fr.build()


def test_parts_and_hardware(m):
    assert set(m.parts) == {p["key"] for p in fr.PARTS} == set(fr.PART_NAMES)
    for k, s in m.parts.items():
        assert s.is_valid, k
        assert len(s.solids()) == 1, k
    used = {n for st in fr.STEPS for n in st["present"]}
    assert used <= set(m.parts)
    assert [st["n"] for st in fr.STEPS] == list(range(1, len(fr.STEPS) + 1))


def test_no_clashes(m):
    assert fr.clash_check(m) == []


def test_screwdriver_access_in_assembly_order(m):
    res = fr.access_check(m)
    tooled = {t[0] for st in fr.STEPS for t in st["tools"]}
    assert {r["fastener"] for r in res} == tooled
    assert all(r["clear"] for r in res), [r for r in res if not r["clear"]]


def test_parts_slide_into_place(m):
    res = fr.sweep_checks(m, coarse=4.0)
    assert res and all(r["clear"] for r in res), [r for r in res if not r["clear"]]


def test_rod_ends_below_the_tower_rim(m):
    r = fr.rod_clearances(m)
    assert r["rod_end_below_rim"] > 0.5
    assert r["top_nut_below_rim"] > 0.5
    assert r["columns_below_rim"] > 0.0
    assert r["rod_end_to_lantern_floor"] > 3.0
    assert r["rod_end_to_led_puck"] > 3.0
    assert r["rod_bottom_to_plate"] > 3.0
    assert r["rod_thread_past_nyloc"] >= 1.0  # a full thread through the nylon
    assert r["rod_thread_past_top_nut"] >= 1.0


def test_former_slots_are_cut(m):
    """The helical row of slots that holds the fairy lights."""
    f = m.parts["light_former"]
    z0, z1 = fr.FORMER_Z
    plain = np.pi * (fr.FORMER_R ** 2 - fr.FORMER_BORE ** 2) * (z1 - z0)
    assert f.volume < plain - 400


def test_light_gets_out_only_through_the_windows_and_lantern(m):
    res = fr.light_check(m, n_dirs=250, leds=4)
    assert res["leak_count"] == 0, res["leaks"][:5]
    assert res["window"] > 0 and res["lantern"] > 0


@pytest.mark.parametrize("key", ["band_red", "knob", "finial", "lantern_floor"])
def test_stl_within_tolerance(m, key):
    rm = fr.refined_mesh(fr.print_pose(key, m.parts[key]))
    rep = fr.mesh_report(rm)
    assert rep["over_tolerance"] == 0 and rep["dev_max"] <= fr.STL_TOLERANCE + 1e-4
    assert rep["open_edges"] == 0 and rep["non_manifold_edges"] == 0


def test_print_pose_sits_on_the_bed(m):
    s = fr.print_pose("tower", m.parts["tower"])
    bb = s.bounding_box()
    assert abs(bb.min.Z) < 1e-6 and abs((bb.min.X + bb.max.X) / 2) < 0.5


def test_test_pieces_cover_every_joint(m):
    tp = fr.test_pieces(m)
    assert len(tp) == 9
    for name, bodies in tp.items():
        for body, s in bodies.items():
            assert s.volume > 50, (name, body)
