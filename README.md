# flopo-model

flopo-model is the annotation data model of the Flora Phenotype Ontology (FLOPO): the schema of a
trait statement taken from a flora, the annotation patterns, and the normalisation of values,
units and taxon names. It checks annotation files against the model (data-model rules, gates,
ShEx shapes, reasoner checks with ELK and HermiT). It converts checked annotations to plain RDF
records and to OWL classes that a reasoner can classify under FLOPO.

## The FLOPO repositories

| Repository | What it holds | Relation to this one |
|---|---|---|
| [flopoontology](https://github.com/flora-phenotype-ontology/flopoontology) | the ontology and its release process | gives the FLOPO classes, the identifier registry and the allowed part–quality pairs that the checks read |
| flopo-extract | reads flora descriptions and writes trait statements as annotations (language-model extraction) | writes the annotation files this package checks; may depend on `flopo_model` |
| **flopo-model** (this one) | the data model, the patterns, normalisation, the checks, conversion to RDF and OWL | depends on neither flopo-extract nor flopo-atlas |
| flopo-atlas | the web site that serves the annotated traits | reads the RDF records this package writes; may depend on `flopo_model` |
| FLOPOVision | trait recognition from photographs | none |

## Install

Python 3.11 or later.

```bash
git clone https://github.com/flora-phenotype-ontology/flopo-model.git
cd flopo-model
python -m venv .venv            # or: uv venv
. .venv/bin/activate
pip install -e '.[dev]'         # dev adds pytest and pyshex (pyshex is needed by `flopo-model shapes`)
pytest                          # offline, no API key
```

The reasoner checks (`flopo-model class-check`) also need Java, [ROBOT](https://robot.obolibrary.org/)
and the full FLOPO, PO and PATO files. Everything else runs with Python alone.

## Quick start on the included example

`examples/annotations.jsonl` holds two short plant descriptions written for this example, each
with its trait statements as the annotator of the extraction pipeline wrote them. `examples/data/`
is a small data directory: subsets of PO, PATO and of the FLOPO tables, enough for the example.

```bash
export FLOPO_DATA_DIR=examples/data
mkdir -p out

# 1. Validate: the data-model check, then the gate
flopo-model check examples/annotations.jsonl --stage gated --require-annotation-class --strict-source-statements
flopo-model gate examples/annotations.jsonl -o out/gated.jsonl

# 2. Validate the RDF side: the ShEx shapes and SPARQL rules of the patterns
flopo-model shapes examples/annotations.jsonl

# 3. Convert: plain RDF records, OWL annotation classes, and the OWL module with the taxon axioms
flopo-model to-rdf examples/annotations.jsonl -o out/records.ttl
flopo-model to-owl examples/annotations.jsonl -o out/classes.ttl
flopo-model assertions examples/annotations.jsonl -o out/assertions.ttl
```

`check` prints a JSON report that ends with `"ok": true` (exit status 0). A broken record makes it
name the rule that is broken and exit with status 1. `gate` sets all 11 statements of the example
to `accepted`. `shapes` lists the patterns it found in the example, with `conform` for each.
[docs/usage.md](docs/usage.md) shows the output of every command.

### How one statement is represented

The description of *Planta exemplaris* says "Leaves alternate, elliptic or ovate, 4-9 cm long,
glabrous." One of its statements is "4-9 cm long", said of the leaves. In the annotation file it
is one assertion (abridged):

```json
{"po_id": "PO_0025034", "pato_id": "PATO_0000122",
 "value_low": 4.0, "value_high": 9.0, "unit": "cm",
 "source_text": "4-9 cm long", "source_start": 57, "source_end": 68,
 "source_statement_id": "statement-f0db22a72607ea22bf173863",
 "frequency_qualifier": "unspecified", "value_qualifier": "exact",
 "gate": {"status": "accepted", "flopo_iri": "http://purl.obolibrary.org/obo/FLOPO_0001133"},
 "phenotype_class_iri": "http://phenomebrowser.net/flopo/annotation-class/FAC_20e8708942a1bde6ae14bcb251c6f525"}
```

The part is a Plant Ontology class (leaf, PO:0025034), the quality a PATO class (length,
PATO:0000122). The words and their offsets in the description are kept. `to-rdf` writes the
assertion as a record, which the web site and SPARQL queries read:

```turtle
<http://phenomebrowser.net/flopo/flora-assertion/069f255e36d74e2f0da8e1a4a383> a fb:TraitRecord ;
    rdfs:label "leaf length 4–9 cm" ;
    fb:taxon <http://phenomebrowser.net/flopo/taxon/name/Planta_exemplaris> ;
    fb:bearer obo:PO_0025034 ;
    fb:quality obo:PATO_0000122 ;
    fb:low 4.0 ; fb:high 9.0 ; fb:unit obo:UO_0000015 ; fb:unitSymbol "cm" ;
    fb:flopoClass obo:FLOPO_0001133 ;
    fb:phenotypeClass <http://phenomebrowser.net/flopo/annotation-class/FAC_20e8708942a1bde6ae14bcb251c6f525> ;
    fb:status "accepted" ;
    fb:text "4-9 cm long" .
```

`to-owl` defines the annotation class once, as a phene (a quality of the plant). In Manchester
syntax, with labels:

```text
FAC_20e87089...  EquivalentTo:
    'flora phenotype' and 'phenotype of' some
        ('has part' some (leaf and 'has characteristic' some
            (length and has_magnitude some xsd:decimal[>= 4.0, <= 9.0]
                    and has_value_unit some centimeter)))
```

`assertions` writes `'Planta exemplaris' SubClassOf 'has phenotype' some FAC_20e87089...`, with
the provenance of the statement. "Flowers usually yellow" in the second description gets a record
and a class as well, but no taxon axiom: "usually" does not hold of every plant of the taxon.
[docs/concepts.md](docs/concepts.md) explains the parts of the model.

### Your own annotation file

Point `FLOPO_DATA_DIR` at a data directory with the full tables (PO, PATO, the FLOPO registry and
the allowed pairs; [docs/reference.md](docs/reference.md#data-directory) says where to get them)
and run the same commands on your file. The file format is in
[docs/reference.md](docs/reference.md#annotation-file).

## Documentation

| Page | Content |
|---|---|
| [docs/concepts.md](docs/concepts.md) | concepts and data flow: statement, assertion, record, class, taxon axiom, identifiers |
| [docs/usage.md](docs/usage.md) | every command, with a worked example |
| [docs/reference.md](docs/reference.md) | annotation file format, data directory and tables, configuration, the checks |
| [docs/development.md](docs/development.md) | tests, layout of the code, how to add a pattern or a rule |
| [docs/patterns/](docs/patterns/README.md) | the annotation patterns 00 to 25, one page each |
| [docs/annotation-model.md](docs/annotation-model.md) | the design of the assertion and observation model |
| [docs/context-patterns.md](docs/context-patterns.md) | stage, state, surface and region of the bearer |
| [docs/phene-consistency.md](docs/phene-consistency.md) | phenotypes as phenes, and the ELK and HermiT checks |

## What is not covered

- Extraction from flora texts (flopo-extract), the web site (flopo-atlas) and the ontology release
  (flopoontology) are in their own repositories.
- The large generated tables and the source ontologies are not included; see
  [docs/reference.md](docs/reference.md#data-directory).
- In the tests, the reasoner checks replay recorded answers of ELK and HermiT. A live run needs
  ROBOT, Java and the full ontologies.

## Licence

Code: BSD 3-Clause ([LICENSE](LICENSE)). Data, shapes and the annotation model: CC0
([LICENSE-data.txt](LICENSE-data.txt)). Third-party material and its licences are listed in
[NOTICE.md](NOTICE.md).
