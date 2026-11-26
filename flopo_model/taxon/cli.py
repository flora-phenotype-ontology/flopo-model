"""``flopo-model taxa``: the taxon identifier of each printed name.

    flopo-model taxa names.txt -o taxa.tsv [--wfo-cache wfo-cache.json] [--online]
                     [--wcvp wcvp/wcvp_names.csv] [--bryophyte NAME ...]

Reads one printed name per line. World Flora Online answers come from ``--wfo-cache`` (a JSON cache
written by :func:`flopo_model.taxon.wfo.resolve`); with ``--online`` the names missing from the
cache are sent to the Global Names Verifier and the cache is updated. ``--wcvp`` names Kew's WCVP
names file (pipe-separated) for the IPNI keys. Without either, every name is known by its printed
form. The output has one row per name: the taxon IRI (rule in :mod:`flopo_model.taxon.identity`),
its label, family, WFO and IPNI identifiers.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from flopo_model.taxon import plant_group, wfo
from flopo_model.taxon.identity import TaxonIndex
from flopo_model.taxon.wcvp import TABLE_FIELDS, WCVP_NAMES, Wcvp

FIELDS = ["name", "taxon_iri", "label", "family", "wfo", "ipni", "status"]


def taxon_rows(names: list[str], resolved: dict, wcvp: Wcvp | None = None,
               bryophytes: set[str] | None = None) -> list[dict]:
    """One row per printed name: taxon IRI, label, family, WFO and IPNI identifiers, status."""

    ipni = {}
    if wcvp is not None:
        for name in names:
            r = resolved.get(name)
            match = wcvp.match(name, verified=r.matched if r else "", family=r.family if r else "",
                               wfo_accepted=r.accepted_name if r else "")
            if match.how not in ("none", "ambiguous"):
                ipni[name] = {k: getattr(match, k) for k in TABLE_FIELDS}
    index = TaxonIndex(resolved, ipni, bryophyte_orders=plant_group.orders(),
                       bryophyte_families=plant_group.families())
    rows = []
    for name in names:
        iri = index.taxon(name, "names", bryophyte=True if name in (bryophytes or set()) else None)
        info = index.taxa[iri]
        status = next((entry["status"] for (source, printed), entry in info["names"].items() if printed == name), "")
        rows.append({"name": name, "taxon_iri": iri, "label": info["label"], "family": info["family"],
                     "wfo": info["wfo"], "ipni": info.get("ipni", ""), "status": status})
    return rows


def main(argv: list[str] | None = None) -> None:
    """Command line of ``flopo-model taxa``."""

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", type=Path, help="one printed taxon name per line")
    parser.add_argument("-o", "--out", type=Path, help="TSV output (default: standard output)")
    parser.add_argument("--wfo-cache", type=Path, help="JSON cache of World Flora Online answers")
    parser.add_argument("--online", action="store_true", help="ask the Global Names Verifier for names not in the cache")
    parser.add_argument("--wcvp", type=Path, default=WCVP_NAMES, help="WCVP names file (wcvp_names.csv)")
    parser.add_argument("--bryophyte", action="append", default=[], help="a name that is a moss, liverwort or hornwort")
    args = parser.parse_args(argv)
    names = [line.strip() for line in args.names.read_text(encoding="utf-8").splitlines() if line.strip()]
    resolved = {}
    if args.wfo_cache and args.online:
        resolved = wfo.resolve(names, args.wfo_cache)
    elif args.wfo_cache and args.wfo_cache.exists():
        cache = json.loads(args.wfo_cache.read_text(encoding="utf-8"))
        resolved = {n: wfo.ResolvedName(**cache[n]) for n in names if n in cache}
    wcvp = Wcvp(args.wcvp) if args.wcvp and Path(args.wcvp).exists() else None
    rows = taxon_rows(names, resolved, wcvp, set(args.bryophyte))
    if args.out:
        handle = args.out.open("w", encoding="utf-8", newline="")
    else:
        import sys

        handle = sys.stdout
    writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if args.out:
        handle.close()


if __name__ == "__main__":
    main()
