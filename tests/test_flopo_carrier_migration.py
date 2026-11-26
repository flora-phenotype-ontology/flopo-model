"""The registry reads the signature of a class of pattern 16 (quality of a whole towards its parts,
docs/patterns/16-...) only when the class is defined on the carrier the tables give. The release
module that moved the FLOPO classes to their carrier is tested in the ontology repository."""

from __future__ import annotations

from pathlib import Path

from rdflib import OWL, RDF, RDFS, Graph, URIRef
from rdflib.collection import Collection

from flopo_model.ids.registry import _signature_of
from flopo_model.owl import carrier

OBO = "http://purl.obolibrary.org/obo/"
HAS_PART, HAS_CHARACTERISTIC, TOWARDS = (URIRef(OBO + i) for i in ("BFO_0000051", "RO_0000053", "RO_0002503"))


def _filler(graph, node, prop):
    assert graph.value(node, OWL.onProperty) == prop
    return graph.value(node, OWL.someValuesFrom)


def _members(graph, node):
    return list(Collection(graph, graph.value(node, OWL.intersectionOf)))






def test_a_plain_part_and_quality_class_keeps_its_plain_signature():
    graph = Graph().parse(data="""
@prefix obo: <http://purl.obolibrary.org/obo/> . @prefix owl: <http://www.w3.org/2002/07/owl#> .
obo:FLOPO_1 a owl:Class ; owl:equivalentClass [ a owl:Restriction ; owl:onProperty obo:BFO_0000051 ;
  owl:someValuesFrom [ a owl:Class ; owl:intersectionOf ( obo:PO_0025034 [ a owl:Restriction ;
    owl:onProperty obo:RO_0000053 ; owl:someValuesFrom obo:PATO_0000320 ] ) ] ] .
obo:FLOPO_2 a owl:Class ; owl:equivalentClass [ a owl:Restriction ; owl:onProperty obo:BFO_0000051 ;
  owl:someValuesFrom [ a owl:Class ; owl:intersectionOf ( obo:PO_0009047 [ a owl:Restriction ;
    owl:onProperty obo:RO_0000053 ; owl:someValuesFrom [ a owl:Class ; owl:intersectionOf ( obo:PATO_0001932
      [ a owl:Restriction ; owl:onProperty obo:RO_0002503 ; owl:someValuesFrom obo:PO_0025034 ] ) ] ] ) ] ] .
""", format="turtle")
    assert _signature_of(graph, URIRef(OBO + "FLOPO_1")) == "EQ|PO_0025034|PATO_0000320"
    # the stem is not the carrier the tables give for leaves: not a class of the pattern
    assert _signature_of(graph, URIRef(OBO + "FLOPO_2")) == "OTHER"
