# Usage

Every step is a subcommand of `flopo-model`:

```text
flopo-model [--data-dir DIR] COMMAND [ARGS...]
flopo-model COMMAND --help
```

`--data-dir` (or the environment variable `FLOPO_DATA_DIR`) names the data directory: where the
ontologies and tables are read from ([reference.md](reference.md#data-directory)). The examples
below use the small data directory of the example and are run from the root of the repository:

```bash
export FLOPO_DATA_DIR=examples/data
mkdir -p out
```

The outputs shown are those of the included example. Long JSON reports are shortened (`...`).

| Command | Step | Needs |
|---|---|---|
| [`check`](#check) | data-model check | Python |
| [`gate`](#gate) | gates: accepted, review, blocked | Python |
| [`missing-bearers`](#missing-bearers) | route statements without a part | Python |
| [`shapes`](#shapes) | ShEx shapes and SPARQL rules of the record RDF | `pyshex` |
| [`class-check`](#class-check) | reasoner checks: ELK, and HermiT with `--complete` | Java, ROBOT, full FLOPO/PO/PATO |
| [`to-rdf`](#to-rdf) | plain RDF records | Python |
| [`to-owl`](#to-owl) | OWL annotation classes | Python |
| [`assertions`](#assertions) | OWL module of a source: statements, taxon axioms, provenance | Python |
| [`load-db`](#load-db) | SQLite database | Python |
| [`taxa`](#taxa) | taxon identifiers of printed names | Python; network only with `--online` |
| [`registry`](#registry-and-combinations) | FLOPO identifier registry from `flopo.owl` | Python, `flopo.owl` |
| [`combinations`](#registry-and-combinations) | seed table of allowed part–quality pairs | Python |

## check

The data-model check (`flopo_model.verify.data_model`). It validates every segment and assertion
against the LinkML schema, the provenance contract, the ontology catalogues and the rules of the
annotation patterns.

```bash
flopo-model check examples/annotations.jsonl --stage gated \
    --require-annotation-class --strict-source-statements -o out/check.json
```

```json
{
  "stage": "gated",
  "segments": 2,
  "assertions": 11,
  "annotation_classes": 11,
  "source_statements": 11,
  "unresolved_spans": 0,
  "gate_statuses": {"accepted": 11},
  "errors": 0,
  "errors_by_code": {},
  "ok": true
}
```

Options:

- `--stage extracted|composed|gated`: what the file is expected to contain. `gated` requires a
  gate result on every assertion.
- `--require-annotation-class`: every assertion that can be a class must name its `FAC_` IRI.
- `--strict-source-statements`: every assertion must point to a source statement.
- `--no-catalog-check`: do not check identifiers against the PO, PATO and FLOPO tables.
- `--db FILE`: also check a SQLite database loaded from the file (see `load-db`).
- `--po-lexicon`, `--pato-lexicon`, `--flopo-registry`: other tables than those of the data
  directory.

The exit status is 1 when there is an error. `errors_by_code` counts the errors by rule, and
`error_examples` shows some of them. For example, a range whose extreme lies inside the usual
range ("sepals (3.5-)3-4 mm") gives `extreme_not_outside_usual_range`. The rule codes are listed
in each pattern page ([patterns/](patterns/README.md)).

## gate

The gates (`flopo_model.verify.gates`) set `gate.status` of every assertion to `accepted`,
`review` or `blocked`, with the reasons, and add the FLOPO class of the part–quality pair.

```bash
flopo-model gate examples/annotations.jsonl -o out/gated.jsonl
```

```json
{
  "segments": 2,
  "assertions": 11,
  "unresolved_spans": 0,
  "statuses": {"accepted": 11},
  "combinations": 14,
  "registry_eq": 42,
  "attribute_pato_terms": 299,
  "out": "out/gated.jsonl"
}
```

`--accepted-out`, `--review-out` and `--blocked-out` write the three groups to separate files.
`--combinations`, `--registry`, `--pato-lexicon`, `--po-lexicon` name other tables. Only
`accepted` assertions get a taxon axiom in the OWL module.

## missing-bearers

Statements whose part was not found are kept as unresolved spans with the reason
`missing_or_unsupported_bearer`. `missing-bearers` (`flopo_model.verify.missing_bearers`) groups
them: a part that PO has (to be reused), a concept that FLOPO lacks (to be reviewed), or a question
of which part the words belong to. `examples/unresolved.jsonl` has two such statements.

```bash
flopo-model missing-bearers examples/unresolved.jsonl -o out/bearer-routing.tsv \
    --accepted-existing-output out/accepted.tsv \
    --concept-review-output out/concept-review.tsv \
    --attachment-review-output out/attachment-review.tsv
```

```text
rank  group_key  bearer_label         disposition                candidate_po_id  candidate_po_label
1     margin     organ margin         reuse_existing_po          PO_0020128       leaf margin
2     throat     floral-organ throat  flopo_extension_candidate
```

`--concept-proposals FILE` adds the text of reviewed concept proposals to the concept-review rows
(the columns are described in `load_local_proposals`).

## shapes

The RDF side of the patterns (`flopo_model.verify.shapes`). For each pattern, up to
`--per-pattern` records (default 25) that use it are written as RDF records and checked against
the ShEx shape of the pattern; then the SPARQL rules that compare two values of a record run on all
of them. Needs `pyshex` (`pip install -e '.[shex]'`).

```bash
flopo-model shapes examples/annotations.jsonl
```

```text
02 bounded measurement                 BoundedMeasurement                1/1    conform
03 count of parts                      CountOfParts                      1/1    conform
05 range with extremes                 RangeWithExtremes                 1/1    conform
07a alternatives of one attribute      AlternativesOfOneAttribute        1/1    conform
15 absence of a part                   AbsenceOfAPart                    1/1    conform
16 quality of a whole towards its parts QualityOfWholeTowardsParts        1/1    conform
01 approximate value                   ApproximateValue                  no record in the sample
...
rule extreme_outside_usual_range                        ok
rule range_low_not_above_high                           ok
...
```

`--json FILE` writes the report. The exit status is 1 when a record fails a shape or a rule.

## class-check

The reasoner checks (`flopo_model.verify.annotation_class_check`). The annotation classes of one
source are merged with FLOPO, PO, PATO and the plant GO module and classified with ELK through
ROBOT. A class that is unsatisfiable, and two statements of one taxon that contradict each other,
are set to `review` in the annotation file, which is rewritten in place. With `--complete`, HermiT
checks one taxon at a time on the axioms as published and only reports.

Needs Java, ROBOT (`robot` on the `PATH`, `FLOPO_ROBOT`, or `ROBOT_JAR=/path/to/robot.jar`), and a
data directory with `ontology/flopo.owl`, `ont/plant_ontology.obo`, `ont/quality.obo` and
`ontology/imports/go_import.owl` (the last one is shipped). Work files go to `FLOPO_CACHE`
(default `.flopo-cache`). Without ROBOT the step reports `skipped` and changes nothing.

```bash
export FLOPO_DATA_DIR=/path/to/full-data ROBOT_JAR=/path/to/robot.jar
cp examples/annotations.jsonl out/example-annotated.jsonl
flopo-model class-check example --annotated out/example-annotated.jsonl --derived out
flopo-model class-check example --annotated out/example-annotated.jsonl --derived out --complete
```

The first command prints a JSON summary and writes `out/example-unsatisfiable.tsv` and
`out/example-taxon-contradictions.tsv`; the second writes `out/example-taxon-consistency.tsv`
with the taxa that are not consistent. On the example, with the FLOPO release of 2026-11-24:

```json
{"source": "example", "classes": 11, "unsatisfiable": 0, "statements": 0, "marked": 0,
 "taxa_checked": 1, "taxon_contradictions": 0, "taxon_statements_marked": 0, "note": "", ...}
{"source": "example", "taxa": 2, "inconsistent": 0, "timeout": 0, "error": 0, "note": "", ...}
```

ELK checks one taxon (*Planta altera*, the only one with an absence beside other statements);
HermiT checks both. The first argument names the source; it is used for the report file names.
The tests show both checks finding contradictions ("leaves absent" beside "leaves glabrous",
`tests/test_annotation_class_check.py`). How the two reasoners differ is explained in
[phene-consistency.md](phene-consistency.md).

## to-rdf

Plain RDF records (`flopo_model.rdf.records`): one `fb:TraitRecord` per assertion and one
`fb:PendingStatement` per unresolved span.

```bash
flopo-model to-rdf examples/annotations.jsonl -o out/records.ttl
```

```json
{"records": 11, "pending": 0, "triples": 198, "out": "out/records.ttl", "gate_accepted": 11}
```

`--source NAME` sets the source key (default: the file name without suffix); the format follows
the suffix of the output (`.ttl`, `.nt`, `.jsonld`, `.rdf`) or `--format`. The record of "4-9 cm
long" is shown in the [README](../README.md#how-one-statement-is-represented).

## to-owl

The annotation classes (`flopo_model.owl.annotation_extension`): every distinct phenotype
expression gets a `FAC_` class, defined once with `EquivalentClasses`.

```bash
flopo-model to-owl examples/annotations.jsonl -o out/classes.ttl \
    --annotated-jsonl out/annotated.jsonl --registry out/fac-registry.tsv
```

```json
{
  "annotation_classes": 11,
  "numeric_classes": 4,
  "disjunctive_classes": 1,
  "ontology_iri": "http://phenomebrowser.net/flopo/annotation-extension",
  "triples": 543,
  ...
}
```

`--annotated-jsonl` writes the input again with `phenotype_class_iri` set on every assertion that
can be a class. `--registry` writes the table of classes (IRI, digest, canonical signature). A
`.ofn` output (OWL functional syntax) needs ROBOT; Turtle, RDF/XML, N-Triples and JSON-LD do not.
`--no-imports` leaves out the `owl:imports` of FLOPO and the BSPO module.

## assertions

The OWL module of a source (`flopo_model.owl.assertions`): source statements, one formal assertion
per statement linked to its `FAC_` class, provenance, and a taxon axiom
`Taxon SubClassOf 'has phenotype' some FAC_...` for each accepted, unqualified statement.

```bash
flopo-model assertions examples/annotations.jsonl -o out/assertions.ttl
```

```json
{
  "annotation_classes": 11,
  "numeric_descriptions": 4,
  "disjunctive_descriptions": 1,
  "qualified_or_nonlogical": 1,
  "triples": 845,
  ...
}
```

`qualified_or_nonlogical` is "Flowers usually yellow": it is kept as an assertion with its
modality, without a taxon axiom. `--unqualified-meta-only` makes no taxon axiom for any statement
without an explicit universal cue. `--embed-annotation-classes` copies the class definitions into
the module.

## load-db

Loads an annotation file into a new SQLite database with the schema `flopo_model/db/schema.sql`
(segments, source statements, annotation classes, assertions, unresolved spans). The file must not
exist yet, so that nothing is loaded twice.

```bash
flopo-model load-db examples/annotations.jsonl --db out/example.sqlite
flopo-model check examples/annotations.jsonl --stage gated --db out/example.sqlite
```

```json
{"segments": 2, "assertions": 11, "source_statements": 11, "unresolved_spans": 0,
 "annotation_classes": 11, "db": "out/example.sqlite"}
```

## taxa

The taxon identifier of each printed name (`flopo_model.taxon`), by the rule in
[concepts.md](concepts.md#identifiers).

```bash
printf 'Planta exemplaris\nPlanta altera\n' > out/names.txt
flopo-model taxa out/names.txt
```

```text
name               taxon_iri                                                     label
Planta exemplaris  http://phenomebrowser.net/flopo/taxon/name/Planta_exemplaris  Planta exemplaris
Planta altera      http://phenomebrowser.net/flopo/taxon/name/Planta_altera      Planta altera
```

The example names are not real, so neither WFO nor WCVP knows them and they keep their printed
form. `--wfo-cache FILE --online` asks the Global Names Verifier for names that are not yet in
the cache (network); `--wcvp FILE` names Kew's WCVP names file (default
`wcvp/wcvp_names.csv` in the data directory); `--bryophyte NAME` marks a moss, liverwort or
hornwort.

## registry and combinations

These build the tables that the gates read from a FLOPO release. They are normally taken from the
flopoontology repository ([reference.md](reference.md#data-directory)).

```bash
flopo-model registry /path/to/flopo.owl -o data/config/flopo_id_registry.tsv
flopo-model combinations data/config/flopo_id_registry.tsv -o data/config/valid_combinations.tsv
```

`registry` writes one row per FLOPO class: IRI, number, label, canonical signature (`EQ|PO_...|PATO_...`
and other forms) and whether it is deprecated. `combinations` writes the part–quality pairs of the
registry as a seed table; the table of the ontology repository also holds the pairs added by
curators.
