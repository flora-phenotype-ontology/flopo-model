from __future__ import annotations

import json

from rdflib import OWL, RDF, Graph, URIRef

from flopo_model.ids.registry import (
    build_registry,
    parse_relational_signature,
    relational_signature,
)


def test_eqr_signature_is_canonical_collision_safe_and_round_trips():
    first = relational_signature(
        "PO_0025034",
        "PATO_0000320",
        [
            ("BFO_0000051", "PO_0000282", ("PATO_0000322", "FLOPO_1234567")),
            ("BFO:0000051", "PO:0000282", ("PATO:0000322",)),
        ],
    )
    bearer, quality, parts = parse_relational_signature(first)
    assert bearer == "PO_0025034"
    assert quality == "PATO_0000320"
    assert relational_signature(bearer, quality, parts) == first
    assert first.startswith("EQR|{")
