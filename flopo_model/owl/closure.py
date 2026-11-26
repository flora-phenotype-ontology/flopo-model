"""The classification closure: FLOPO, PO, PATO and the plant GO import merged for ELK.

The PO and PATO releases declare imports whose closure brings in large animal-oriented GO and
UBERON modules. They are not needed to classify plant phenotypes. This module removes only the
import declarations, merges the local FLOPO, PO, PATO and pinned plant-GO axioms with ROBOT, and
returns the merged file. The reasoner checks (:mod:`flopo_model.verify.annotation_class_check`)
classify annotation classes together with it.

Taken from the release tooling of the FLOPO ontology repository; the release classification itself
stays there.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from rdflib import OWL, Graph

from flopo_model.owl.io import _robot_command as _configured_robot


def obo_without_imports(text: str) -> str:
    """Remove OBO import header clauses while preserving every local ontology stanza."""

    return "".join(
        line for line in text.splitlines(keepends=True) if not line.startswith("import: ")
    )


def _robot_command(configured: str | None = None) -> list[str]:
    """The ROBOT command: ``configured``, else ``FLOPO_ROBOT``, ``robot`` on PATH or ``ROBOT_JAR``."""

    if configured:
        return [configured]
    return _configured_robot()


def _run(command: list[str]) -> None:
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode:
        detail = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"ROBOT command failed ({completed.returncode}): {detail}")


def prepare_classification_input(
    source: Graph,
    work: Path,
    po_path: Path,
    pato_path: Path,
    go_path: Path,
    robot_command: list[str],
) -> Path:
    """Build the controlled offline closure shared by release and candidate checks."""
    local_source = Graph()
    for triple in source:
        if triple[1] != OWL.imports:
            local_source.add(triple)
    source_local_path = work / "flopo-local.owl"
    local_source.serialize(source_local_path.as_posix(), format="xml")

    converted_inputs: list[Path] = []
    for name, ontology_path in (("po", po_path), ("pato", pato_path)):
        local_obo = work / f"{name}-local.obo"
        local_obo.write_text(
            obo_without_imports(ontology_path.read_text(encoding="utf-8")),
            encoding="utf-8",
        )
        converted = work / f"{name}-local.owl"
        _run(
            [
                *robot_command,
                "convert",
                "--input",
                str(local_obo),
                "--output",
                str(converted),
            ]
        )
        converted_inputs.append(converted)

    merged = work / "flopo-classification-input.owl"
    _run(
        [
            *robot_command,
            "merge",
            "--input",
            str(source_local_path),
            "--input",
            str(converted_inputs[0]),
            "--input",
            str(converted_inputs[1]),
            "--input",
            str(go_path),
            "--output",
            str(merged),
        ]
    )
    return merged
