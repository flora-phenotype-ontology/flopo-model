"""Deterministic lookup of PO and PATO labels and synonyms in the lexicon tables."""

from __future__ import annotations

import csv
import difflib
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from flopo_model.paths import data_file


def canonical_curie(value: str) -> str:
    """``PO:0000001`` -> ``PO_0000001`` for PO, PATO and FLOPO; other values unchanged."""

    value = (value or "").strip()
    if re.match(r"^(?:PO|PATO|FLOPO):\d+$", value):
        return value.replace(":", "_", 1)
    return value


def _quoted_value(line: str) -> str:
    match = re.search(r'"((?:\\.|[^"\\])*)"', line)
    if not match:
        return ""
    return match.group(1).replace('\\"', '"').replace("\\n", " ")


def _clean_obo_synonym(value: str) -> str:
    """Remove PO-style editorial scope notes embedded in synonym literals.

    Current PO serializations contain forms such as ``capitulum (exact)`` and
    ``capitula (exact, plural)`` while also carrying the formal OBO synonym
    scope after the quoted literal.  The parenthetical text is curation
    metadata, not part of the botanical surface form.
    """
    return re.sub(
        r"\s+\((?=[^)]*\b(?:exact|broad|narrow|related)\b)[^)]*\)$",
        "",
        value,
        flags=re.IGNORECASE,
    ).strip()


