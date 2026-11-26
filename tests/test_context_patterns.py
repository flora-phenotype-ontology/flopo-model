"""The OWL side of the comparison pattern (docs/context-patterns.md, docs/patterns/09).

The annotator tests of the context patterns stay with the extraction pipeline."""

from __future__ import annotations

from rdflib import OWL, RDF, Graph, URIRef

OBO = "http://purl.obolibrary.org/obo/"


def test_towards_compiles_to_a_relational_quality():
    from flopo_model.owl import assertions

    graph = Graph()
    assertion = {"po_id": "PO_0009074", "pato_id": "PATO_0000574",
                 "towards": {"target_term": "PO_0009029", "target_text": "stamens"}}
    assertions._phenotype_expression(graph, assertions._Nodes(), assertion, set())
    towards = URIRef(OBO + "RO_0002503")
    (restriction,) = set(graph.subjects(OWL.onProperty, towards))
    assert (restriction, OWL.someValuesFrom, URIRef(OBO + "PO_0009029")) in graph
    assert (towards, RDF.type, OWL.ObjectProperty) in graph
    # without a target the expression is unchanged
    plain = Graph()
    assertions._phenotype_expression(plain, assertions._Nodes(), {"po_id": "PO_0009074", "pato_id": "PATO_0000574"}, set())
    assert not set(plain.subjects(OWL.onProperty, towards))


def test_the_signature_of_a_comparison_names_its_target():
    from flopo_model.owl.annotation_class import canonical_signature_json as signature_of

    base = {"po_id": "PO_0009074", "pato_id": "PATO_0000574"}
    assert signature_of(base) != signature_of({**base, "towards": {"target_term": "PO_0009029", "target_text": "stamens"}})
