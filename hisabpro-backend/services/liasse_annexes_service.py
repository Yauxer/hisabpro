# -*- coding: utf-8 -*-
"""Lot 998 : état de dotations aux amortissements et état détaillé des stocks.

Titres et colonnes relevés dans des liasses publiées (docs/audit/
SOURCES_LIASSE_TABLEAUX_ABSENTS_20261228_998.md), et non sur l'imprimé officiel.
Les dotations viennent du registre des immobilisations ; les stocks, des écritures
validées. Une répartition que les comptes ne donnent pas reste vide et signalée.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from services.immobilisations_service import D, coefficient_degressif, dotation_sur_periode, ventilation_acquisition
from services.liasse_tableaux_service import RUBRIQUES, ZERO, money, rubrique


def _n(v):
    return None if v is None else float(money(v) + ZERO)


def _montant(v):
    return f"{money(v):,.2f}".replace(",", "\u00a0").replace(".", ",")


# ── Dotations aux amortissements ─────────────────────────────────────────────
COLONNES_DOTATIONS = (
    ("date_entree", "Date d'entrée", False, 11), ("prix", "Prix d'acquisition", True, 16), ("reevaluee", "Valeur après réévaluation", True, 15),
    ("anterieurs", "Amortissements antérieurs", True, 16), ("taux", "Taux", False, 9), ("duree", "Durée (ans)", False, 9),
    ("dotation", "Amortissements de l'exercice", True, 16), ("cumul", "Total à la fin de l'exercice", True, 16), ("observations", "Observations", False, 30),
)
SOMMES = ("prix", "anterieurs", "dotation", "cumul")


def _taux(immo):
    """(taux en %, libellé du coefficient dégressif)."""
    taux, mention = D(100) / D(immo.duree_amort), None
    if (immo.methode or "lineaire") == "degressif":
        coef = D(immo.taux_degressif) if immo.taux_degressif else coefficient_degressif(int(immo.duree_amort))
        taux, mention = taux * coef, f"Dégressif, coefficient {coef.normalize():f}".replace(".", ",")
    return money(taux), mention


def _texte_taux(taux):
    return f"{taux.normalize():f}".replace(".", ",") + "\u00a0%"


def etat_dotations(immos, debut, fin):
    """Un groupe par nature et par taux, comme les feuillets de l'imprimé."""
    groupes, erreurs = defaultdict(list), []
    for i in sorted(immos, key=lambda x: (x.date_acquisition, x.id)):
        if not i.amortissable or i.date_acquisition > fin or (i.date_sortie and i.date_sortie < debut): continue
        try:
            calc = dotation_sur_periode(i, debut, fin); taux, mention = _taux(i)
        except (ValueError, TypeError, ArithmeticError):
            erreurs.append(i.designation); continue
        tva = ventilation_acquisition(i.prix_acquisition_ht, i.taux_tva, i.tva_recuperable_pct)["tva_recuperable"]
        obs = [mention, f"TVA déductible : {_montant(tva)}" if tva else None,
               f"Valeur résiduelle : {_montant(i.valeur_residuelle)}" if money(i.valeur_residuelle) else None,
               f"{'Cédé' if i.type_sortie == 'cession' else 'Mis au rebut'} le {i.date_sortie:%d/%m/%Y}" if i.date_sortie and i.date_sortie <= fin else None]
        groupes[(rubrique(str(i.compte_amort or ""), 1) or ("", "Autres immobilisations"), taux)].append({
            "type": "ligne", "libelle": i.designation, "reevaluee": None,
            "date_entree": f"{i.date_acquisition:%m/%Y}" if i.date_acquisition >= debut else str(i.date_acquisition.year),
            "prix": money(i.valeur_brute), "anterieurs": money(calc["cumul_ouverture"]), "dotation": money(calc["dotation"]), "cumul": money(calc["cumul_fin"]),
            "taux": _texte_taux(taux), "duree": str(i.duree_amort), "observations": " ; ".join(filter(None, obs))})
    ordre = {(s, r[0]): (a, b) for a, (s, _, rs) in enumerate(RUBRIQUES) for b, r in enumerate(rs)}
    lignes, general = [], defaultdict(lambda: ZERO)

    def total(libelle, source, **plus):
        lignes.append({"type": "total", "libelle": libelle, **{c: _n(source[c]) for c in SOMMES}, **plus})
    for cle, taux in sorted(groupes, key=lambda k: (ordre.get(k[0], (9, 9)), k[0], k[1])):
        lignes.append({"type": "titre", "libelle": f"{cle[1]} — {_texte_taux(taux)}"}); somme = defaultdict(lambda: ZERO)
        for l in groupes[(cle, taux)]:
            for c in SOMMES: somme[c] += l[c]; general[c] += l[c]
            lignes.append({**l, **{c: _n(l[c]) for c in SOMMES}})
        total(f"Total {cle[1]} — {_texte_taux(taux)}", somme, rubrique=list(cle))
    total("Total général", general)
    notes = ["Calcul du registre des immobilisations. Le prix est hors TVA déductible. Date d'entrée : mois pour les acquisitions de l'exercice, année seule pour les autres.",
             "Une réévaluation éventuelle n'est pas gérée par HisabPro : la colonne correspondante reste à compléter."]
    if erreurs: notes.append("Plan d'amortissement impossible à calculer, à corriger dans le registre : " + ", ".join(erreurs) + ".")
    return {"code": "DOTATIONS", "onglet": "IMMO", "titre": "État de dotations aux amortissements relatifs aux immobilisations",
            "colonnes": [{"cle": "libelle", "label": "Immobilisations concernées", "poids": 34}]
                        + [{"cle": c, "label": l, "poids": p, **({"num": True} if num else {})} for c, l, num, p in COLONNES_DOTATIONS],
            "lignes": lignes, "notes": notes}


