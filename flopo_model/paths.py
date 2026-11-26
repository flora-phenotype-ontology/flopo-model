"""Where the data files of the model are found.

The code names every data file by a path relative to a data directory, in the layout of the
FLOPO ontology repository: ``config/<table>.tsv``, ``ont/<ontology>.obo``, ``ontology/<file>``
and ``shapes/<file>``. :func:`data_file` looks for such a path in this order:

1. the directory named by the environment variable ``FLOPO_DATA_DIR``;
2. the current working directory;
3. the data shipped with the package (``flopo_model/data/``): the small tables, the shapes and
   the annotation model.

The large generated tables (the FLOPO identifier registry, the allowed part-quality pairs) and the
source ontologies (PO, PATO, FLOPO) are not shipped; ``docs/reference.md`` says how to get them.
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DATA = Path(__file__).resolve().with_name("data")
ENVIRONMENT = "FLOPO_DATA_DIR"


def data_dirs() -> list[Path]:
    """The directories searched by :func:`data_file`, in order."""

    dirs = []
    configured = os.environ.get(ENVIRONMENT)
    if configured:
        dirs.append(Path(configured))
    dirs.append(Path.cwd())
    dirs.append(PACKAGE_DATA)
    return dirs


def data_file(relative: str | Path) -> Path:
    """The first existing file for ``relative`` in :func:`data_dirs`.

    When no directory has it, the path under ``FLOPO_DATA_DIR`` (or under the current directory
    when the variable is not set) is returned, so that an error names the place where the file
    was expected.
    """

    relative = Path(relative)
    if relative.is_absolute():
        return relative
    for directory in data_dirs():
        candidate = directory / relative
        if candidate.exists():
            return candidate
    return data_dirs()[0] / relative
