# Development

## Tests

```bash
python -m venv .venv && . .venv/bin/activate     # or: uv venv
pip install -e '.[dev]'
pytest
```

The tests run offline, without an API key, ROBOT or Java. `tests/conftest.py` sets the data
directory to `examples/data` before the package is imported. The tests that need something outside
Python stand in for it:

| Outside thing | In the tests |
|---|---|
| the language-model annotator of flopo-extract | `tests/data/annotator-records.json`: the records it wrote for the test sentences of `tests/test_annotation_patterns.py` |
| ELK and HermiT through ROBOT | `tests/data/reasoner-answers.json`: their answers for the inputs of `tests/test_annotation_class_check.py` (mode `recorded`) |
| the Global Names Verifier | a fake opener in `tests/test_taxon_identity.py` |
| WCVP | a few rows written in `tests/test_wcvp_names.py` |

The `live` variants of the reasoner tests (the fixture `reasoner` runs each test as `recorded`
and as `live`) and the tests that need `ROBOT_JAR` are skipped unless the tools are there. To run
them, and to record the reasoner answers again:

```bash
FLOPO_TEST_DATA_DIR=/path/to/flopoontology ROBOT_JAR=/path/to/robot.jar \
    pytest tests/test_annotation_class_check.py tests/test_annotation_model.py tests/test_owl_io.py
FLOPO_RECORD_REASONER=1 FLOPO_TEST_DATA_DIR=... ROBOT_JAR=... pytest tests/test_annotation_class_check.py -k live
```

`FLOPO_TEST_DATA_DIR` is a data directory with the full FLOPO, PO and PATO files (a checkout of
the flopoontology repository has them). The reasoner tests then build the merged closure once per
session, which takes some minutes.

The GitHub workflow `.github/workflows/tests.yml` runs `pytest` on Python 3.11 to 3.13 and then the
quick start of the README.

## Layout

```text
flopo_model/
  cli.py              the flopo-model command
  paths.py            the data directory
  schema/             LinkML schema, generated Pydantic models and SQL DDL
  annotation/         provenance (source statements), operands and modifiers, qualitative
                      relations, positional scope, readers of patterns 19-25
  normalize/          numbers and units (measurement.py), clause boundaries (text.py)
  vocab/              PO/PATO lexicons, the PATO attribute graph, organ headings
  owl/                annotation classes (annotation_class.py), the FAC module
                      (annotation_extension.py), the source module (assertions.py), phenes,
                      carriers, positions, ROBOT I/O, the classification closure
  rdf/                RDF records (records.py) and term labels and groups (vocab.py)
  verify/             data-model check, gates, missing bearers, shapes, reasoner checks
  ids/                FLOPO identifier registry and the seed of allowed pairs
  taxon/              WFO lookup, WCVP/IPNI match, plant group, the taxon identifier rule
  db/                 SQLite schema and loader
  java/               PheneTaxonConsistency.java (HermiT per taxon)
  data/               shipped tables, shapes, annotation model ontology
examples/             the example annotation file and its small data directory
tests/                pytest tests and recorded fixtures
docs/                 this documentation and the pattern pages
```

## Where things come from

The code was taken from the FLOPO 2.0 pipeline of the flopoontology repository and kept as it was,
apart from imports, paths and configuration. Three modules were cut out of larger ones:

- `flopo_model/rdf/records.py` is the record writer of the atlas build, without the atlas's own
  data (merged ranges, contradictions between sources, places, copies of descriptions).
- `flopo_model/taxon/identity.py` is the taxon rule of the atlas build.
- `flopo_model/vocab/` and `flopo_model/normalize/text.py` hold the few functions of the extraction
  modules that the checks call (lexicon lookup, the PATO attribute graph, clause boundaries).

Left out, because they belong to other repositories or are no longer used: the extraction engines
and the language-model clients (flopo-extract), the record passes that change annotations after
extraction (bryophyte parts, carriers, positions; flopo-extract), the atlas build and deploy
(flopo-atlas), the release tools of the ontology (flopoontology), the machine-review campaigns, the
recovery scripts and migrations of earlier stages, and the older Global Names client
(`taxon/normalize.py`, replaced by `taxon/wfo.py`).

## Adding to the model

**A new annotation pattern.**

1. Add the slot to `flopo_model/schema/flopo_trait.yaml` and regenerate the models:
   `gen-pydantic flopo_model/schema/flopo_trait.yaml > flopo_model/schema/flopo_trait_models.py`
   and `gen-sqlddl ... > flopo_model/schema/flopo_trait_ddl.sql` (LinkML, not a dependency of the
   package).
2. Write its data-model rules in `pattern_issues` of `flopo_model/verify/data_model.py`, each with
   a rule code.
3. Write its OWL in `flopo_model/owl/assertions.py` (`_phenotype_expression`), or say why it has no
   class (then the data-model check must require that `phenotype_class_iri` is empty). If the slot
   changes what the phenotype is, add it to the canonical signature in
   `flopo_model/owl/annotation_class.py`, emitted only when present, so that existing `FAC_`
   identifiers stay the same.
4. Write its record triples in `flopo_model/rdf/records.py`, a ShEx shape in
   `flopo_model/data/shapes/flopo-annotation-patterns.shex` and, for comparisons of two values, a
   SPARQL rule in `rules.rq`; add the pattern to `PATTERNS` in `flopo_model/verify/shapes.py`.
5. Write `docs/patterns/NN-name.md` (wording, record, OWL, RDF, rules, literature) and add it to
   the table of `docs/patterns/README.md`.
6. Add tests: a conforming and a broken record in `tests/test_annotation_pattern_shapes.py`, and the
   rules in `tests/test_annotation_patterns.py` or a new test file.

**A new table.** Put it under `flopo_model/data/config/` if it is small and written by the project;
read it through `flopo_model.paths.data_file("config/<name>.tsv")`. A large generated table stays
out of the repository: document where to get it in [reference.md](reference.md#data-directory).

**A new command.** Give the module a `main()` that reads `sys.argv` with `argparse`, and add it to
`COMMANDS` in `flopo_model/cli.py`.
