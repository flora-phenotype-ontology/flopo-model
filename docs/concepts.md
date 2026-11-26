# Concepts and data flow

This page explains how a trait statement of a flora is represented, and which step of the package
does what with it. The design in full is in [annotation-model.md](annotation-model.md) and the
patterns in [patterns/](patterns/README.md).

## From a sentence to an annotation

A flora says "Leaves alternate, elliptic or ovate, 4-9 cm long, glabrous." Each statement in it
("4-9 cm long", said of the leaves) becomes one **annotation**, which has these parts:

| Part | What it is | Where |
|---|---|---|
| segment | one description of one taxon, with its text | one line of the annotation file (JSONL) |
| source statement | the exact words of a statement, with their offsets in the segment | `source_statements` of the segment |
| assertion | the statement in terms of the ontologies: the part (`po_id`), the quality (`pato_id`), values, numbers, unit, modality, contexts, the gate result | `assertions` of the segment |
| unresolved span | words that could not yet be made an assertion, with the reason | `unresolved_spans` of the segment |
| record | the assertion as plain RDF (`fb:TraitRecord`), for the web site and SPARQL | `flopo-model to-rdf` |
| annotation class | the assertion's phenotype as an OWL class (`FAC_...`), defined once | `flopo-model to-owl` |
| taxon axiom | `Taxon SubClassOf 'has phenotype' some FAC_...`, for strict statements only | `flopo-model assertions` |

The part comes from the Plant Ontology (PO), the quality from PATO; values that PATO lacks (most
colours, some shapes and positions) and parts that PO lacks are FLOPO terms. Units are Unit
Ontology (UO) classes.

## Two sides: what holds of the plant, and what is said about the statement

An annotation is always an RDF record. Its firm content is also an OWL class expression.

- **OWL** states what the plant is like: the part, the quality, the part of a part, the other part
  of a relation, the whole a part belongs to, and alternatives (as a union). A reasoner can
  classify these classes under FLOPO and find statements that contradict each other.
