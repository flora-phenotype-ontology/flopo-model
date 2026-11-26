# Reference

## Annotation file

An annotation file is JSON Lines: one JSON object per line, one object per *segment* (one
description, or one organ block of a description, of one taxon). The authority for every field is
the LinkML schema `flopo_model/schema/flopo_trait.yaml`; `flopo_model/schema/flopo_trait_models.py`
(Pydantic) and `flopo_model/schema/flopo_trait_ddl.sql` are generated from it. The root class is
`TraitExtraction`.

### Segment

| Field | Meaning |
|---|---|
| `source` | the source collection (a flora) |
| `source_id` | the document or entry within the source |
| `source_segment_index` | zero-based occurrence of the segment within the document |
| `taxon`, `taxon_family`, `taxon_rank` | the taxon as printed |
| `organ` | the organ heading of the segment, or `description` |
| `language` | `en`, `fr`, ...; segments in Arabic are skipped by `to-rdf` |
| `text` | the text of the segment; all offsets refer to it |
| `source_statements` | list of `SourceStatement`: `statement_id`, `verbatim_text`, `start`, `end`, `language` |
| `assertions` | list of `TraitAssertion` |
| `unresolved_spans` | list of `UnresolvedTraitSpan`: words that could not be made an assertion, with `reason` |
| `term_mentions` | optional term mentions found in the text |
| `annotation_extension_iri` | the ontology that defines the `phenotype_class_iri` targets |

### Assertion (`TraitAssertion`)

The main fields; the schema has the rest, with a description of each.

| Group | Fields |
|---|---|
| what | `po_id` (the part, PO or FLOPO), `pato_id` (the quality, or its attribute), `value_terms` and `value_operator` (`atomic`, `one_of`, `all_of`), `value_union_scope`, `value_operands` |
| numbers | `value_low`, `value_high`, `value_low_inclusive`, `value_high_inclusive`, `unit`, `value_min_extreme`, `value_max_extreme`, `maximum_at_least`, `extent`, `ratio_numerator`, `ratio_denominator` |
| context | `bearer_context_qualities`, `developmental_stage_contexts`, `season_contexts`, `bearer_scope`, `part_restrictions`, `bearer_whole`, `bearer_container`, `towards`, `carrier`, `count_word`, `count_position`, `presence_variable`, `specimen_condition`, `qualitative_value_relation` |
| how it was said | `negated`, `negation_scope` (`quality` or `absence`), `frequency_qualifier`, `epistemic_modality`, `value_qualifier`, `degree_qualifier`, `modality_text` and offsets |
| where from | `source_text`, `source_start`, `source_end`, `source_statement_id`, `extractor`, `mapping_provenance` |
| results | `composition` (status of the composition check), `gate` (`status`, `reasons`, `flopo_iri`, `flopo_status`, ...), `phenotype_class_iri` |

Identifiers are written as local ids with an underscore (`PO_0025034`, `PATO_0000122`,
`FLOPO_0988009`). Each pattern page in [patterns/](patterns/README.md) shows the fields that pattern
uses.

## Data directory

Every step reads its tables and ontologies by a path relative to a data directory, in the layout
of the flopoontology repository. `flopo_model.paths.data_file` looks in this order:

1. the directory in the environment variable `FLOPO_DATA_DIR` (or `flopo-model --data-dir`);
2. the current directory;
3. the data shipped with the package, `flopo_model/data/`.

The default paths are read when a module is imported, so set `FLOPO_DATA_DIR` before. Most commands
also take explicit paths (`--pato-lexicon`, `--registry`, ...).

