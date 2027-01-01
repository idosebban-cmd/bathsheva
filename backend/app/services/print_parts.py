"""Print parts tab: the product's 3D-print sets (docs/<folder>/manifest.json and its STL files).

The files are the ones that go to the printer, written by the product's print-set build script (Faro:
scripts/build_resin_print.py). Nothing here builds geometry; it reads the manifest and serves the files."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.products import product_for

DOCS = Path(__file__).resolve().parents[3] / "docs"


class PrintPartsError(Exception):
    pass


def _folder(rel: str) -> Path:
    return DOCS / rel


def print_sets(project) -> list[dict[str, Any]]:
    """Every print set of the project's product, with its parts and test pieces (a missing manifest is reported,
    not raised, so the tab can say the set hasn't been built)."""
    prod = product_for(project)
    out = []
    for key, rel in (prod.print_sets if prod else ()):
        man_file = _folder(rel) / "manifest.json"
        if not man_file.exists():
            out.append(dict(key=key, title=key, built=False, folder=f"docs/{rel}", parts=[], test_pieces=[]))
            continue
        man = json.loads(man_file.read_text())
        colours = man.get("colours", {})

        def row(p: dict[str, Any]) -> dict[str, Any]:
            f = _folder(rel) / p["file"]
            return dict(key=p.get("key", ""), name=p["name"], file=p["file"], qty=p.get("qty", 1),
                        size_mm=p["size_mm"], volume_ml=p.get("volume_ml"), resin=p.get("resin"), paint=p.get("paint"),
                        triangles=p.get("triangles"), dev_max_mm=p.get("dev_max_mm"),
                        colour=colours.get(p.get("key", ""), "#b9b4a8"),
                        bytes=f.stat().st_size if f.exists() else None,
                        url=f"/api/projects/{project.id}/print-parts/{key}/{p['file']}")

        out.append(dict(key=key, title=man.get("title", key), built=True, folder=f"docs/{rel}",
                        stl_tolerance_mm=man.get("stl_tolerance_mm"), stl_angular_rad=man.get("stl_angular_rad"),
                        parts=[row(p) for p in man.get("parts", [])],
                        test_pieces=[row(p) for p in man.get("test_pieces", [])]))
    return out


def stl_path(project, set_key: str, file: str) -> Path:
    """The STL file of one part, only if the set's manifest lists it (no other path can be reached)."""
    prod = product_for(project)
    sets = dict(prod.print_sets) if prod else {}
    if set_key not in sets:
        raise PrintPartsError(f"No print set {set_key!r}")
    man_file = _folder(sets[set_key]) / "manifest.json"
    if not man_file.exists():
        raise PrintPartsError("This print set hasn't been built")
    man = json.loads(man_file.read_text())
    files = {p["file"] for p in man.get("parts", []) + man.get("test_pieces", [])}
    if file not in files:
        raise PrintPartsError(f"No part file {file!r} in this set")
    path = _folder(sets[set_key]) / file
    if not path.exists():
        raise PrintPartsError(f"{file} is listed but missing")
    return path