- **RDF only** keeps what is said *about* the statement: how often ("usually", "rarely"), how
  exactly ("±", "about"), the rare extremes of a range, the condition of the specimen ("when
  dry"), and the words of the source. OWL has no "rarely"; as class axioms these would be claims
  about every plant of the taxon.

A phenotype class is a *phene*, a quality of the plant (since the FLOPO release of 2026-11-22):

    'flora phenotype' and 'phenotype of' some <defining property>

The defining property is what the patterns differ in. In the basic pattern
([00](patterns/00-part-and-quality.md)) it is `'has part' some (leaf and 'has characteristic' some
glabrous)`. See [phene-consistency.md](phene-consistency.md).

## The steps

```mermaid
flowchart LR
    X["flopo-extract: annotated JSONL"] --> C["check: data-model rules"]
    X --> G["gate: accepted / review / blocked"]
    G --> M["missing-bearers: report"]
    G --> O["to-owl: FAC classes"]
    O --> K["class-check: ELK, HermiT"]
    K -->|demotes to review| G2["annotated JSONL"]
    G2 --> R["to-rdf: fb:TraitRecord"]
    G2 --> A["assertions: OWL module, taxon axioms"]
    G2 --> S["shapes: ShEx + SPARQL"]
    R --> W["flopo-atlas"]
    A --> W
```

1. **check** (`flopo_model.verify.data_model`) validates every assertion against the LinkML
   schema (`flopo_model/schema/flopo_trait.yaml` and its generated Pydantic models), the
   provenance contract (each assertion points to a source statement whose words cover its cue),
   the ontology catalogues, and the data-model rules of the patterns.
2. **gate** (`flopo_model.verify.gates`) decides per assertion: `accepted` (safe for the OWL
   build), `review`, or `blocked`, with reasons. It checks that the source span is verbatim, that
   the part–quality pair is allowed (`valid_combinations.tsv`), that an "or" in the clause is
   represented, and it looks up the FLOPO class of the pair in the registry.
3. **missing-bearers** (`flopo_model.verify.missing_bearers`) sorts the statements whose part was
   not found: an existing PO class, a missing concept for FLOPO, or a question of attachment.
4. **to-owl** (`flopo_model.owl.annotation_extension`) gives each distinct phenotype expression a
   stable `FAC_` class and defines it once.
5. **class-check** (`flopo_model.verify.annotation_class_check`) classifies these classes with ELK
   together with FLOPO, PO and PATO. A class that is unsatisfiable, or two statements of one taxon
   that contradict each other ("petals absent" beside "petals white"), go to `review`. With
   `--complete`, HermiT checks each taxon on the published axioms and reports.
6. **to-rdf** (`flopo_model.rdf.records`) and **assertions** (`flopo_model.owl.assertions`) write the
   RDF records and the OWL module of the source. **shapes** (`flopo_model.verify.shapes`) checks the
   records against the ShEx shape and SPARQL rules of each pattern.

## Normalisation

| What | How | Code |
|---|---|---|
| numbers and units | a number needs a recognised unit; units map to UO (`m`, `cm`, `mm`, `µm`, count, ratio); OWL reasoners do not convert units, so the unit is part of the class | `flopo_model.normalize.measurement`, `UNIT_IRIS` in `flopo_model.owl.assertions` |
| value ranges | `value_low`/`value_high` with inclusive or strict bounds ("less than 1 mm"); rare extremes `(2-)3-8(-11)` kept apart; "to more than 1.5 m" is a lower bound on the maximum, not a range | patterns [02](patterns/02-bounded-measurement.md), [05](patterns/05-range-with-extremes.md), [19](patterns/19-lower-bound-on-the-maximum.md); rules in `data_model.pattern_issues` |
| "or" pairs | "white or pink" is a union of two values of one attribute; a union across attributes ("simple or branched") needs a reviewed pair in `flora_union_pairs.tsv` | pattern [07](patterns/07-alternatives.md); `flopo_model.verify.data_model`, `flopo_model.verify.gates` |
| carriers of qualities | "leaves alternate": the arrangement is a quality of the shoot axis towards its leaves; the carrier is taken from tables, never from the text | pattern [16](patterns/16-quality-of-a-whole-towards-its-parts.md); `flopo_model.owl.carrier` |
| positions and regions | "basal leaves", "glabrous beneath", "at the apex": a PO part where PO has one, else a pinned BSPO region | patterns [04](patterns/04-state-of-the-bearer.md), [18](patterns/18-position-of-the-bearer.md); `flopo_model.annotation.positional`, `flopo_model.owl.position` |
| modifiers | frequency, epistemic force, approximation and degree are separate fields with the exact cue | `flopo_model.annotation.operands`, `flopo_model.annotation.provenance` |
| taxon names | printed names matched to World Flora Online (through the Global Names Verifier) and to Kew's WCVP for the IPNI key | `flopo_model.taxon` |

## Identifiers

FLOPO keeps its own identifier space for data: every data IRI starts with
`http://phenomebrowser.net/flopo/`. Ontology classes use the OBO PURLs
(`http://purl.obolibrary.org/obo/PO_0025034`, `.../FLOPO_0001133`).

| IRI | For | How it is made |
|---|---|---|
| `http://phenomebrowser.net/flopo/source-statement/<id>` | a source statement | from source, document, segment occurrence, offsets and words, never from the words alone |
| `http://phenomebrowser.net/flopo/flora-assertion/<digest>` | an assertion; the same node is the RDF record and the OWL assertion individual | from the statement id, the position in the segment and the content of the assertion |
| `http://phenomebrowser.net/flopo/annotation-class/FAC_<digest>` | an annotation class | the first 128 bits of the SHA-256 of a canonical signature of the expression |
| `http://phenomebrowser.net/flopo/taxon/ipni-<id>`, `.../taxon/<wfo id>`, `.../taxon/name/<name>` | a taxon | rule in `flopo_model.taxon.identity` |
| `http://phenomebrowser.net/flopo/annotation/`, `.../browse#` | the annotation vocabulary (`flopoann:`) and the record vocabulary (`fb:`) | `flopo_model/data/ontology/flopo-annotation-model.ttl` |
| `http://purl.obolibrary.org/obo/FLOPO_<n>` | a FLOPO class | allocated by the ontology release; this package only reads the registry |

The FAC signature contains the part, the quality, values, numbers and unit, scoped negation,
seasons, developmental stages and nested parts. It leaves out the taxon, the source, offsets, the
extractor, confidence and modality. So two floras that say the same thing share one `FAC_` class.