| Path | Read by | Shipped | Where to get it |
|---|---|---|---|
| `config/po_lexicon.tsv` | check, gate, to-owl, missing-bearers | yes | derived from PO (see NOTICE.md) |
| `config/pato_lexicon.tsv` | check, gate, to-owl, assertions, class-check | yes | derived from PATO |
| `config/flora_union_pairs.tsv` | check (pattern 07) | yes | reviewed pairs of values; kept up to date in flopoontology |
| `config/flopo_flora_value_terms.tsv` | check | yes | FLOPO value terms and their attributes |
| `config/extent_qualities.tsv` | check (pattern 20) | yes | |
| `config/bearer_positions.tsv`, `config/flopo_positioned_parts.tsv` | to-owl, assertions, to-rdf (pattern 18) | yes | |
| `config/reviewed_local_bearers.tsv` | missing-bearers | yes | |
| `config/bryophyte_families.tsv` | taxa, to-rdf | yes | |
| `config/flopo_id_registry.tsv` | check, gate, to-owl, to-rdf (labels) | no (about 2.8 MB); a subset in `examples/data` | `config/` of flopoontology, or `flopo-model registry flopo.owl -o ...` |
| `config/valid_combinations.tsv` | gate | no (about 2.8 MB); a subset in `examples/data` | `config/` of flopoontology |
| `ont/plant_ontology.obo` | missing-bearers, positional checks, to-rdf (labels), class-check | no; a subset in `examples/data` | PO, `http://purl.obolibrary.org/obo/po.obo`, or `ont/` of flopoontology |
| `ont/quality.obo` | check, gate (attribute families), to-rdf (labels), class-check | no; a subset in `examples/data` | PATO, `http://purl.obolibrary.org/obo/pato.obo`, or `ont/` of flopoontology |
| `ontology/flopo.owl` | class-check; FLOPO synonyms in `flopo_model.rdf.vocab` | no | `ontology/` of flopoontology (the release) |
| `ontology/imports/go_import.owl` | class-check | yes | |
| `ontology/imports/bspo_terms.txt` | positional checks (pattern 18, regions) | yes | |
| `shapes/flopo-annotation-patterns.shex`, `shapes/rules.rq` | shapes | yes | |
| `wcvp/wcvp_names.csv` | taxa | no | Kew's World Checklist of Vascular Plants download (pipe-separated `wcvp_names.csv`) |
| `wcvp/match/ipni-matches.tsv` | `flopo_model.taxon.wcvp.load_ipni_table` | no | a table of earlier WCVP matches, one row per printed name |

The quickest full data directory is a checkout of the flopoontology repository: it has `config/`,
`ont/` and `ontology/` in this layout. Use the same version of the registry, the allowed pairs and
`flopo.owl`; the checks compare identifiers between them.

A missing PO or PATO file makes the related checks weaker or skips them (for example, the gate
cannot tell the attribute of an "or" without `quality.obo`). A missing registry makes the FLOPO
identifier checks fail. The small `examples/data` directory is enough for the example and the tests,
not for other files.

## Configuration

| Variable | Meaning | Default |
|---|---|---|
| `FLOPO_DATA_DIR` | data directory (above) | the current directory, then the package data |
| `FLOPO_ROBOT` | the ROBOT command | `robot` on the `PATH` |
| `ROBOT_JAR` | path to `robot.jar`, run with `java -jar`; also the class path of the HermiT check | none |
| `FLOPO_CACHE` | work directory of `class-check` (the merged ontology closure is kept there) | `.flopo-cache` |

No step needs a network connection or an API key, except `flopo-model taxa --online` (Global
Names Verifier) and the download of the data files.

## Checks

### Data-model check (`check`)

`flopo_model.verify.data_model.validate_jsonl` reports one issue per broken rule, with a code. The
groups of rules:

- **Schema**: every segment and assertion parses with the generated Pydantic models of the LinkML
  schema; enumerations (modality, operators, contexts) take only their listed values.
- **Provenance**: offsets are inside the text and the words at the offsets are the stated words;
  every assertion points to a source statement that covers its cue (with
  `--strict-source-statements`, always); statement ids are unique per source.
- **Catalogues**: PO, PATO and FLOPO identifiers exist in the lexicons and the registry
  (`--no-catalog-check` turns this off).
- **Values**: numbers are finite; a bound needs a number; units are supported; an operator
  matches its values; operands match the values and their cues lie inside the operand.