def load_obo_metadata(path: Path) -> dict[str, dict]:
    """Read only the small subset of OBO metadata needed for retrieval."""
    out: dict[str, dict] = {}
    stanza: dict | None = None

    def finish() -> None:
        nonlocal stanza
        if stanza and stanza.get("id"):
            out[canonical_curie(stanza["id"])] = stanza
        stanza = None

    with Path(path).open(encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line == "[Term]":
                finish()
                stanza = {
                    "synonyms": [],
                    "synonym_scopes": [],
                    "parents": [],
                    "subsets": [],
                    "deprecated": False,
                }
                continue
            if line.startswith("["):
                finish()
                continue
            if stanza is None:
                continue
            if line.startswith("id: "):
                stanza["id"] = line[4:].strip()
            elif line.startswith("name: "):
                stanza["label"] = line[6:].strip()
            elif line.startswith("namespace: "):
                stanza["namespace"] = line[11:].strip()
            elif line.startswith("subset: "):
                stanza["subsets"].append(line[8:].strip())
            elif line.startswith("def: "):
                stanza["definition"] = _quoted_value(line)
            elif line.startswith("synonym: "):
                language_match = re.search(
                    r'"\s+(?:EXACT|BROAD|NARROW|RELATED)\s+'
                    r"([A-Za-z][A-Za-z_-]*)\s+\[",
                    line,
                )
                if language_match and language_match.group(1).casefold() not in {
                    "en",
                    "english",
                }:
                    continue
                synonym = _clean_obo_synonym(_quoted_value(line))
                if synonym:
                    stanza["synonyms"].append(synonym)
                    scope_match = re.search(r'"\s+(EXACT|BROAD|NARROW|RELATED)\b', line)
                    stanza["synonym_scopes"].append(
                        (synonym, scope_match.group(1) if scope_match else "RELATED")
                    )
            elif line.startswith("is_a: "):
                stanza["parents"].append(canonical_curie(line[6:].split()[0]))
            elif line == "is_obsolete: true":
                stanza["deprecated"] = True
        finish()
    return out


@dataclass
class Lexicon:
    """Labels and synonyms of one ontology, with exact and conservative fuzzy lookup."""

    label_to_id: dict[str, str]       # lowercased label/synonym -> id
    id_to_label: dict[str, str]       # id -> primary label
    all_labels: list[str]             # lowercased labels for fuzzy matching
    label_overrides: dict[str, str] | None = None

    @classmethod
    def load(cls, path: Path, label_overrides: dict[str, str] | None = None) -> "Lexicon":
        """Read a lexicon TSV (``id``, ``label``, ``synonyms``); ``label_overrides`` maps a label to another id."""

        label_to_id: dict[str, str] = {}
        id_to_label: dict[str, str] = {}
        primary_labels: set[str] = set()
        with Path(path).open(newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                tid, label = row["id"], row["label"]
                id_to_label[tid] = label
                # A preferred label must outrank the same string used as another class's synonym.
                label_to_id[label.lower()] = tid
                primary_labels.add(label.lower())
                for syn in (row.get("synonyms") or "").split("|"):
                    if syn:
                        label_to_id.setdefault(syn.lower(), tid)
        overrides: dict[str, str] = {}
        for label, target_id in (label_overrides or {}).items():
            key = label.strip().lower()
            if target_id and target_id in id_to_label:
                label_to_id[key] = target_id
                overrides[key] = target_id
            elif key not in primary_labels:
                label_to_id.pop(key, None)
                overrides[key] = ""
        return cls(label_to_id, id_to_label, list(label_to_id), overrides)

    def ground(self, label: str, fuzzy_cutoff: float = 0.92) -> str | None:
        """Return the id for a label: exact (label/synonym) then conservative fuzzy fallback."""
        if not label:
            return None
        key = label.strip().lower()
        if key in (self.label_overrides or {}):
            override = (self.label_overrides or {}).get(key)
            return override if override and override in self.id_to_label else None
        if key in self.label_to_id:
            return self.label_to_id[key]
        # Try singular/plural and hyphen variants cheaply before fuzzy.
        for variant in (key.rstrip("s"), key.replace("-", " "), key.replace(" ", "-")):
            if variant in (self.label_overrides or {}):
                override = (self.label_overrides or {}).get(variant)
                return override if override and override in self.id_to_label else None
            if variant in self.label_to_id:
                return self.label_to_id[variant]
        match = difflib.get_close_matches(key, self.all_labels, n=1, cutoff=fuzzy_cutoff)
        return self.label_to_id[match[0]] if match else None

    def candidates(self, label: str, k: int = 8) -> list[tuple[str, str]]:
        """Top-k (id, label) candidates for a label (for the Graph-RAG grounding strategy)."""
        key = (label or "").strip().lower()
        names = difflib.get_close_matches(key, self.all_labels, n=k, cutoff=0.5)
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        for nm in names:
            tid = self.label_to_id[nm]
            if tid not in seen:
                seen.add(tid)
                out.append((tid, self.id_to_label.get(tid, nm)))
        return out


def _scoped_synonym_overrides(obo_path: str) -> dict[str, str]:
    """Block non-equivalent OBO synonyms unless the same form is also explicitly EXACT."""
    scopes: dict[str, set[str]] = {}
    path = Path(obo_path)
    if not path.exists():
        return {}
    for metadata in load_obo_metadata(path).values():
        for synonym, scope in metadata.get("synonym_scopes", ()):
            scopes.setdefault(synonym.strip().lower(), set()).add(scope)
    return {
        synonym: ""
        for synonym, synonym_scopes in scopes.items()
        if "EXACT" not in synonym_scopes
    }


@lru_cache(maxsize=4)
def load_lexicons(
    po_path: str = str(data_file("config/po_lexicon.tsv")),
    pato_path: str = str(data_file("config/pato_lexicon.tsv")),
    po_obo_path: str = str(data_file("ont/plant_ontology.obo")),
    pato_obo_path: str = str(data_file("ont/quality.obo")),
) -> tuple[Lexicon, Lexicon]:
    """The PO and PATO lexicons, with non-exact OBO synonyms and known homonyms blocked."""

    po_overrides = _scoped_synonym_overrides(po_obo_path)
    pato_overrides = _scoped_synonym_overrides(pato_obo_path)
    pato_overrides.update({
        # In plant morphology, attenuated/atténué means tapering to a slender point
        # (PATO:attenuate), not pathogen reduced virulence. PATO has "attenuated" as
        # a synonym for reduced virulence, so deterministic grounding needs this guard.
        "attenuated": "PATO_0001982",
        "attenuate": "PATO_0001982",
        "attenué": "PATO_0001982",
        "atténuée": "PATO_0001982",
        "atténués": "PATO_0001982",
        "atténuées": "PATO_0001982",
        # PATO explicitly marks palmate as a RELATED synonym of digitate.  Do not collapse the
        # broader leaf term to digitate during deterministic exact grounding.
        "palmate": "",
        # PATO:0000455 has the preferred label ``pubescent`` but denotes the onset of sexual
        # puberty. Botanical pubescence is the pilosity quality PATO:0001320, whose definition is
        # coverage by short hairs or soft down. Never let the lexical homonym ground a plant trait
        # to a maturity quality.
        "pubescent": "PATO_0001320",
        "pubescence": "PATO_0001320",
        "downy": "PATO_0001320",
    })
    return Lexicon.load(Path(po_path), po_overrides), Lexicon.load(Path(pato_path), pato_overrides)

