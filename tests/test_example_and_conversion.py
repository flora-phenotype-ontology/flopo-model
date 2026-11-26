"""The main steps on the included example (README quick start), and the RDF records.

``examples/annotations.jsonl`` holds two annotated descriptions written for the example and
annotated by the extraction pipeline. The data directory is ``examples/data`` (tests/conftest.py).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from rdflib import OWL, RDF, RDFS, BNode, Graph, Literal, Namespace, URIRef

from flopo_model import cli

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "annotations.jsonl"
FB = Namespace("http://phenomebrowser.net/flopo/browse#")
OBO = "http://purl.obolibrary.org/obo/"


def run(capsys, *args: str) -> str:
    """Run ``flopo-model ARGS``; return what it printed. A non-zero exit fails the test."""

    try:
        cli.main(list(args))
    except SystemExit as exc:
        assert exc.code in (0, None), capsys.readouterr().out
    return capsys.readouterr().out


def records() -> list[dict]:
    return [json.loads(line) for line in EXAMPLE.read_text(encoding="utf-8").splitlines()]


def test_the_command_lists_its_steps(capsys):
    out = run(capsys, "--help")
    for command in ("check", "gate", "shapes", "to-rdf", "to-owl", "assertions", "class-check", "taxa"):
        assert command in out


def test_the_example_passes_the_data_model_check(capsys, tmp_path):
    out = run(capsys, "check", str(EXAMPLE), "--stage", "gated", "--require-annotation-class",
              "--strict-source-statements", "-o", str(tmp_path / "check.json"))
    report = json.loads(out)
    assert report["ok"] and report["errors"] == 0
    assert (report["segments"], report["assertions"], report["source_statements"]) == (2, 11, 11)


def test_a_broken_record_fails_the_check_and_names_the_rule(tmp_path, capsys):
    record = records()[1]
    sepal = next(a for a in record["assertions"] if a.get("value_min_extreme") is not None)
    sepal["value_min_extreme"] = 3.5  # inside the usual range 3-4 mm: not an extreme
    broken = tmp_path / "broken.jsonl"
    broken.write_text(json.dumps(record) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["check", str(broken), "--stage", "gated"])
    assert exit_info.value.code == 1
    report = json.loads(capsys.readouterr().out)
    assert "extreme_not_outside_usual_range" in report["errors_by_code"]


def test_the_gate_accepts_every_statement_of_the_example(capsys, tmp_path):
    out = tmp_path / "gated.jsonl"
    summary = json.loads(run(capsys, "gate", str(EXAMPLE), "-o", str(out)))
    assert summary["statuses"] == {"accepted": 11}
    gated = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [a["gate"]["status"] for r in gated for a in r["assertions"]] == ["accepted"] * 11


def test_the_shapes_and_rules_hold_for_the_example(capsys):
    pytest.importorskip("pyshex")
    out = run(capsys, "shapes", str(EXAMPLE))
    assert "FAIL" not in out
    assert "15 absence of a part" in out and "1/1" in out


def test_to_rdf_writes_one_trait_record_per_assertion(capsys, tmp_path):
    out = tmp_path / "records.ttl"
    summary = json.loads(run(capsys, "to-rdf", str(EXAMPLE), "-o", str(out), "--source", "example"))
    assert summary["records"] == 11
    graph = Graph().parse(out)
    trait_records = set(graph.subjects(RDF.type, FB.TraitRecord))
    assert len(trait_records) == 11
    # every record IRI is a data IRI of FLOPO's own space; ontology terms are OBO PURLs
    assert all(str(r).startswith("http://phenomebrowser.net/flopo/flora-assertion/") for r in trait_records)
    length = next(r for r in trait_records if graph.value(r, FB.text) == Literal("4-9 cm long"))
    assert graph.value(length, FB.bearer) == URIRef(OBO + "PO_0025034")
    assert (graph.value(length, FB.low).toPython(), graph.value(length, FB.high).toPython()) == (4.0, 9.0)
    assert graph.value(length, FB.unit) == URIRef(OBO + "UO_0000015")
    assert str(graph.value(length, FB.phenotypeClass)).startswith("http://phenomebrowser.net/flopo/annotation-class/FAC_")
    assert graph.value(length, RDFS.label) == Literal("leaf length 4–9 cm")
    # no blank nodes: the records are plain links
    assert not any(isinstance(term, BNode) for term in graph.all_nodes())


def test_the_records_and_the_owl_module_speak_of_the_same_node(capsys, tmp_path):
    run(capsys, "to-rdf", str(EXAMPLE), "-o", str(tmp_path / "records.ttl"))
    run(capsys, "assertions", str(EXAMPLE), "-o", str(tmp_path / "assertions.ttl"))
    records_graph = Graph().parse(tmp_path / "records.ttl")
    module = Graph().parse(tmp_path / "assertions.ttl")
    record_nodes = set(records_graph.subjects(RDF.type, FB.TraitRecord))
    assert record_nodes and record_nodes <= set(module.all_nodes())


def test_to_owl_defines_every_annotation_class_once(capsys, tmp_path):
    out = tmp_path / "classes.ttl"
    summary = json.loads(run(capsys, "to-owl", str(EXAMPLE), "-o", str(out), "--annotated-jsonl",
                             str(tmp_path / "annotated.jsonl"), "--registry", str(tmp_path / "fac.tsv")))
    assert (summary["annotation_classes"], summary["disjunctive_classes"]) == (11, 1)
    graph = Graph().parse(out)
    classes = {str(a["phenotype_class_iri"]) for r in records() for a in r["assertions"]}
    defined = {str(c) for c in graph.subjects(OWL.equivalentClass, None)}
    assert classes <= defined
    # "elliptic or ovate" is a union inside the class expression, not a FLOPO term
    assert any(True for _ in graph.subject_objects(OWL.unionOf))


def test_the_assertion_module_gives_each_taxon_its_phenotypes(capsys, tmp_path):
    out = tmp_path / "assertions.ttl"
    run(capsys, "assertions", str(EXAMPLE), "-o", str(out))
    graph = Graph().parse(out)
    has_phenotype = URIRef(OBO + "RO_0002200")
    targets = {graph.value(node, OWL.someValuesFrom) for node in graph.subjects(OWL.onProperty, has_phenotype)}
    assert targets  # Taxon SubClassOf 'has phenotype' some FAC_...
    # "Flowers usually yellow" is a qualified claim: it is not a universal taxon axiom
    yellow = next(a for r in records() for a in r["assertions"] if a["source_text"] == "Flowers usually yellow")
    assert URIRef(yellow["phenotype_class_iri"]) not in targets


def test_records_load_into_sqlite(capsys, tmp_path):
    import sqlite3

    database = tmp_path / "flopo.sqlite"
    run(capsys, "load-db", str(EXAMPLE), "--db", str(database))
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM trait_assertion").fetchone()[0] == 11


def test_context_sentence_does_not_split_at_a_decimal_point():
    from flopo_model.rdf.records import _sentence

    text = "Leaves ovate; the seeds are 2, 7.5–10.5 mm long and 6–8 mm wide, broadly ovoid. Flowers red."
    start = text.index("6–8")
    assert _sentence(text, start, start + 3) == "the seeds are 2, 7.5–10.5 mm long and 6–8 mm wide, broadly ovoid."


@pytest.mark.parametrize(
    "quality, text, word",
    [("PATO:0000573", "in long terminal spikes", "long"), ("PATO:0000587", "tiny white flowers", "tiny"),
     ("PATO:0000574", "short-petioled", "short"), ("PATO:0000599", "leaves narrow", "narrow"),
     ("PATO:0000122", "2 cm long", "")],
)
def test_comparative_qualities_are_labelled_with_the_source_word(quality, text, word):
    from flopo_model.rdf.records import descriptive_word

    assert descriptive_word(quality, text) == word


def test_organ_and_trait_groups():
    from flopo_model.rdf.vocab import Vocabulary

    vocab = Vocabulary()
    assert vocab.organ_group("PO_0009032") == "flower"  # petal
    assert vocab.organ_group("PO_0020038") == "leaf"  # petiole
    assert vocab.trait_group("FLOPO_0988004") == "colour"
    assert vocab.trait_group("PATO_0000122") == "size"
