"""Print parts tab: lists the product's print set from its manifest and serves only the listed STL files."""
from __future__ import annotations

import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.services import print_parts as pp


@pytest.fixture()
def docs(tmp_path, monkeypatch):
    d = tmp_path / "resin-print" / "faro"
    (d / "stl").mkdir(parents=True)
    (d / "stl" / "faro_resin_knob.stl").write_bytes(b"solid" + b"\0" * 79 + b"\0\0\0\0")
    (d / "manifest.json").write_text(json.dumps({
        "title": "Faro resin reprint", "stl_tolerance_mm": 0.005, "stl_angular_rad": 0.05, "colours": {"knob": "#c8a45c"},
        "parts": [{"key": "knob", "name": "Knob", "file": "stl/faro_resin_knob.stl", "qty": 1, "size_mm": [20, 7, 20]}],
        "test_pieces": []}))
    (tmp_path / "secret.txt").write_text("no")
    monkeypatch.setattr(pp, "DOCS", tmp_path)
    return tmp_path


def _faro(client: TestClient) -> int:
    return client.post("/api/projects", json={"name": "Faro", "template": "faro"}).json()["id"]


def test_lists_and_serves_the_faro_print_set(client, docs):
    pid = _faro(client)
    sets = client.get(f"/api/projects/{pid}/print-parts").json()["sets"]
    assert len(sets) == 1 and sets[0]["built"]
    part = sets[0]["parts"][0]
    assert part["name"] == "Knob" and part["size_mm"] == [20, 7, 20] and part["qty"] == 1 and part["colour"] == "#c8a45c"
    r = client.get(part["url"])
    assert r.status_code == 200 and r.content.startswith(b"solid")


def test_only_listed_files_are_served(client, docs):
    pid = _faro(client)
    for bad in ("../../secret.txt", "manifest.json", "stl/other.stl"):
        assert client.get(f"/api/projects/{pid}/print-parts/resin/{bad}").status_code == 404
    assert client.get(f"/api/projects/{pid}/print-parts/nope/stl/faro_resin_knob.stl").status_code == 404


def test_unbuilt_set_and_products_without_one(client, tmp_path, monkeypatch):
    monkeypatch.setattr(pp, "DOCS", tmp_path)
    pid = _faro(client)
    sets = client.get(f"/api/projects/{pid}/print-parts").json()["sets"]
    assert sets[0]["built"] is False and sets[0]["parts"] == []
    oid = client.post("/api/projects", json={"name": "Orbit", "template": "orbit"}).json()["id"]
    assert client.get(f"/api/projects/{oid}/print-parts").json()["sets"] == []


def test_real_faro_manifest_matches_the_files():
    """The committed Faro resin set: every listed STL exists, has the stated triangle count and is watertight."""
    folder = pp.DOCS / "resin-print" / "faro"
    man_file = folder / "manifest.json"
    if not man_file.exists():
        pytest.skip("resin print set not built")
    man = json.loads(man_file.read_text())
    assert len(man["parts"]) == 15
    for p in man["parts"] + man["test_pieces"]:
        f = folder / p["file"]
        data = f.read_bytes()
        n = int.from_bytes(data[80:84], "little")
        assert len(data) == 84 + 50 * n, p["file"]
        if "triangles" in p:
            assert n == p["triangles"]
        # watertight: after merging identical vertices every edge is shared by exactly two triangles, once in each
        # direction (no gaps, holes, cracks or flipped triangles), and the enclosed volume matches the CAD's
        rec = np.frombuffer(data[84:], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
        _, inv = np.unique(rec["v"].reshape(-1, 3), axis=0, return_inverse=True)
        T = inv.reshape(-1, 3).astype(np.int64)
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        base = int(T.max()) + 1
        _, directed = np.unique(e[:, 0] * base + e[:, 1], return_counts=True)
        s_ = np.sort(e, axis=1)
        _, undirected = np.unique(s_[:, 0] * base + s_[:, 1], return_counts=True)
        assert (undirected == 2).all() and (directed == 1).all(), p["file"]
        tri = rec["v"].astype(np.float64)
        vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6000
        assert abs(vol - p["volume_ml"]) < 0.1 + 0.002 * p["volume_ml"], p["file"]
