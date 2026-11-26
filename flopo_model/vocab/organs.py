"""Organ headings of flora treatments mapped to Plant Ontology classes."""

from __future__ import annotations

from flopo_model.vocab.lexicon import load_lexicons


ORGAN_OVERRIDES = {
    "habit": "PO_0000003",
    "tree": "PO_0000003",
    "shrub": "PO_0000003",
    "liana": "PO_0000003",
    "leaves": "PO_0009025",
    "leaf": "PO_0009025",
    "lamina": "PO_0020039",
    "flowers": "PO_0009046",
    "flower": "PO_0009046",
    "fruits": "PO_0009001",
    "fruit": "PO_0009001",
    "seeds": "PO_0009010",
    "seed": "PO_0009010",
    "stamens": "PO_0009029",
    "stamen": "PO_0009029",
    "anthers": "PO_0009066",
    "anther": "PO_0009066",
    "ovary": "PO_0009072",
    "petiole": "PO_0020038",
    "petals": "PO_0009032",
    "petal": "PO_0009032",
    "sepals": "PO_0009031",
    "sepal": "PO_0009031",
    "calyx": "PO_0009060",
    "corolla": "PO_0009059",
    "inflorescences": "PO_0009049",
    "inflorescence": "PO_0009049",
    # A bare pedicel heading does not establish that the organ is specifically an
    # inflorescence flower pedicel (PO:0009052).  Use the generic anatomical class;
    # narrower pedicel types require an explicit contextual bearer.
    "pedicels": "PO_0030112",
    "pedicel": "PO_0030112",
    "peduncle": "PO_0009053",
    "bracts": "PO_0009055",
    "bract": "PO_0009055",
    "bracteoles": "PO_0009043",
    "bracteole": "PO_0009043",
    "style": "PO_0009074",
    "stigma": "PO_0009073",
}


_FDAC_WHOLE_PLANT_HEADINGS = {
    "annuelle",
    "arbre",
    "arbres",
    "arbrisseau",
    "arbrisseaux",
    "arbuste",
    "arbustes",
    "buisson",
    "frutex",
    "géofrutex",
    "grand arbre",
    "grand arbuste",
    "grande herbe",
    "grande liane",
    "grands arbustes",
    "grosse liane",
    "herbe",
    "herbes",
    "liane",
    "lianes",
    "petit arbre",
    "petit arbuste",
    "petite herbe",
    "petite liane",
    "petite plante",
    "plante",
    "plante annuelle",
    "plante herbacée",
    "plante vivace",
    "plantes",
    "port",
    "sous-arbrisseau",
    "sous-arbuste",
    "suffrutex",
    "vivace",
}


_FDAC_INFLORESCENCE_HEADINGS = {
    "capitule",
    "capitules",
    "cyme",
    "cymes",
    "cymules",
    "épis",
    "fascicules",
    "glomérule",
    "glomérules",
    "grappes",
    "ombelles",
    "panicule",
    "panicules",
    "pseudo-ombelles",
    "racème",
    "racèmes",
}


_FDAC_FRUIT_HEADINGS = {
    "akène",
    "akènes",
    "baies",
    "capsule",
    "capsules",
    "drupe",
    "drupes",
    "follicules",
    "gousses",
    "samares",
    "silicules",
    "siliques",
    "syncarpe",
    "tétradrupes",
}


FDAC_FRENCH_ORGAN_OVERRIDES = {
    **{heading: "PO_0000003" for heading in _FDAC_WHOLE_PLANT_HEADINGS},
    **{heading: "PO_0009049" for heading in _FDAC_INFLORESCENCE_HEADINGS},
    **{heading: "PO_0009001" for heading in _FDAC_FRUIT_HEADINGS},
    "drupe": "PO_0030103",
    "drupes": "PO_0030103",
    "follicules": "PO_0030105",
    "boutons": "PO_0000056",
    "bractées": "PO_0009055",
    "feuilles": "PO_0009025",
    "fleur": "PO_0009046",
    "fleurs": "PO_0009046",
    "fleurs chasmogames": "PO_0009046",
    "fleurs cleistogames": "PO_0009046",
    "folioles": "PO_0020049",
    "graine": "PO_0009010",
    "graines": "PO_0009010",
    "limbes": "PO_0020039",
    "méricarpe": "PO_0020075",
    "méricarpes": "PO_0020075",
    "ovaire": "PO_0009072",
    "périgone": "PO_0009058",
    "périgones": "PO_0009058",
    "plantule": "PO_0008037",
    "plantules": "PO_0008037",
    "rameaux": "PO_0025073",
    "ramilles": "PO_0025073",
    "sépales": "PO_0009031",
    "tige": "PO_0009047",
    "tiges": "PO_0009047",
    "tronc": "PO_0009047",
}


def _organ_to_po(organ: str) -> str:
    po_lex, _ = load_lexicons()
    key = (organ or "").strip().lower()
    if key in ORGAN_OVERRIDES:
        return ORGAN_OVERRIDES[key]
    if key in FDAC_FRENCH_ORGAN_OVERRIDES:
        return FDAC_FRENCH_ORGAN_OVERRIDES[key]
    return po_lex.ground(key) or po_lex.ground(key.rstrip("s")) or ""

