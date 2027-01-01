"""The Faro build manual for the glue-free resin kit (scripts/resin/manual/build_manual.py): it builds with
nothing past the margins, follows the resin design's steps and hardware, and says nothing about the glued,
sprayed prototype it replaces."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "resin" / "manual" / "build_manual.py"


@pytest.fixture(scope="module")
def manual(tmp_path_factory):
    pytest.importorskip("reportlab")
    spec = importlib.util.spec_from_file_location("faro_build_manual", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["faro_build_manual"] = mod
    spec.loader.exec_module(mod)
    mod.OUT = tmp_path_factory.mktemp("manual") / "manual.pdf"
    mod.JPG = tmp_path_factory.mktemp("jpg")
    mod.main()                      # raises LayoutError if anything runs past a margin or into the footer
    return mod


def test_builds_within_the_margins(manual):
    assert manual.OUT.stat().st_size > 100_000
    assert not manual.PROBLEMS
    assert len(manual.PAGES) == 19


def test_no_glue_spray_or_separate_diffusers(manual):
    assert manual.banned_words() == []
    assert manual.banned_words(["Glue the diffusers in", "spray the clear coat"])   # the check does catch them


def test_follows_the_resin_design(manual):
    from app.cad import faro_resin as fr

    assert len(manual.ASSEMBLY) == len(fr.STEPS)
    rows = manual.hardware_rows()
    assert [r[0] for r in rows] == [h[0] for h in fr.HARDWARE]
    assert [r[2] for r in rows] == [str(h[2]) for h in fr.HARDWARE]
    text = " ".join(manual.TEXT)
    assert fr.ROD_LENGTH == 180 and "180 mm" in text
    for p in fr.PARTS:
        assert fr.PART_NAMES[p["key"]] in text
    for key in manual.FINISH:
        assert key in fr.PART_NAMES
    for page in manual.ZONE_PAGES:                       # every painted part has its unpainted-faces picture
        for key in page:
            assert (manual.IMG / f"04_zones_{key}.png").exists()
            assert manual.unpainted(key)


def test_every_picture_exists(manual):
    src = SCRIPT.read_text()
    import re

    for name in set(re.findall(r'(?:pg\.)?image\("([0-9][^"]+)"', src)):
        assert (manual.IMG / f"{name}.png").exists(), name
