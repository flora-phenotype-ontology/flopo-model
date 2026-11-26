"""The ``flopo-model`` command: one entry point for the steps of the model.

    flopo-model [--data-dir DIR] COMMAND [ARGS...]

``--data-dir`` sets ``FLOPO_DATA_DIR`` (see :mod:`flopo_model.paths`) before the step is loaded.
``flopo-model COMMAND --help`` shows the options of a step. docs/usage.md describes every command
with a worked example.
"""

from __future__ import annotations

import importlib
import os
import sys

# command -> (module, help line); every module has a main() that reads sys.argv
COMMANDS: dict[str, tuple[str, str]] = {
    "check": ("flopo_model.verify.data_model", "data-model check of an annotation file (schema, provenance, pattern rules)"),
    "gate": ("flopo_model.verify.gates", "set the gate status (accepted, review, blocked) of every assertion"),
    "missing-bearers": ("flopo_model.verify.missing_bearers", "route statements whose plant part was not found"),
    "shapes": ("flopo_model.verify.shapes", "ShEx shapes and SPARQL rules of the patterns on the record RDF"),
    "class-check": ("flopo_model.verify.annotation_class_check", "reasoner checks (ELK; HermiT with --complete); needs ROBOT"),
    "to-rdf": ("flopo_model.rdf.records", "annotated records as plain RDF (fb:TraitRecord)"),
    "to-owl": ("flopo_model.owl.annotation_extension", "annotation classes (FAC_) as an OWL module"),
    "assertions": ("flopo_model.owl.assertions", "source-scoped OWL module: statements, taxon axioms, provenance"),
    "load-db": ("flopo_model.db.load", "load an annotation file into a new SQLite database"),
    "registry": ("flopo_model.ids.registry", "FLOPO identifier registry from flopo.owl"),
    "combinations": ("flopo_model.ids.combinations", "seed table of allowed part-quality pairs from the registry"),
    "taxa": ("flopo_model.taxon.cli", "taxon identifiers of printed names (WFO cache, WCVP)"),
}


def usage() -> str:
    """The help text listing every command."""

    width = max(map(len, COMMANDS))
    lines = [__doc__.strip(), "", "Commands:"]
    lines += [f"  {name:<{width}}  {text}" for name, (_module, text) in COMMANDS.items()]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    """Run one command of the model."""

    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--data-dir":
        if len(args) < 2:
            raise SystemExit("--data-dir needs a directory")
        os.environ["FLOPO_DATA_DIR"] = args[1]
        args = args[2:]
    elif args and args[0].startswith("--data-dir="):
        os.environ["FLOPO_DATA_DIR"] = args[0].split("=", 1)[1]
        args = args[1:]
    if not args or args[0] in {"-h", "--help", "help"}:
        print(usage())
        return
    command, rest = args[0], args[1:]
    if command not in COMMANDS:
        print(usage(), file=sys.stderr)
        raise SystemExit(f"unknown command: {command}")
    module = importlib.import_module(COMMANDS[command][0])
    sys.argv = [f"flopo-model {command}", *rest]
    module.main()


if __name__ == "__main__":
    main()
