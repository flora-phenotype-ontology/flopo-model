"""Resolve printed taxon names to accepted World Flora Online taxa (via Global Names Verifier).

Each source spells names as printed (Collenette 1985: "Acacia tortilis"; NCVC 2024: "Vachellia
tortilis").  To merge sources per taxon, every printed name is verified against the WFO Plant List
(GNV data source 196) and keyed by the *accepted* WFO record.  The FLOPO taxon IRI is
``http://phenomebrowser.net/flopo/taxon/<accepted wfo id>`` (version suffix dropped); a name that
WFO does not know gets ``taxon/name/<slug>`` and keeps its printed spelling.

Results are cached in a JSON file so a rebuild makes no network calls. ``resolve`` takes an
``opener`` (default ``urllib.request.urlopen``) so that tests run without the network.

The extraction pipeline also asks a language model to repair names that OCR misread; that step
is not part of this package.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

GNV = "https://verifier.globalnames.org/api/v1/verifications"
WFO_SOURCE = 196
TAXON_NS = "http://phenomebrowser.net/flopo/taxon/"
_RANKS = {"family", "genus", "species", "subspecies", "variety", "form"}
_VERSION_RE = re.compile(r"-\d{4}-\d{2}$")


@dataclass
class ResolvedName:
    """The World Flora Online answer for a printed name, with the taxon IRI it gives."""

    name: str
    match_type: str = "NoMatch"
    status: str = ""
    matched: str = ""
    accepted_name: str = ""
    accepted_authorship: str = ""
    wfo_id: str = ""
    accepted_wfo_id: str = ""
    family: str = ""
    order: str = ""

    @property
    def taxon_iri(self) -> str:
        """The taxon IRI: the accepted WFO id, or the printed name when WFO has none."""

        if self.accepted_wfo_id:
            return TAXON_NS + self.accepted_wfo_id
        slug = re.sub(r"[^A-Za-z0-9]+", "_", self.name).strip("_")
        return TAXON_NS + "name/" + slug

    @property
    def label(self) -> str:
        """The accepted name, or the printed name when there is none."""

        return self.accepted_name or self.name


def clean_name(name: str) -> str:
    """Drop OCR noise and field-guide qualifiers that GNV cannot verify ("sp. nov. aff.")."""

    name = re.sub(r"\s+", " ", name).strip()
    name = re.sub(r"\b(?:sp\.\s*nov\.|aff\.|cf\.)\s*", "", name)
    name = re.sub(r"\bssp\.", "subsp.", name)
    return name.strip()


def _parse(result: dict, name: str) -> ResolvedName:
    best = result.get("bestResult") or {}
    resolved = ResolvedName(name=name, match_type=result.get("matchType", "NoMatch"))
    if not best:
        return resolved
    ranks = (best.get("classificationRanks") or "").split("|")
    path = (best.get("classificationPath") or "").split("|")
    lineage = dict(zip(ranks, path))
    current = best.get("currentName") or ""
    accepted = best.get("currentCanonicalSimple") or best.get("matchedCanonicalSimple") or ""
    resolved.status = best.get("taxonomicStatus", "")
    resolved.matched = best.get("matchedCanonicalSimple", "")
    resolved.accepted_name = accepted
    resolved.accepted_authorship = current[len(accepted) :].strip() if current.startswith(accepted) else ""
    resolved.wfo_id = _VERSION_RE.sub("", best.get("recordId", ""))
    resolved.accepted_wfo_id = _VERSION_RE.sub("", best.get("currentRecordId", ""))
    resolved.family = lineage.get("family", "")
    resolved.order = lineage.get("order", "")
    # A match only at genus level ("Barleria sp.") is not a species identity.
    if resolved.match_type in {"PartialExact", "PartialFuzzy"} and len(accepted.split()) < len(
        clean_name(name).split()[:2]
    ):
        resolved.accepted_wfo_id = ""
    return resolved


def resolve(names: list[str], cache_path: Path, batch: int = 200, opener=None) -> dict[str, ResolvedName]:
    """Resolve ``names`` against WFO through the Global Names Verifier, with a JSON cache.

    Only names missing from the cache are sent. ``opener(request, timeout=...)`` returns a
    response with ``read()``; the default is :func:`urllib.request.urlopen`."""

    opener = opener or urllib.request.urlopen
    cache: dict[str, dict] = {}
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    todo = sorted({n for n in names if n and n not in cache})
    for start in range(0, len(todo), batch):
        chunk = todo[start : start + batch]
        payload = json.dumps(
            {
                "nameStrings": [clean_name(n) for n in chunk],
                "dataSources": [WFO_SOURCE],
                "withCapitalization": True,
            }
        ).encode("utf-8")
        request = urllib.request.Request(GNV, data=payload, headers={"Content-Type": "application/json"})
        with opener(request, timeout=120) as response:
            results = json.loads(response.read().decode("utf-8")).get("names", [])
        for name, result in zip(chunk, results):
            cache[name] = asdict(_parse(result, name))
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return {n: ResolvedName(**cache[n]) for n in names if n in cache}
