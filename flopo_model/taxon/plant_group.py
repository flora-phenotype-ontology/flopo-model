"""Whether a description is one of a moss, liverwort or hornwort.

A name can be that of a moss and of a flowering plant (Girgensohnia), and floras describe mosses
with the words of vascular plants. The taxon identity (:mod:`flopo_model.taxon.identity`) uses
:func:`group` so that a moss is not matched to the checklist of vascular plants. The families and
orders are in ``config/bryophyte_families.tsv``.

Taken from the bryophyte pass of the extraction pipeline, which also replaces vascular-plant parts
by the moss parts of the Plant Ontology; that pass is not part of this package.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from flopo_model.paths import data_file

FAMILIES = data_file("config/bryophyte_families.tsv")


# Words of a moss or liverwort description. One of the first group is enough; of the second,
# two are needed: a pitcher plant has a peristome, a eucalypt a calyptra, a grass setae.
_ONLY = re.compile(r"\b(exostome|endostome|alar cells?|perichaetial|perigonial|autoicous|synoicous|paroicous|"
                   r"pseudoparaphyllia|paraphyllia|underleaves|amphigastria)\b", re.IGNORECASE)


# Not "flower", "fruit", "inflorescence", "pedicel" or "calyx": older moss and liverwort floras
# use them for the moss (pedicel for the seta, calyx for the perianth of a liverwort).
_SEED = re.compile(r"\b(petals?|sepals?|stamens?|anthers?|ovules?|seeds?|corolla|tepals?|"
                   r"spikelets?|glumes?|lemmas?|culms?)\b", re.IGNORECASE)


_ALSO = re.compile(r"\b(setae?|peristome|calyptra|gemmae|dioicous)\b", re.IGNORECASE)


def families(path: Path = FAMILIES) -> set[str]:
    """The bryophyte families (lower case) of ``config/bryophyte_families.tsv``."""

    with path.open(encoding="utf-8", newline="") as handle:
        return {row["family"].lower() for row in csv.DictReader(handle, delimiter="\t")}


def orders(path: Path = FAMILIES) -> set[str]:
    """The bryophyte orders of ``config/bryophyte_families.tsv``."""

    with path.open(encoding="utf-8", newline="") as handle:
        return {row["order"] for row in csv.DictReader(handle, delimiter="\t")}


_FAMILIES: set[str] | None = None


def is_bryophyte(family: str, text: str) -> bool:
    """Whether a description is one of a moss, liverwort or hornwort."""

    global _FAMILIES
    if _FAMILIES is None:
        _FAMILIES = families()
    text = text or ""
    only = {w.lower().rstrip("s") for w in _ONLY.findall(text)}
    also = {w.lower().rstrip("e") for w in _ALSO.findall(text)}  # seta, setae
    if family and family.strip().lower() in _FAMILIES:
        # The family comes from the genus, and a genus name can be shared too (Microstegium is a
        # grass; a list of genera had it under a moss family): a text of flowers and no moss word
        # is that of the seed plant.
        seed = {w.lower()[:5] for w in _SEED.findall(text)}
        return not (seed and not only and not also)
    if family and family.strip():
        # the family of a vascular plant: only a clear moss description overrides it (a fern has
        # a costa and "dioicous" gametophytes, a langsat seed a peristome-like word or two)
        return len(only | also) >= 4
    return bool(only) or len(also) >= 2


def group(family: str, text: str) -> bool | None:
    """True: a bryophyte; False: a plant of a family that is not one; None: cannot be told
    (no family, and no moss words in a short description)."""

    if is_bryophyte(family, text):
        return True
    return False if family and family.strip() else None

