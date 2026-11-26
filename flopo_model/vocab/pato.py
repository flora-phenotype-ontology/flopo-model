"""The PATO ``is_a`` graph with its attribute and value slims, read from ``quality.obo``."""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ATTRIBUTE_BY_FAMILY = {
    "colour": "PATO_0000014",
    "shape": "PATO_0000052",
    "pilosity": "PATO_0000066",
}


def _subset_members(path: Path, subset: str) -> frozenset[str]:
    """Return normalized OBO ids explicitly declared in one subset."""

    members: set[str] = set()
    current_id = ""
    current_subsets: set[str] = set()

    def finish() -> None:
        nonlocal current_id, current_subsets
        if current_id and subset in current_subsets:
            members.add(current_id.replace(":", "_"))
        current_id = ""
        current_subsets = set()

    with Path(path).open(encoding="utf-8") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line == "[Term]":
                finish()
            elif line.startswith("["):
                finish()
            elif line.startswith("id: PATO:"):
                current_id = line.removeprefix("id: ")
            elif line.startswith("subset: "):
                current_subsets.add(line.removeprefix("subset: "))
            elif not line:
                finish()
    finish()
    return frozenset(members)


@dataclass(frozen=True)
class PatoTerm:
    """A PATO term: id, label, parents, exact synonyms."""

    pato_id: str
    label: str
    parents: tuple[str, ...]
    exact_synonyms: tuple[str, ...]


def load_pato_terms(path: Path) -> dict[str, PatoTerm]:
    """Read just the fields needed for exact lexical and colour-ancestry checks."""

    terms: dict[str, PatoTerm] = {}
    current_id = ""
    name = ""
    parents: list[str] = []
    exact_synonyms: list[str] = []

    def finish() -> None:
        nonlocal current_id, name, parents, exact_synonyms
        if current_id and name:
            terms[current_id] = PatoTerm(
                current_id.replace(":", "_"),
                name,
                tuple(parents),
                tuple(exact_synonyms),
            )
        current_id = ""
        name = ""
        parents = []
        exact_synonyms = []

    with Path(path).open(encoding="utf-8") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line == "[Term]":
                finish()
            elif line.startswith("["):
                finish()
            elif line.startswith("id: PATO:"):
                current_id = line.removeprefix("id: ")
            elif line.startswith("name: "):
                name = line.removeprefix("name: ")
            elif line.startswith("is_a: PATO:"):
                parents.append(line.removeprefix("is_a: ").split()[0])
            elif line.startswith("synonym: ") and " EXACT " in line:
                match = re.match(r'^synonym: "(.*)" EXACT(?: \[.*\])?$', line)
                if match:
                    exact_synonyms.append(match.group(1))
            elif not line:
                finish()
    finish()
    return terms


REVIEWED_ATTRIBUTES = frozenset(ATTRIBUTE_BY_FAMILY.values())


@dataclass(frozen=True)
class AttributeResolution:
    """The most specific attribute shared by some values, with their distances to it."""

    pato_id: str
    label: str
    distances: tuple[int, ...]

    @property
    def maximum_distance(self) -> int:
        """The largest number of ``is_a`` steps from a value to the attribute."""

        return max(self.distances, default=0)


class PatoAttributeGraph:
    """The asserted PATO ``is_a`` graph plus its two slim memberships."""

    def __init__(
        self,
        terms: dict[str, PatoTerm],
        attributes: frozenset[str],
        values: frozenset[str],
    ) -> None:
        self.terms = terms
        self.attributes = attributes
        self.values = values
        self.parents = {
            pato_id: tuple(parent.replace(":", "_") for parent in term.parents)
            for pato_id, term in terms.items()
        }
        self._ancestor_cache: dict[str, frozenset[str]] = {}
        self._distance_cache: dict[tuple[str, str], int | None] = {}

    @classmethod
    def load(cls, pato_obo: Path) -> "PatoAttributeGraph":
        """Build the graph from a PATO OBO file, with its attribute and value slims."""

        loaded = load_pato_terms(Path(pato_obo))
        terms = {term.pato_id: term for term in loaded.values()}
        return cls(
            terms,
            _subset_members(Path(pato_obo), "attribute_slim"),
            _subset_members(Path(pato_obo), "value_slim"),
        )

    def ancestors(self, pato_id: str) -> frozenset[str]:
        """The term and all its ``is_a`` ancestors."""

        cached = self._ancestor_cache.get(pato_id)
        if cached is not None:
            return cached
        # PATO is expected to be acyclic, but the explicit stack also makes a malformed local
        # fixture terminate safely.
        found: set[str] = set()
        pending = [pato_id]
        while pending:
            current = pending.pop()
            if current in found:
                continue
            found.add(current)
            pending.extend(self.parents.get(current, ()))
        result = frozenset(found)
        self._ancestor_cache[pato_id] = result
        return result

    def distance(self, pato_id: str, ancestor_id: str) -> int | None:
        """The fewest ``is_a`` steps from ``pato_id`` up to ``ancestor_id``, or ``None`` if it is not an ancestor."""

        key = pato_id, ancestor_id
        if key in self._distance_cache:
            return self._distance_cache[key]
        pending: deque[tuple[str, int]] = deque([(pato_id, 0)])
        visited: set[str] = set()
        result: int | None = None
        while pending:
            current, distance = pending.popleft()
            if current in visited:
                continue
            visited.add(current)
            if current == ancestor_id:
                result = distance
                break
            pending.extend((parent, distance + 1) for parent in self.parents.get(current, ()))
        self._distance_cache[key] = result
        return result

    def unique_common_attribute(
        self, pato_ids: Iterable[str]
    ) -> AttributeResolution | None:
        """The single most specific attribute shared by two or more values, or ``None``."""

        ids = tuple(dict.fromkeys(pato_ids))
        if len(ids) < 2:
            return None
        common = set(self.attributes)
        for pato_id in ids:
            common.intersection_update(self.ancestors(pato_id))
        # Retain only common attributes that do not have a more-specific common attribute.
        most_specific = {
            candidate
            for candidate in common
            if not any(
                candidate != other and candidate in self.ancestors(other)
                for other in common
            )
        }
        if len(most_specific) != 1:
            return None
        pato_id = next(iter(most_specific))
        distances = tuple(self.distance(value_id, pato_id) for value_id in ids)
        if any(distance is None for distance in distances):
            return None
        term = self.terms.get(pato_id)
        return AttributeResolution(
            pato_id,
            term.label if term else "",
            tuple(int(distance) for distance in distances if distance is not None),
        )

    def shares_reviewed_attribute(self, pato_ids: Iterable[str]) -> bool:
        """Whether all the values lie under one of the reviewed attributes."""

        ids = tuple(pato_ids)
        return any(
            all(attribute in self.ancestors(pato_id) for pato_id in ids)
            for attribute in REVIEWED_ATTRIBUTES
        )