- **Classes**: with `--require-annotation-class`, an assertion that can be a class names the
  `FAC_` IRI computed from its content; an assertion that cannot (specimen condition, variable
  presence, lower bound on the maximum, a count at a position, a qualitative continuum) names none.
- **Patterns**: `pattern_issues` holds the rules of the annotation patterns, for example
  `extreme_not_outside_usual_range`, `across_attributes_pair_not_reviewed`,
  `maximum_at_least_with_range`, `carrier_does_not_follow_from_part_and_value`,
  `counterpart_position_unknown`. Each pattern page lists its rules.
- **Database** (`--db`): the SQLite file holds the same counts, foreign keys are intact.

### Gates (`gate`)

`flopo_model.verify.gates.check_assertion` gives each assertion a status:

| Status | Meaning |
|---|---|
| `accepted` | safe for the OWL build: verbatim source span, allowed part–quality pair, every "or" represented, modality and contexts consistent |
| `review` | kept and visible, not counted as accepted (a new part–quality pair, an unexplained "or", a doubtful PATO sense, a contradiction found by `class-check`, ...) |
| `blocked` | not usable (offsets wrong, a blocked pair, a value outside the PATO attribute, ...) |

The `reasons` name each finding, for example `invalid_source_offsets`,
`atomic_clause_contains_disjunction`, `measurement_missing_unit`, `nested_po_pato_novel`,
`pato_attribute_trait_manual_review`, `unsatisfiable_annotation_class` (set by `class-check`) and
`contradiction_within_taxon` (set by `class-check`). The gate also sets `flopo_iri` and
`flopo_status` (`existing` when the registry has the part–quality class).

### Shapes (`shapes`)

`flopo_model/data/shapes/flopo-annotation-patterns.shex` has one ShEx shape per pattern, each
including the shape `TraitRecord` (taxon, source, part, quality, status, negation, words, label).
`flopo_model/data/shapes/rules.rq` has SPARQL queries for what ShEx cannot state (comparisons of
two values of one record); each query selects the records that break its rule. The check samples
records per pattern; the data-model rules run on every record.

### Reasoner checks (`class-check`)

- **ELK** (every run): the annotation classes of a source with their bearer axioms
  (`'has phenotype' some C SubClassOf Y`), plus one class per taxon, merged with the
  classification closure of FLOPO, PO, PATO and plant GO. ELK reads the OWL 2 EL part: unions,
  complements and number ranges are passed over (a class with a number range gets a second bearer
  axiom without the number). Unsatisfiable classes and contradicting statements of a taxon are set
  to `review`.
- **HermiT** (`--complete`): one taxon at a time, on a locality module of its own definitions,
  with the functional `'phenotype of'` and without bearer axioms
  (`flopo_model/java/PheneTaxonConsistency.java`). It reports and marks nothing.

[phene-consistency.md](phene-consistency.md) gives the reasons for this design and what each
reasoner finds and misses.

## Vocabularies

| Prefix | Namespace | Defined in |
|---|---|---|
| `flopoann:` | `http://phenomebrowser.net/flopo/annotation/` | `flopo_model/data/ontology/flopo-annotation-model.ttl` (classes such as `SourceStatement`, `FloraAssertion`; properties such as `phenotype_class`, `has_magnitude`, `has_value_unit`, `present_during`) |
| `fb:` | `http://phenomebrowser.net/flopo/browse#` | the record properties written by `flopo_model.rdf.records` (`fb:TraitRecord`, `fb:taxon`, `fb:bearer`, `fb:quality`, `fb:low`, `fb:high`, `fb:unit`, ...); the shapes describe them |
| `obo:` | `http://purl.obolibrary.org/obo/` | PO, PATO, FLOPO, UO, RO, BFO, ECO, BSPO, ENVO |

The record of a source and of a pending statement use the IRIs that the atlas publishes:
`http://phenomebrowser.net/flopo/saudi-flora/source/<key>` and
`http://phenomebrowser.net/flopo/saudi-flora/pending/<digest>` (`SOURCE_NS` and `PENDING_NS` in
`flopo_model.rdf.records`). The path segment `saudi-flora` is historical: the atlas began with the
Saudi floras.
