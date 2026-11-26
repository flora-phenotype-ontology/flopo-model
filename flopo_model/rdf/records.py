"""Annotated records as plain RDF: one ``fb:TraitRecord`` per trait assertion.

This is the RDF side of an annotation (docs/patterns/README.md, "The model in one page"): what
the website and SPARQL queries read. Each record links the taxon, the part (``fb:bearer``), the
quality, the numbers and unit, how it was said (qualifier, frequency, negation), the annotation
class and the FLOPO class, the source and its words, with plain links only (no blank nodes). The
triples of each annotation pattern are described by the ShEx shapes in ``flopo_model/data/shapes/``.

The record IRI is the formal-assertion IRI of :func:`flopo_model.owl.assertions.formal_assertion_iri`,
so the RDF record and the OWL assertion module speak of the same node.

Taken from the atlas build of the FLOPO pipeline (``Builder.index_corpus``). The atlas adds browse
data that is not part of the model (merged numeric ranges, contradictions between sources, places);
the IRIs of sources and pending statements are those the atlas publishes.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from rdflib import RDF, RDFS, XSD, Graph, Literal, Namespace, URIRef

from flopo_model.owl import position
from flopo_model.owl.assertions import UNIT_IRIS, formal_assertion_iri, is_absence_of_part  # noqa: F401
from flopo_model.rdf.vocab import Vocabulary, curie, iri
from flopo_model.taxon import plant_group
from flopo_model.taxon.identity import TaxonIndex

BASE = "http://phenomebrowser.net/flopo/"
FB = Namespace(BASE + "browse#")
# The IRIs of a source and of a statement not (yet) formalised, as the atlas publishes them.
SOURCE_NS = BASE + "saudi-flora/source/"
PENDING_NS = BASE + "saudi-flora/pending/"

# ECO:0007319, author statement used in automatic assertion (see flopo2.owl.assertions)
EVIDENCE = URIRef("http://purl.obolibrary.org/obo/ECO_0007319")


UNIT_LABELS = {"UO_0000008": "m", "UO_0000015": "cm", "UO_0000016": "mm", "UO_0000017": "µm", "UO_0000189": "count", "UO_0000190": "ratio"}


def unit_uo(unit: str) -> str:
    """Printed unit -> UO local id (UO_0000008 for m)."""

    return UNIT_IRIS.get(str(unit or "").strip().rstrip(".").lower(), "")


def _digest(*parts: object) -> str:
    return hashlib.sha256("\n".join(map(str, parts)).encode("utf-8")).hexdigest()[:24]


def _number(value) -> Literal | None:
    if value is None or value == "":
        return None
    try:
        return Literal(float(value), datatype=XSD.decimal)
    except (TypeError, ValueError):
        return None


# A flora's "long", "small", "narrow" names a PATO comparative quality ("increased length", "decreased
# size"): the PATO class is kept, but a record is labelled with the descriptive word of the source
# (the first of these that the source text uses, else the first).  The same applies to PATO classes
# whose label is not the botanical word: PATO:0001891 is the solid egg shape that pato-ontology/pato#627
# relabels "ovoid", a botanical ellipsoid is prolate, and botanical pubescence is "pubescent hair".
DESCRIPTIVE_WORDS = {
    "PATO:0000573": ("long", "elongated", "elongate"),
    "PATO:0000574": ("short",),
    "PATO:0000586": ("large", "big", "huge", "great"),
    "PATO:0000587": ("small", "tiny", "minute", "little", "dwarf"),
    "PATO:0000600": ("wide", "broad"),
    "PATO:0000599": ("narrow",),
    "PATO:0000570": ("tall", "high"),
    "PATO:0000569": ("low", "short", "dwarf"),
    "PATO:0000591": ("thick", "stout", "thickened"),
    "PATO:0000592": ("thin", "slender"),
    "PATO:0001714": ("wide", "broad"),
    "PATO:0001715": ("narrow",),
    "PATO:0000470": ("many", "numerous", "abundant"),
    "PATO:0001997": ("few", "sparse"),
    "PATO:0000374": ("distant", "far apart"),
    "PATO:0000375": ("close", "crowded"),
    "PATO:0001891": ("ovoid", "egg-shaped"),
    "PATO:0001866": ("ellipsoid", "ellipsoidal", "prolate"),
    "PATO:0000947": ("elliptic", "elliptical", "oval"),
    "PATO:0001320": ("pubescent", "downy"),
}


def _context_terms(a: dict) -> list[str]:
    """Stage and bearer-state terms of an assertion (docs/annotation-context-patterns.md)."""

    whole = a.get("bearer_whole") or {}
    return [str(s["stage_term"]) for s in a.get("developmental_stage_contexts") or []] + [
        str(q) for q in a.get("bearer_context_qualities") or []
    ] + ([str(whole["whole_term"]), *map(str, whole.get("qualities") or [])] if whole else [])


def descriptive_word(quality: str, text: str) -> str:
    """The word of the source that names a comparative PATO quality ("long" for increased length), or ``""``."""

    words = DESCRIPTIVE_WORDS.get(quality)
    if not words:
        return ""
    return next((w for w in words if re.search(rf"(?<!\w){re.escape(w)}(?![^\W-])", text, re.I)), words[0])


_CLAUSE_END = re.compile(r";|\.(?!\d)")  # a decimal point ("10.5 mm") ends no clause


def _sentence(text: str, start: int, end: int) -> str:
    breaks = [m.start() for m in _CLAUSE_END.finditer(text)]
    left = max([b for b in breaks if b < start], default=-1) + 1
    right = min([b for b in breaks if b >= end], default=len(text) - 1) + 1
    return text[left:right].strip()


class RecordWriter:
    """Write ``fb:TraitRecord`` triples for annotated records.

    ``vocab`` gives labels and browse groups of PO, PATO and FLOPO terms (default: from the data
    directory); ``taxa`` gives taxon IRIs (default: every taxon by its printed name, see
    :mod:`flopo_model.taxon.identity`). ``used_terms`` collects the CURIEs of every term written.
    """

    def __init__(self, vocab: Vocabulary | None = None, taxa: TaxonIndex | None = None) -> None:
        self.vocab = vocab or Vocabulary()
        self.taxa = taxa or TaxonIndex()
        self.used_terms: set[str] = set()

    def index_record(self, key: str, record: dict, graph: Graph) -> Counter:
        """The records of one annotated JSON record (one line of an annotated file)."""

        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.jsonl"
            path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
            return self.index_corpus(key, path, graph)

    def index_corpus(self, key: str, corpus: Path, graph: Graph) -> Counter:
        """Add the records of every assertion of an annotated JSONL file to ``graph``.

        ``key`` names the source (``SOURCE_NS + key``). Arabic segments are skipped; every
        unresolved span becomes an ``fb:PendingStatement``. Returns counts of assertions by gate
        status and of pending statements."""

        counts: Counter = Counter()
        source = URIRef(SOURCE_NS + key)
        for line in corpus.open(encoding="utf-8"):
            record = json.loads(line)
            if record.get("language") == "ar":
                continue
            page = re.search(r"page-(\d+)", record.get("source_id", ""))
            taxon = URIRef(self.taxa.taxon(record["taxon"], key, family=record.get("taxon_family", ""),
                                           page=page.group(1) if page else "",
                                           bryophyte=plant_group.group(record.get("taxon_family", ""), record.get("text", ""))))
            statements = {s["statement_id"]: s for s in record.get("source_statements") or []}
            text = record.get("text", "")
            for index, assertion in enumerate(record.get("assertions") or []):
                formal = formal_assertion_iri(assertion["source_statement_id"], index, assertion)
                self._index_assertion(graph, formal, assertion, taxon, source, statements, text)
                counts["assertions"] += 1
                counts[f"gate_{assertion['gate']['status']}"] += 1
            for span in record.get("unresolved_spans") or []:
                node = URIRef(PENDING_NS + _digest(key, record["source_id"], span["start"], span["end"], span["reason"]))
                graph.add((node, RDF.type, FB.PendingStatement))
                graph.add((node, FB.taxon, taxon))
                graph.add((node, FB.source, source))
                graph.add((node, FB.text, Literal(span.get("surface_form", ""))))
                graph.add((node, FB.reason, Literal(span.get("reason", ""))))
                graph.add((node, FB.context, Literal(_sentence(text, span["start"], span["end"]))))
                for field, prop in (("transcribed_entity", FB.entityText), ("transcribed_quality", FB.qualityText)):
                    if span.get(field):
                        graph.add((node, prop, Literal(span[field])))
                if span.get("candidate_pato_id"):
                    graph.add((node, FB.quality, URIRef(iri(span["candidate_pato_id"]))))
                    self.used_terms.add(curie(span["candidate_pato_id"]))
                counts["pending"] += 1
        return counts

    def _index_assertion(self, g: Graph, formal: URIRef, a: dict, taxon, source, statements, text) -> None:
        gate = a.get("gate") or {}
        bearer = a["po_id"]
        values = a.get("value_terms") or []
        relation = a.get("qualitative_value_relation") or {}
        quality = values[0] if values else (relation.get("from_value") or a["pato_id"])
        g.add((formal, RDF.type, FB.TraitRecord))
        g.add((formal, FB.taxon, taxon))
        g.add((taxon, FB.record, formal))  # so that a DESCRIBE of the taxon leads to its records
        g.add((formal, FB.source, source))
        g.add((formal, FB.bearer, URIRef(iri(bearer))))
        g.add((formal, FB.quality, URIRef(iri(quality))))
        g.add((formal, FB.evidence, EVIDENCE))  # the kind of evidence (ECO); the sentence is fb:text
        if (values or relation) and a.get("pato_id"):
            g.add((formal, FB.attribute, URIRef(iri(a["pato_id"]))))
        if relation:
            # Both endpoints are values of the record, so "ovate to oblong" is found under both.
            g.add((formal, FB.quality, URIRef(iri(relation["to_value"]))))
            g.add((formal, FB.fromValue, URIRef(iri(relation["from_value"]))))
            g.add((formal, FB.toValue, URIRef(iri(relation["to_value"]))))
            g.add((formal, FB.relation, Literal(relation["interpretation"])))
            g.add((formal, FB.connector, Literal(relation["connector_text"].strip())))
            g.add((formal, FB.fromText, Literal(relation["from_text"])))
            g.add((formal, FB.toText, Literal(relation["to_text"])))
            for side, prop in (("from", FB.fromDegree), ("to", FB.toDegree)):
                operand = relation.get(f"{side}_operand") or {}
                if operand.get("degree_qualifier", "unmodified") != "unmodified":
                    g.add((formal, prop, Literal(operand["degree_qualifier"])))
            self.used_terms.update({curie(relation["from_value"]), curie(relation["to_value"])})
        if a.get("value_operator") == "one_of" and len(values) > 1:
            # Every alternative is a value of the record, so "white or pink" is found under both
            # (as the two ends of a continuum are); fb:valueOperator says they are alternatives.
            for value in values[1:]:
                g.add((formal, FB.quality, URIRef(iri(value))))
            g.add((formal, FB.valueOperator, Literal("one_of")))
        self.used_terms.update({curie(bearer), curie(quality), curie(a.get("pato_id") or quality)})
        self.used_terms.update(curie(v) for v in values)  # every value of a union
        if a.get("bearer_container"):
            g.add((formal, FB.container, URIRef(iri(a["bearer_container"]))))
            self.used_terms.add(curie(a["bearer_container"]))
        if a.get("bearer_collection_size"):
            g.add((formal, FB.collectionSize, Literal(int(a["bearer_collection_size"]))))
        # Contexts (docs/annotation-context-patterns.md): the stage at which, the state in which,
        # and the part of the stated organ in which the quality is found.
        for stage in a.get("developmental_stage_contexts") or []:
            g.add((formal, FB.stage, URIRef(iri(stage["stage_term"]))))
            g.add((formal, FB.stageText, Literal(stage.get("stage_text", ""))))
            relation = stage.get("temporal_relation") or "present_during"
            if relation != "present_during":  # "after anthesis", "before flowering" (pattern 24)
                g.add((formal, FB.stageRelation, Literal(relation.removeprefix("present_"))))
        for state in a.get("bearer_context_qualities") or []:
            g.add((formal, FB.bearerState, URIRef(iri(state))))
            # 'basal leaf', 'lateral vein': the class FLOPO or PO has for this part in this position
            # (pattern 18), so that the part is found under its own name and synonyms
            named = position.positioned_parts().get((curie(bearer).replace(":", "_"), curie(state).replace(":", "_")))
            if named:
                g.add((formal, FB.positionedPart, URIRef(iri(named[0]))))
                self.used_terms.add(curie(named[0]))
        scope = a.get("bearer_scope") or {}
        if scope:
            g.add((formal, FB.statedBearer, URIRef(iri(scope["outer_bearer"]))))
            g.add((formal, FB.scope, URIRef(iri(scope["scope_class"]))))
            g.add((formal, FB.scopeText, Literal(scope.get("scope_text", ""))))
            self.used_terms.update({curie(scope["outer_bearer"]), curie(scope["scope_class"])})
        for part in a.get("part_restrictions") or []:
            for value in part.get("qualities") or []:
                g.add((formal, FB.partQuality, URIRef(iri(value))))
                self.used_terms.add(curie(value))
        target = a.get("towards") or {}
        if target:  # "shorter than the corolla tube"
            g.add((formal, FB.towards, URIRef(iri(target["target_term"]))))
            g.add((formal, FB.comparison, Literal(target.get("comparison_text", ""))))
            self.used_terms.add(curie(target["target_term"]))
            if target.get("implied"):  # "paler beneath": the same part at the opposite place (pattern 25)
                g.add((formal, FB.towardsImplied, Literal(True)))
                if target.get("counterpart_position"):
                    g.add((formal, FB.towardsPosition, URIRef(iri(target["counterpart_position"]))))
                    self.used_terms.add(curie(target["counterpart_position"]))
            for prop, field in ((FB.ratioLow, "ratio_low"), (FB.ratioHigh, "ratio_high")):
                number = _number(target.get(field))  # "2-3 times as long as the calyx"
                if number is not None:
                    g.add((formal, prop, number))
        carrier = a.get("carrier") or {}
        if carrier:  # "leaves alternate": the shoot axis has the arrangement of its leaves
            g.add((formal, FB.carrier, URIRef(iri(carrier["carrier_term"]))))
            g.add((formal, FB.carrierKind, Literal(carrier["kind"])))
            self.used_terms.add(curie(carrier["carrier_term"]))
        # Patterns of docs/odp/: the shapes in docs/odp/shapes/ describe these triples.
        whole = a.get("bearer_whole") or {}
        if whole:  # "calyx of male flowers"
            g.add((formal, FB.whole, URIRef(iri(whole["whole_term"]))))
            g.add((formal, FB.wholeText, Literal(whole.get("whole_text", ""))))
            for value in whole.get("qualities") or []:
                g.add((formal, FB.wholeQuality, URIRef(iri(value))))
        condition = a.get("specimen_condition") or {}
        if condition:  # "black when dry"
            g.add((formal, FB.specimenCondition, Literal(condition["condition"])))
            g.add((formal, FB.conditionText, Literal(condition.get("condition_text", ""))))
        word = a.get("count_word") or {}
        if word:  # "seeds numerous": present, and how many as a word
            g.add((formal, FB.countWord, Literal(word["amount"])))
            g.add((formal, FB.countText, Literal(word.get("count_text", ""))))
        count_position = a.get("count_position") or {}
        if count_position:  # "veins 4-6 on each side of the midrib"
            g.add((formal, FB.countPosition, Literal(count_position["kind"])))
            g.add((formal, FB.countPositionText, Literal(count_position.get("position_text", ""))))
            if count_position.get("landmark_term"):
                g.add((formal, FB.countLandmark, URIRef(iri(count_position["landmark_term"]))))
        at_least = a.get("maximum_at_least") or {}
        if at_least:  # "to more than 1.5 m" (pattern 19): the largest plants are at least this large
            g.add((formal, FB.maxAtLeast, _number(at_least["value"])))
            if not at_least.get("inclusive", True):
                g.add((formal, FB.maxAtLeastExclusive, Literal(True)))
            uo = unit_uo(at_least["unit"])
            g.add((formal, FB.unit, URIRef(iri(uo)) if uo else Literal(at_least["unit"])))
            g.add((formal, FB.unitSymbol, Literal(at_least["unit"])))
            if uo:
                self.used_terms.add(curie(uo))
        extent = a.get("extent") or {}
        if extent:  # "exserted 5-6 mm" (pattern 20): how far the state reaches
            for prop, field in ((FB.extentLow, "value_low"), (FB.extentHigh, "value_high")):
                number = _number(extent.get(field))
                if number is not None:
                    g.add((formal, prop, number))
            uo = unit_uo(extent["unit"])
            g.add((formal, FB.extentUnit, URIRef(iri(uo)) if uo else Literal(extent["unit"])))
            g.add((formal, FB.extentUnitSymbol, Literal(extent["unit"])))
            if uo:
                self.used_terms.add(curie(uo))
        if a.get("presence_variable"):  # "with or without stipules" (pattern 23)
            g.add((formal, FB.presence, Literal("variable")))
            g.add((formal, FB.presenceText, Literal(a["presence_variable"].get("cue_text", ""))))
        if a.get("value_union_scope") == "across_attributes":  # "simple or branched"
            g.add((formal, FB.unionScope, Literal("across_attributes")))
        for operand in a.get("value_operands") or []:
            if (operand.get("frequency_qualifier") or "unspecified") == "unspecified":
                continue  # "dioecious or rarely monoecious": the frequency of one alternative
            node = URIRef(f"{formal}/alternative/{int(operand['operand_index'])}")
            g.add((formal, FB.alternative, node))
            g.add((node, RDF.type, FB.Alternative))
            g.add((node, FB.quality, URIRef(iri(operand["value"]))))
            g.add((node, FB.frequency, Literal(operand["frequency_qualifier"])))
            g.add((node, FB.text, Literal(operand.get("text", ""))))
        for prop, field in ((FB.minExtreme, "value_min_extreme"), (FB.maxExtreme, "value_max_extreme")):
            number = _number(a.get(field))  # "3-8(-11) cm"
            if number is not None:
                g.add((formal, prop, number))
        for prop, field in ((FB.lowExclusive, "value_low_inclusive"), (FB.highExclusive, "value_high_inclusive")):
            if a.get(field) is False:  # "less than 1 mm"
                g.add((formal, prop, Literal(True)))
        for prop, field in ((FB.ratioNumerator, "ratio_numerator"), (FB.ratioDenominator, "ratio_denominator")):
            if a.get(field):  # "2-3 times as long as wide"
                g.add((formal, prop, URIRef(iri(a[field]))))
                self.used_terms.add(curie(a[field]))
        self.used_terms.update(curie(t) for t in _context_terms(a))
        if gate.get("flopo_iri"):
            g.add((formal, FB.flopoClass, URIRef(gate["flopo_iri"])))
            self.used_terms.add(curie(gate["flopo_iri"]))
        if a.get("phenotype_class_iri"):
            g.add((formal, FB.phenotypeClass, URIRef(a["phenotype_class_iri"])))
        g.add((formal, FB.organGroup, FB["organ-" + self.vocab.organ_group(bearer)]))
        g.add((formal, FB.traitGroup, FB["trait-" + self.vocab.trait_group(quality, a.get("pato_id", ""))]))
        g.add((formal, FB.status, Literal(gate.get("status", ""))))
        g.add((formal, FB.negated, Literal(bool(a.get("negated")))))
        for prop, field in ((FB.low, "value_low"), (FB.high, "value_high")):
            number = _number(a.get(field))
            if number is not None:
                g.add((formal, prop, number))
        if a.get("unit"):
            uo = unit_uo(a["unit"])
            g.add((formal, FB.unit, URIRef(iri(uo)) if uo else Literal(a["unit"])))
            if uo:
                self.used_terms.add(curie(uo))
            g.add((formal, FB.unitSymbol, Literal(a["unit"])))
            if a.get("source_unit"):  # "15-30 feet", converted to metres
                g.add((formal, FB.sourceUnit, Literal(a["source_unit"])))
                g.add((formal, FB.unitFactor, Literal(float(a["unit_conversion_factor"]))))
        if a.get("value_qualifier") not in (None, "", "exact"):
            g.add((formal, FB.qualifier, Literal(a["value_qualifier"])))
        if a.get("frequency_qualifier") not in (None, "", "unspecified"):
            g.add((formal, FB.frequency, Literal(a["frequency_qualifier"])))
        g.add((formal, FB.text, Literal(a.get("source_text", ""))))
        statement = statements.get(a.get("source_statement_id"))
        if statement:
            g.add((formal, FB.context, Literal(_sentence(text, statement["start"], statement["end"]))))
        g.add((formal, RDFS.label, Literal(self._label(a, bearer, quality))))

    def _label(self, a: dict, bearer: str, quality: str) -> str:
        parts = a.get("part_restrictions") or []
        if parts and (parts[0].get("qualities") or []):
            # "filaments white at base": the value is stated of a region of the organ; the
            # top-level quality is only its attribute
            value = parts[0]["qualities"][0]
            label = (f"{self.vocab.label(bearer)} "
                     f"{descriptive_word(curie(value), a.get('source_text', '')) or self.vocab.label(value)}")
        elif a.get("towards"):
            target = a["towards"]
            label = (f"{self.vocab.label(bearer)} {target.get('comparison_text') or self.vocab.label(quality)} "
                     f"{self.vocab.label(target['target_term'])}")
        else:
            label = self._plain_label(a, bearer, quality)
        contexts = [p.get("part_text", "") for p in parts]
        contexts += [s.get("stage_text", "") for s in a.get("developmental_stage_contexts") or []]
        contexts += [self.vocab.label(q) for q in a.get("bearer_context_qualities") or []]
        contexts += [(a.get("bearer_whole") or {}).get("whole_text", ""),
                     (a.get("specimen_condition") or {}).get("condition_text", ""),
                     (a.get("count_word") or {}).get("count_text", ""),
                     (a.get("count_position") or {}).get("position_text", "")]
        contexts = [c for c in contexts if c]
        return f"{label} ({', '.join(contexts)})" if contexts else label

    def _plain_label(self, a: dict, bearer: str, quality: str) -> str:
        organ = self.vocab.label(bearer)
        text = a.get("source_text", "")
        if a.get("value_low") is not None or a.get("value_high") is not None:
            low, high = a.get("value_low"), a.get("value_high")
            fmt = lambda v: f"{float(v):g}"  # noqa: E731
            if low is not None and high is not None and float(low) != float(high):
                value = f"{fmt(low)}–{fmt(high)}"
            elif low is None:
                value = f"{'under' if a.get('value_high_inclusive') is False else 'up to'} {fmt(high)}"
            elif high is None:
                value = f"{'over' if a.get('value_low_inclusive') is False else 'at least'} {fmt(low)}"
            else:
                value = fmt(low)
            if a.get("value_min_extreme") is not None:
                value = f"({fmt(a['value_min_extreme'])}–){value}"
            if a.get("value_max_extreme") is not None:
                value = f"{value}(–{fmt(a['value_max_extreme'])})"
            if a.get("ratio_numerator"):
                return (f"{organ} {self.vocab.label(a['ratio_numerator'])} to "
                        f"{self.vocab.label(a['ratio_denominator'])} ratio {value}")
            if unit_uo(a.get("unit", "")) == "UO_0000189":
                what = (f"{organ} pair" if a.get("bearer_collection_size") == 2
                        else f"{organ} group size" if a.get("bearer_collection") else organ)
                where = f" per {self.vocab.label(a['bearer_container'])}" if a.get("bearer_container") else ""
                return f"{what} {value}{where}" if a.get("bearer_collection") and not a.get("bearer_collection_size") else f"{what} count {value}{where}"
            unit = UNIT_LABELS.get(unit_uo(a.get("unit", "")), a.get("unit", ""))
            return f"{organ} {self.vocab.label(a['pato_id'])} {value} {unit}".strip()
        relation = a.get("qualitative_value_relation")
        if relation:
            return (f"{organ} {self.vocab.label(relation['from_value'])} "
                    f"{relation['connector_text'].strip()} {self.vocab.label(relation['to_value'])}")
        if a.get("value_operator") == "one_of" and len(a.get("value_terms") or []) > 1:
            prefix = "not " if a.get("negated") else ""
            return f"{organ} {prefix}" + " or ".join(
                descriptive_word(curie(v), text) or self.vocab.label(v) for v in a["value_terms"])
        if a.get("negated") and a.get("negation_scope") == "absence":
            return f"{organ} absent"
        prefix = "not " if a.get("negated") else ""
        return f"{organ} {prefix}{descriptive_word(curie(quality), text) or self.vocab.label(quality)}"


def records_graph(annotated: Path, source: str, vocab: Vocabulary | None = None,
                  taxa: TaxonIndex | None = None) -> tuple[Graph, Counter]:
    """The record graph of an annotated JSONL file, with the ``fb:`` and ``obo:`` prefixes bound."""

    graph = Graph()
    graph.bind("fb", FB)
    graph.bind("obo", "http://purl.obolibrary.org/obo/")
    counts = RecordWriter(vocab, taxa).index_corpus(source, Path(annotated), graph)
    return graph, counts


def main(argv: list[str] | None = None) -> None:
    """Command line of ``flopo-model to-rdf``."""

    import argparse

    parser = argparse.ArgumentParser(description="Write annotated records as plain RDF (fb:TraitRecord).")
    parser.add_argument("input", type=Path, help="annotated JSONL (gated)")
    parser.add_argument("-o", "--out", type=Path, required=True, help="output file (.ttl, .nt, .jsonld)")
    parser.add_argument("--source", default="", help="source key of the records (default: the file name)")
    parser.add_argument("--format", default=None, help="rdflib format (default: from the file suffix)")
    args = parser.parse_args(argv)
    source = args.source or args.input.name.split(".")[0]
    graph, counts = records_graph(args.input, source)
    fmt = args.format or {".nt": "nt", ".jsonld": "json-ld", ".xml": "xml", ".rdf": "xml"}.get(args.out.suffix, "turtle")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(args.out.as_posix(), format=fmt)
    print(json.dumps({"records": counts.get("assertions", 0), "pending": counts.get("pending", 0),
                      "triples": len(graph), "out": str(args.out),
                      **{k: v for k, v in sorted(counts.items()) if k.startswith("gate_")}}, indent=2))


if __name__ == "__main__":
    main()
