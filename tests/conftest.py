"""Test settings: the data directory is the small vocabulary of the example (examples/data).

It holds subsets of PO and PATO and of the FLOPO registry, so the tests run offline and without
the large generated tables. It is set before any module of the package is imported, because the
default paths of the package are read at import.

``FLOPO_TEST_DATA_DIR`` names another data directory instead (one with the full ontologies, for
the live reasoner tests; see docs/development.md).
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["FLOPO_DATA_DIR"] = os.environ.get("FLOPO_TEST_DATA_DIR") or str(ROOT / "examples" / "data")
os.environ.pop("FLOPO_ROBOT", None)