def ecarts_dotations(dotations, amortissements):
    """Registre ↔ grand livre, par rubrique : [(rubrique, nature, registre, comptabilité)]."""
    registre, livre, section = defaultdict(lambda: [ZERO, ZERO]), defaultdict(lambda: [ZERO, ZERO]), ""
    for l in dotations["lignes"]:
        if l.get("rubrique"):
            for k, c in enumerate(("anterieurs", "dotation")): registre[tuple(l["rubrique"])][k] += money(l[c])
    for l in amortissements["lignes"]:
        if l["type"] == "titre": section = l["libelle"]
        elif l["type"] == "ligne": livre[(section, l["libelle"])] = [money(l["debut"]), money(l["dotation"])]
    return [(cle[1], nature, registre[cle][k], livre[cle][k]) for cle in sorted(set(registre) | set(livre))
            for k, nature in enumerate(("amortissements antérieurs", "dotation de l'exercice")) if abs(registre[cle][k] - livre[cle][k]) > money("0.01")]


# ── Stocks ───────────────────────────────────────────────────────────────────
# (type, libellé, comptes inclus, comptes exclus). Comptes None : aucune ligne du plan
# comptable ne correspond, la ligne reste vide. « si » : affichée seulement si elle sert.
REVENTE, PRODUCTION = "Biens et produits destinés à la revente en l'état", "Biens et matières premières destinés aux activités de production et de transformation"
INTERMEDIAIRES, RESIDUELS, AUTRES = "Produits intermédiaires (sans ligne propre)", "Produits résiduels à préciser", "Autres comptes de stocks à préciser"
STOCKS = (
    ("titre", "I. Stocks d'approvisionnement"),
    ("sous_titre", REVENTE, ("311",), ()), ("ligne", "Biens immeubles", None), ("ligne", "Biens meubles", None),
    ("sous_titre", PRODUCTION, ("312",), ()),
    ("ligne", "Matières premières", ("3121",), ()), ("ligne", "Matières consommables", ("3122", "3126", "3128"), ()),
    ("ligne", "Pièces détachées", None), ("ligne", "Carburants, lubrifiants pour véhicules de transport", None),
    ("ligne", "Emballages", ("3123",), ()), ("ligne", "dont récupérables", ("31232",), ()), ("ligne", "dont vendus", None), ("ligne", "dont perdus", ("31231",), ()),
    ("si", "Autres matières et fournitures à préciser", ("312",), ("3121", "3122", "3123", "3126", "3128")),
    ("total", "Total des stocks d'approvisionnement", ("311", "312"), ()),
    ("titre", "II. Stocks en cours de production de biens et services"),
    ("ligne", "Produits en cours", ("313",), ("3134",)), ("ligne", "Études en cours", ("31342",), ()), ("ligne", "Travaux en cours", ("31341",), ()),
    ("ligne", "Services en cours", ("3134",), ("31341", "31342")),
    ("total", "Total des stocks en cours", ("313",), ()),
    ("titre", "III. Stocks de produits finis"),
    ("ligne", "Produits finis", ("315",), ()), ("ligne", "Biens finis", None), ("si", INTERMEDIAIRES, ("3141",), ()),
    ("total", "Total des stocks de produits et biens finis", ("315", "3141"), ()),
    ("titre", "IV. Stocks de produits résiduels"),
    ("ligne", "Déchets", ("31451",), ()), ("ligne", "Rebuts", ("31452",), ()), ("ligne", "Matières de récupération", ("31453",), ()),
    ("si", RESIDUELS, ("314",), ("3141", "31451", "31452", "31453")),
    ("total", "Total des stocks de produits résiduels", ("314",), ("3141",)),
    ("si", AUTRES, ("31",), ("311", "312", "313", "314", "315")),
    ("total", "Total général", ("31",), ()),
)
PROVISIONS_STOCKS = {REVENTE: "3911", PRODUCTION: "3912", "Total des stocks en cours": "3913"}


