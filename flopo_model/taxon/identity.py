"""The identifier of a taxon: the IRI under which its records and axioms are published.

The rule, in order (taken from the atlas build of the FLOPO pipeline):

1. A printed name that Kew's World Checklist of Vascular Plants matches (:mod:`flopo_model.taxon.wcvp`)
   is the WCVP accepted name, keyed by its IPNI identifier:
   ``http://phenomebrowser.net/flopo/taxon/ipni-<id>`` (``wcvp-<id>`` when the accepted name has no
   IPNI identifier). The WFO IRI it replaces is kept in ``replaces``.
2. A name that WCVP does not match but World Flora Online does (:mod:`flopo_model.taxon.wfo`) joins
   the IPNI taxon of its WFO taxon when exactly one IPNI taxon has that WFO taxon; otherwise it is
   ``http://phenomebrowser.net/flopo/taxon/<accepted WFO id>``.
3. Any other name is ``http://phenomebrowser.net/flopo/taxon/name/<printed name>``.

For a description of a moss, liverwort or hornwort (``bryophyte=True``) WCVP is not used: it has no
mosses, so a match is another plant. A WFO match from the other plant group is dropped, and the
taxon is then known by its printed name.
"""

from __future__ import annotations

from collections import defaultdict
from urllib.parse import quote

from flopo_model.taxon.wfo import ResolvedName

BASE = "http://phenomebrowser.net/flopo/"


