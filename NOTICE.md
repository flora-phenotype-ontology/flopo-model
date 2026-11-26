# Third-party material

The code and data of this repository are by the FLOPO developers (BSD 3-Clause for code, CC0 for
data; see `LICENSE` and `LICENSE-data.txt`), except the following, which keep their own licences.

| Files | Derived from | Licence |
|---|---|---|
| `flopo_model/data/config/po_lexicon.tsv`, `examples/data/ont/plant_ontology.obo` (a subset of terms) | Plant Ontology (PO), https://github.com/Planteome/plant-ontology | CC BY 4.0 |
| `flopo_model/data/config/pato_lexicon.tsv`, `examples/data/ont/quality.obo` (a subset of terms) | Phenotype And Trait Ontology (PATO), https://github.com/pato-ontology/pato | CC BY 4.0 |
| `flopo_model/data/ontology/imports/go_import.owl` | Gene Ontology (GO), release 2026-06-15, module of the FLOPO release | CC BY 4.0 |
| `flopo_model/data/ontology/imports/bspo_terms.txt`, `bspo_import.sha256` | term list and checksum of the Biological Spatial Ontology (BSPO) module, release 2023-05-27 | CC BY 4.0 (BSPO) |
| `examples/data/config/flopo_id_registry.tsv`, `valid_combinations.tsv` | rows of the FLOPO tables (flopoontology repository) | CC0 |

The PO and PATO subsets in `examples/data/ont/` contain the stanzas of the terms used by the example
and the tests, with their ancestors; they are not the full ontologies.