def _positions(nets):
    """{libellé: (brut, provision)} ; provision None quand le compte 391 ne dit pas quelle ligne elle concerne."""
    def solde(inclus, exclus=(), sens=1):
        return sens * sum((v for c, v in nets.items() if c.startswith(tuple(inclus)) and not (exclus and c.startswith(tuple(exclus)))), ZERO)
    brut = {l[1]: solde(l[2], l[3]) for l in STOCKS if len(l) > 3}
    prov = {l: solde((c,), sens=-1) for l, c in PROVISIONS_STOCKS.items()}

    def repartir(total, libelles):
        presents = [l for l in libelles if brut[l]]
        for l in libelles: prov[l] = ZERO if total == ZERO else None if total is None or len(presents) != 1 else total if l in presents else ZERO
    repartir(prov[PRODUCTION], ("Matières premières", "Matières consommables", "Emballages", "Autres matières et fournitures à préciser"))
    repartir(prov["Emballages"], ("dont récupérables", "dont perdus"))
    if prov["Emballages"] and brut["Emballages"] != brut["dont récupérables"] + brut["dont perdus"]: prov["dont récupérables"] = prov["dont perdus"] = None
    repartir(prov["Total des stocks en cours"], ("Produits en cours", "Études en cours", "Travaux en cours", "Services en cours"))
    prov["Produits finis"] = solde(("3915",), sens=-1)
    p314, residus = solde(("3914",), sens=-1), ("Déchets", "Rebuts", "Matières de récupération", RESIDUELS)
    if p314 and brut[INTERMEDIAIRES] and any(brut[l] for l in residus):
        prov.update({l: None for l in residus}); prov[INTERMEDIAIRES] = None; prov[RESIDUELS] = p314
        prov["Total des stocks de produits résiduels"] = p314; prov["Total des stocks de produits et biens finis"] = prov["Produits finis"]
    else:
        prov[INTERMEDIAIRES] = p314 if brut[INTERMEDIAIRES] else ZERO
        repartir(p314 - prov[INTERMEDIAIRES], residus)
        prov["Total des stocks de produits résiduels"] = p314 - prov[INTERMEDIAIRES]
        prov["Total des stocks de produits et biens finis"] = prov["Produits finis"] + prov[INTERMEDIAIRES]
    prov["Total des stocks d'approvisionnement"] = prov[REVENTE] + prov[PRODUCTION]
    prov[AUTRES] = solde(("391",), ("3911", "3912", "3913", "3914", "3915"), -1)
    prov["Total général"] = solde(("391",), sens=-1)
    return {l: (b, prov[l]) for l, b in brut.items()}