class TaxonIndex:
    """Taxon IRIs and the facts about each taxon, built from resolved names.

    ``names``: printed name -> :class:`ResolvedName` (WFO, from :func:`flopo_model.taxon.wfo.resolve`);
    ``ipni``: printed name -> WCVP row (fields :data:`flopo_model.taxon.wcvp.TABLE_FIELDS`, from
    :func:`flopo_model.taxon.wcvp.load_ipni_table` or :meth:`Wcvp.match`);
    ``aliases``: printed name -> verified corrected name; ``not_names``: printed strings that are not
    taxon names; ``bryophyte_orders``/``bryophyte_families``: the plant group tables
    (:mod:`flopo_model.taxon.plant_group`). Every argument may be left out: then every taxon is known
    by its printed name.
    """

    def __init__(
        self,
        names: dict[str, ResolvedName] | None = None,
        ipni: dict[str, dict] | None = None,
        aliases: dict[str, str] | None = None,
        not_names: set[str] | None = None,
        bryophyte_orders: set[str] | None = None,
        bryophyte_families: set[str] | None = None,
    ) -> None:
        self.names = names or {}
        self.ipni = ipni or {}
        self.aliases = aliases or {}
        self.not_names = not_names or set()
        self.bryophyte_orders = bryophyte_orders or set()
        self.bryophyte_families = bryophyte_families or set()
        self.taxa: dict[str, dict] = {}  # taxon IRI -> info
        # A name WCVP cannot match ("Aa paleacea" as WFO prints it, a moss name variant) joins the
        # IPNI-keyed taxon of its WFO taxon when exactly one IPNI taxon has that WFO taxon, instead
        # of becoming a second, WFO-keyed taxon of the same plant.
        targets: dict[str, set] = defaultdict(set)
        for n, std in self.ipni.items():
            r = self.names.get(n)
            if r and r.accepted_wfo_id and (std["accepted_ipni_id"] or std["accepted_wcvp_id"]):
                targets[r.accepted_wfo_id].add(n)
        self.wfo_to_ipni = {}
        for wfo, members in targets.items():
            keys = {(self.ipni[n]["accepted_ipni_id"], self.ipni[n]["accepted_wcvp_id"]) for n in members}
            if len(keys) == 1:
                self.wfo_to_ipni[wfo] = self.ipni[next(iter(members))]

    def taxon(self, name: str, source: str, *, family: str = "", page: object = "",
              bryophyte: bool | None = None) -> str:
        """The IRI of the taxon of a printed ``name`` in ``source``; records the name in :attr:`taxa`.

        ``bryophyte``: whether the description is one of a moss, liverwort or hornwort, where
        the caller knows. A name can be that of a moss and of a flowering plant (Girgensohnia);
        names are matched without their author, so the match may be the other plant. A match
        from the other group is not used: the taxon is then known by its printed name only."""

        resolved = self.names.get(self.aliases.get(name, name))
        other_group = False
        if bryophyte is not None and resolved and resolved.order:
            if (resolved.order in self.bryophyte_orders) != bryophyte:
                resolved, other_group = None, True
        if bryophyte:
            if family and family.strip().lower() not in self.bryophyte_families:
                family = ""  # the family of the flowering plant of the same name
        if resolved and not resolved.accepted_wfo_id and name in self.not_names:
            resolved = None
            label = f"Unidentified entry: “{name}”"
            taxon_iri = BASE + "taxon/name/" + quote(name.replace(" ", "_"))
            self.taxa.setdefault(taxon_iri, {"label": label, "authorship": "", "family": family, "order": "",
                                             "wfo": "", "names": {}, "extra": defaultdict(set)})
        taxon_iri = resolved.taxon_iri if resolved else BASE + "taxon/name/" + quote(name.replace(" ", "_"))
        if other_group and bryophyte:
            taxon_iri += "_-_bryophyte"  # apart from the flowering plant, should that be known by name only
        std = self.ipni.get(name) or self.ipni.get(self.aliases.get(name, name))
        if bryophyte:
            std = None  # the checklist of vascular plants has no mosses: a match is another plant
        via_wfo = False
        if not std and resolved and resolved.accepted_wfo_id:
            std = self.wfo_to_ipni.get(resolved.accepted_wfo_id)
            via_wfo = std is not None  # the taxon's IPNI name, not this printed name's
        if std and (std["accepted_ipni_id"] or std["accepted_wcvp_id"]) and not (resolved is None and name in self.not_names):
            # the taxon is the WCVP accepted name, keyed by its IPNI ID; the WFO IRI it replaces is kept
            former = taxon_iri if resolved and resolved.accepted_wfo_id else ""
            taxon_iri = BASE + "taxon/" + (f"ipni-{std['accepted_ipni_id']}" if std["accepted_ipni_id"] else f"wcvp-{std['accepted_wcvp_id']}")
            info = self.taxa.setdefault(
                taxon_iri,
                {
                    "label": std["accepted_name"],
                    "authorship": std["accepted_authors"],
                    "family": std["family"] or (resolved.family if resolved else family),
                    "order": resolved.order if resolved else "",
                    "wfo": resolved.accepted_wfo_id if resolved else "",
                    "ipni": std["accepted_ipni_id"],
                    "replaces": set(),
                    "names": {},
                    "extra": defaultdict(set),
                },
            )
            if former and former != taxon_iri:
                info["replaces"].add(former)
            if not info["wfo"] and resolved and resolved.accepted_wfo_id:
                info["wfo"] = resolved.accepted_wfo_id
        else:
            std = None
        info = self.taxa.setdefault(
            taxon_iri,
            {
                "label": (resolved.label if resolved else name) or name,
                "authorship": resolved.accepted_authorship if resolved else "",
                "family": (resolved.family if resolved and resolved.family else family),
                "order": resolved.order if resolved else "",
                "wfo": resolved.accepted_wfo_id if resolved else "",
                "ipni": "",
                "replaces": set(),
                "names": {},
                "extra": defaultdict(set),
            },
        )
        if not info["family"] and family:
            info["family"] = family
        entry = info["names"].setdefault((source, name), {"pages": set(), "status": ""})
        if str(page).strip().isdigit():
            entry["pages"].add(str(int(page)))
        if std and via_wfo:
            entry["status"] = resolved.status or resolved.match_type
        elif std:
            entry["status"] = std["status"]
            entry["ipni_name"] = std["ipni_id"]
            entry["standard_name"] = " ".join(x for x in (std["matched_name"], std["matched_authors"]) if x)
        elif resolved:
            entry["status"] = resolved.status or resolved.match_type
        return taxon_iri
