"""Taxon names: the identifier rule, the WFO lookup (with a fake verifier) and the taxa command."""

from __future__ import annotations

import io
import json

from flopo_model.taxon import wfo
from flopo_model.taxon.identity import BASE, TaxonIndex
from flopo_model.taxon.wfo import ResolvedName


def _std(**fields) -> dict:
    row = {k: "" for k in ("how", "ipni_id", "wcvp_id", "matched_name", "matched_authors", "status", "accepted_ipni_id",
                           "accepted_wcvp_id", "accepted_name", "accepted_authors", "family", "rank")}
    row.update(fields)
    return row


def test_a_name_without_any_match_is_known_by_its_printed_form():
    index = TaxonIndex()
    assert index.taxon("Planta exemplaris", "flora") == BASE + "taxon/name/Planta_exemplaris"
    assert index.taxa[BASE + "taxon/name/Planta_exemplaris"]["label"] == "Planta exemplaris"


def test_a_wfo_match_is_keyed_by_the_accepted_wfo_record():
    names = {"Acacia tortilis": ResolvedName("Acacia tortilis", "Exact", "Synonym", "Acacia tortilis",
                                             "Vachellia tortilis", "(Forssk.) Galasso & Banfi", "wfo-0000202345",
                                             "wfo-0000203456", "Fabaceae", "Fabales")}
    index = TaxonIndex(names)
    iri = index.taxon("Acacia tortilis", "flora")
    assert iri == BASE + "taxon/wfo-0000203456"
    assert index.taxa[iri]["label"] == "Vachellia tortilis"


def test_a_wcvp_match_makes_the_taxon_ipni_keyed_and_keeps_the_wfo_iri_it_replaces():
    names = {"Acacia tortilis": ResolvedName("Acacia tortilis", "Exact", "Synonym", "Acacia tortilis",
                                             "Vachellia tortilis", "", "wfo-1", "wfo-2", "Fabaceae", "Fabales")}
    ipni = {"Acacia tortilis": _std(how="single", status="Synonym", accepted_ipni_id="100-1", accepted_wcvp_id="1",
                                    accepted_name="Vachellia tortilis", family="Fabaceae")}
    index = TaxonIndex(names, ipni)
    iri = index.taxon("Acacia tortilis", "flora")
    assert iri == BASE + "taxon/ipni-100-1"
    assert index.taxa[iri]["replaces"] == {BASE + "taxon/wfo-2"}
    # another printed name of the same WFO taxon that WCVP does not match joins the IPNI taxon
    names["Acacia raddiana"] = ResolvedName("Acacia raddiana", "Exact", "Synonym", "Acacia raddiana",
                                            "Vachellia tortilis", "", "wfo-3", "wfo-2", "Fabaceae", "Fabales")
    index = TaxonIndex(names, ipni)
    assert index.taxon("Acacia raddiana", "flora") == BASE + "taxon/ipni-100-1"


def test_a_moss_is_not_matched_to_the_checklist_of_vascular_plants():
    names = {"Girgensohnia": ResolvedName("Girgensohnia", "Exact", "Accepted", "Girgensohnia", "Girgensohnia", "",
                                          "wfo-9", "wfo-9", "Amaranthaceae", "Caryophyllales")}
    ipni = {"Girgensohnia": _std(how="single", accepted_ipni_id="500-1", accepted_name="Girgensohnia")}
    index = TaxonIndex(names, ipni, bryophyte_orders={"Hypnales"})
    iri = index.taxon("Girgensohnia", "moss flora", bryophyte=True)
    assert iri == BASE + "taxon/name/Girgensohnia_-_bryophyte"


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_wfo_resolve_asks_only_for_names_missing_from_the_cache(tmp_path):
    asked = []

    def opener(request, timeout):
        body = json.loads(request.data)
        asked.extend(body["nameStrings"])
        result = {"matchType": "Exact", "bestResult": {
            "currentName": "Vachellia tortilis (Forssk.) Galasso & Banfi", "currentCanonicalSimple": "Vachellia tortilis",
            "matchedCanonicalSimple": "Acacia tortilis", "taxonomicStatus": "Synonym",
            "recordId": "wfo-0000202345-2025-12", "currentRecordId": "wfo-0000203456-2025-12",
            "classificationPath": "Plantae|Fabales|Fabaceae|Vachellia|Vachellia tortilis",
            "classificationRanks": "kingdom|order|family|genus|species"}}
        return _Response(json.dumps({"names": [result for _ in body["nameStrings"]]}).encode())

    cache = tmp_path / "wfo-cache.json"
    first = wfo.resolve(["Acacia tortilis"], cache, opener=opener)
    assert first["Acacia tortilis"].accepted_wfo_id == "wfo-0000203456"
    assert first["Acacia tortilis"].taxon_iri == "http://phenomebrowser.net/flopo/taxon/wfo-0000203456"
    wfo.resolve(["Acacia tortilis"], cache, opener=opener)
    assert asked == ["Acacia tortilis"]  # the second call is answered from the cache


def test_the_taxa_command_writes_one_row_per_name(tmp_path, capsys):
    from flopo_model.taxon import cli

    names = tmp_path / "names.txt"
    names.write_text("Planta exemplaris\nPlanta altera\n", encoding="utf-8")
    out = tmp_path / "taxa.tsv"
    cli.main([str(names), "-o", str(out), "--wcvp", str(tmp_path / "missing.csv")])
    rows = out.read_text(encoding="utf-8").splitlines()
    assert rows[0].split("\t")[:2] == ["name", "taxon_iri"]
    assert rows[1].split("\t")[1] == BASE + "taxon/name/Planta_exemplaris"