def etat_stocks(ouverture, soldes):
    """`ouverture` et `soldes` : {compte: débit - crédit}."""
    final, initial = _positions(soldes), _positions(ouverture)
    lignes, flou = [], False
    for type_, libelle, *comptes in STOCKS:
        if type_ == "titre" or comptes == [None]:
            lignes.append({"type": type_, "libelle": libelle}); continue
        (fb, fp), (ib, ip) = final[libelle], initial[libelle]
        if type_ == "si" and not any((fb, fp, ib, ip)): continue
        fn, in_ = (None if fp is None else fb - fp), (None if ip is None else ib - ip)
        flou = flou or fp is None or ip is None
        lignes.append({"type": "ligne" if type_ == "si" else type_, "libelle": libelle, "final_brut": _n(fb), "final_prov": _n(fp), "final_net": _n(fn),
                       "initial_brut": _n(ib), "initial_prov": _n(ip), "initial_net": _n(in_), "variation": _n(None if None in (fn, in_) else in_ - fn)})
    utilise = lambda libelle: any(x for p in (final, initial) for x in p[libelle])
    notes = ["Variation = stock initial net − stock final net."]
    if utilise(REVENTE): notes.append("Marchandises : la répartition entre biens immeubles et biens meubles est à compléter, les comptes ne la donnent pas.")
    if utilise("Matières consommables"): notes.append("Les pièces détachées et les carburants sont compris dans les matières consommables : ils n'ont pas de compte propre.")
    if any(p["Emballages"][0] != p["dont récupérables"][0] + p["dont perdus"][0] for p in (final, initial)): notes.append("Une partie des emballages n'est pas rattachée à une nature (récupérables, vendus ou perdus).")
    if flou: notes.append("Une provision couvre plusieurs lignes : elle figure seulement au total du groupe. Sa répartition est à compléter.")
    if utilise(INTERMEDIAIRES): notes.append("Les produits intermédiaires (3141) n'ont pas de ligne propre : ils sont présentés avec les produits finis.")
    if utilise(RESIDUELS) or utilise(AUTRES): notes.append("Des comptes de stocks sont trop généraux pour être classés : « à préciser ».")
    cles = (("final_brut", "Stock final brut"), ("final_prov", "Provision sur stock final"), ("final_net", "Stock final net"),
            ("initial_brut", "Stock initial brut"), ("initial_prov", "Provision sur stock initial"), ("initial_net", "Stock initial net"), ("variation", "Variation"))
    return {"code": "STOCKS", "onglet": "STOCKS", "titre": "État détaillé des stocks",
            "colonnes": [{"cle": "libelle", "label": "Stocks"}] + [{"cle": c, "label": l, "num": True} for c, l in cles], "lignes": lignes, "notes": notes}


def construire_annexes(db, societe_id, exercice, soldes, ecritures, amortissements):
    import models
    ex = db.query(models.ExerciceComptable).filter_by(societe_id=societe_id, annee=exercice).first()
    debut, fin = (ex.date_debut, ex.date_fin) if ex else (date(int(exercice), 1, 1), date(int(exercice), 12, 31))
    immos = db.query(models.Immobilisation).filter(models.Immobilisation.societe_id == societe_id, models.Immobilisation.date_acquisition <= fin).all()
    dotations = etat_dotations(immos, debut, fin)
    if ecarts_dotations(dotations, amortissements):
        dotations["notes"].append("Le registre et la comptabilité ne donnent pas les mêmes montants : voir les contrôles de la synthèse.")
    ouverture = defaultdict(lambda: ZERO)
    for e in ecritures:
        if e["journal"] == "AN":
            for compte, debit, credit in e["lignes"]: ouverture[compte] += money(debit) - money(credit)
    return dotations, etat_stocks(ouverture, {str(c): money(v.get("debit")) - money(v.get("credit")) for c, v in soldes.items()})
