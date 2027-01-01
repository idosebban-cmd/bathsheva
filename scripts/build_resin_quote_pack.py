"""Build the Faro prototype kit quote pack (docs/resin-print/faro/quote-pack/) from the resin reprint design.

    backend/.venv/bin/python scripts/build_resin_quote_pack.py

Run scripts/build_resin_print.py first if the resin STLs have changed. See app/factory/faro_resin_pack.py."""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.factory import faro_resin_pack as qp  # noqa: E402

if __name__ == "__main__":
    t = time.time()
    path = qp.build(log=lambda s: print(f"{time.time() - t:5.0f}s  {s}", flush=True))
    print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB) in {time.time() - t:.0f}s")
