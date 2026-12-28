# -*- coding: utf-8 -*-
"""Tableaux détaillés de la liasse (lot 996) : postes du CPC, immobilisations,
amortissements, provisions et passage fiscal ligne à ligne.

Tout vient des écritures validées et du moteur fiscal existant. Ce qui ne peut
pas être classé avec certitude reste dans une colonne ou une ligne « à préciser »
et n'est jamais réparti au hasard. Un seul format de tableau sert à l'écran, au
PDF et à l'Excel : titre, colonnes, lignes, notes.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
import re

ZERO = Decimal("0.00")


def money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _tableau(code, onglet, titre, colonnes, lignes, notes):
    return {"code": code, "onglet": onglet, "titre": titre,
            "colonnes": [{"cle": "libelle", "label": "Nature"}] + [{"cle": c, "label": l, "num": True} for c, l in colonnes],
            "lignes": lignes, "notes": notes}


# ── Postes du CPC ────────────────────────────────────────────────────────────
# (poste, libellé, préfixes du poste, [(libellé, préfixes)], libellé du reste)
POSTES_CPC = (
    ("611", "Achats revendus de marchandises", ("611",), [("Achats de marchandises", ("6111", "6112")), ("Variation des stocks de marchandises (±)", ("6114",))], "Reste du poste"),
    ("612", "Achats consommés de matières et fournitures", ("612",), [
        ("Achats de matières premières", ("6121",)), ("Variation des stocks de matières premières (±)", ("61241",)),
        ("Achats de matières et fournitures consommables et d'emballages", ("6122", "6123")),
        ("Variation des stocks de matières, fournitures et emballages (±)", ("61242", "61243")),
        ("Achats non stockés de matières et fournitures", ("6125",)), ("Achats de travaux, études et prestations de services", ("6126",))], "Reste du poste"),
    ("613/614", "Autres charges externes", ("613", "614"), [
        ("Locations et charges locatives", ("6131",)), ("Redevances de crédit-bail", ("6132",)), ("Entretien et réparations", ("6133",)),
        ("Primes d'assurances", ("6134",)), ("Rémunérations du personnel extérieur à l'entreprise", ("6135",)),
        ("Rémunérations d'intermédiaires et honoraires", ("6136",)), ("Redevances pour brevets, marques, droits et valeurs similaires", ("6137",)),
        ("Transports", ("6142",)), ("Déplacements, missions et réceptions", ("6143",))], "Reste du poste"),
    ("617", "Charges de personnel", ("617",), [("Rémunération du personnel", ("6171",)), ("Charges sociales", ("6174",))], "Reste du poste"),
    ("618", "Autres charges d'exploitation", ("618",), [("Jetons de présence", ("6181",)), ("Pertes sur créances irrécouvrables", ("6182",))], "Reste du poste"),
    ("638", "Autres charges financières", ("638",), [("Charges nettes sur cessions de titres et valeurs de placement", ("6385",))], "Reste du poste"),
    ("658", "Autres charges non courantes", ("658",), [
        ("Pénalités sur marchés et dédits", ("6581",)), ("Rappels d'impôts (autres qu'impôts sur les résultats)", ("6582",)),
        ("Pénalités et amendes fiscales ou pénales", ("6583",)), ("Créances devenues irrécouvrables", ("6585",))], "Reste du poste"),
    ("711", "Ventes de marchandises", ("711",), [("Ventes de marchandises au Maroc", ("7111",)), ("Ventes de marchandises à l'étranger", ("7113",))], "Reste du poste"),
    ("712", "Ventes de biens et services produits", ("712",), [
        ("Ventes de biens au Maroc", ("7121",)), ("Ventes de biens à l'étranger", ("7122",)), ("Ventes de services au Maroc", ("7124",)),
        ("Ventes de services à l'étranger", ("7125",)), ("Redevances pour brevets, marques, droits et valeurs similaires", ("7126",))], "Reste du poste"),
    ("713", "Variation des stocks de produits", ("713",), [
        ("Variation des stocks de biens produits (±)", ("7132",)), ("Variation des stocks de services en cours (±)", ("7134",)),
        ("Variation des stocks de produits en cours (±)", ("7131",))], "Reste du poste"),
    ("718", "Autres produits d'exploitation", ("718",), [("Jetons de présence reçus", ("7181",))], "Reste du poste (produits divers)"),
    ("719", "Reprises d'exploitation, transferts de charges", ("719",), [("Transferts de charges", ("7197",))], "Reprises"),
    ("738", "Intérêts et autres produits financiers", ("738",), [
        ("Intérêts et produits assimilés", ("7381",)), ("Revenus des créances rattachées à des participations", ("7383",)),
        ("Produits nets sur cessions de titres et valeurs de placement", ("7385",))], "Reste du poste"),
)


def postes_cpc(soldes, soldes_n1, n1_disponible):
    def total(source, prefixes):
        sens = 1 if prefixes[0][0] == "6" else -1
        return sens * sum((money(money(v["debit"]) - money(v["credit"])) for c, v in (source or {}).items() if c.startswith(tuple(prefixes))), ZERO)

    def ligne(type_, code, libelle, n, n1):
        return {"type": type_, "code": code, "libelle": libelle, "montant": None if n is None else float(n + ZERO), "n1": None if n1 is None else float(n1 + ZERO)}

    lignes = []
    for code, titre, racine, details, reste in POSTES_CPC:
        lignes.append(ligne("titre", code, titre, None, None))
        n, n1 = total(soldes, racine), total(soldes_n1, racine) if n1_disponible else None
        cumul = cumul1 = ZERO
        for libelle, prefixes in details:
            v, v1 = total(soldes, prefixes), total(soldes_n1, prefixes) if n1_disponible else None
            cumul += v; cumul1 += v1 or ZERO
            lignes.append(ligne("ligne", "", libelle, v, v1))
        lignes.append(ligne("ligne", "", reste, n - cumul, None if n1 is None else n1 - cumul1))
        lignes.append(ligne("total", code, f"Total {titre}", n, n1))
    t = _tableau("POSTES_CPC", "POSTES", "Détail des postes du CPC", (("montant", "Exercice N"), ("n1", "Exercice N-1")), lignes,
                 ["Le reste du poste comprend les rabais, remises et ristournes et les opérations des exercices antérieurs."])
    t["colonnes"].insert(0, {"cle": "code", "label": "Poste"})
    return t


# ── Immobilisations, amortissements, provisions ──────────────────────────────
# (section, libellé, comptes bruts, comptes d'amortissement). Le préfixe le plus long l'emporte.
RUBRIQUES = (
    ("Immobilisations en non-valeurs", ("21", "281"), (
        ("Frais préliminaires", "211", "2811"), ("Charges à répartir sur plusieurs exercices", "212", "2812"),
        ("Primes de remboursement des obligations", "213", "2813"))),
    ("Immobilisations incorporelles", ("22", "282"), (
        ("Immobilisation en recherche et développement", "221", "2821"), ("Brevets, marques, droits et valeurs similaires", "222", "2822"),
        ("Fonds commercial", "223", "2823"), ("Autres immobilisations incorporelles", "228", "2828"))),
    ("Immobilisations corporelles", ("23", "283"), (
        ("Terrains", "231", "2831"), ("Constructions", "232", "2832"), ("Installations techniques, matériel et outillage", "233", "2833"),
        ("Matériel de transport", "234", "2834"), ("Mobilier, matériel de bureau et aménagements divers", "235", "2835"),
        ("Matériel informatique", "2355", "28355"), ("Autres immobilisations corporelles", "238", "2838"),
        ("Immobilisations corporelles en cours", "239", "2839"))),
)
PROVISIONS = (
    ("1. Provisions pour dépréciation de l'actif immobilisé", "29", "A"), ("2. Provisions réglementées", "135", "A"),
    ("3. Provisions durables pour risques et charges", "15", "A"),
    ("4. Provisions pour dépréciation de l'actif circulant (hors trésorerie)", "39", "B"),
    ("5. Autres provisions pour risques et charges", "45", "B"), ("6. Provisions pour dépréciation des comptes de trésorerie", "59", "B"),
)
DOTATIONS_AMORT = ("6191", "6192", "6193", "61981", "6391", "6591")
DOTATIONS_PROV = {"exploitation": ("6194", "6195", "6196", "61984"), "financier": ("6392", "6393", "6394", "6396", "6398"), "non_courant": ("6594", "6595", "6596", "6598")}
REPRISES_PROV = {"exploitation": ("7194", "7195", "7196", "71984"), "financier": ("7392", "7393", "7394", "7396", "7398"), "non_courant": ("7594", "7595", "7596", "7598")}


def _somme(nets, prefixes, sens):
    """Total des soldes d'une écriture dans un seul sens (1 = débit, -1 = crédit)."""
    return sum((sens * v for c, v in nets.items() if c.startswith(prefixes) and sens * v > 0), ZERO)


def _immobilisations_ecriture(nets, sortie):
    """Classe les comptes 21/22/23 d'une écriture. Retourne {compte: {colonne: montant positif}}."""
    immos = {c: v for c, v in nets.items() if c.startswith(("21", "22", "23"))}
    debits, credits = {c: v for c, v in immos.items() if v > 0}, {c: -v for c, v in immos.items() if v < 0}
    total_d, total_c = sum(debits.values(), ZERO), sum(credits.values(), ZERO)
    out = defaultdict(lambda: defaultdict(lambda: ZERO))
    nature = {"cession": "cession", "rebut": "retrait"}.get(sortie) or ("cession" if _somme(nets, ("751",), -1) else None)
    virement = ZERO
    for c, v in credits.items():
        if nature: out[c][nature] += v
        elif total_d and (total_d == total_c or (total_d > total_c and len(debits) == 1)) and not _somme(nets, ("651",), 1):
            out[c]["virement_moins"] += v; virement = total_c
        else: out[c]["autres"] -= v
    production = _somme(nets, ("714",), -1)
    for c, v in debits.items():
        if credits and not nature and not virement: out[c]["autres"] += v
        elif virement == total_d: out[c]["virement_plus"] += v
        elif production == total_d: out[c]["production"] += v
        elif not virement and not production: out[c]["acquisition"] += v
        elif len(debits) == 1 and virement + production < v:
            out[c]["virement_plus"] += virement; out[c]["production"] += production; out[c]["acquisition"] += v - virement - production
        else: out[c]["autres"] += v
    return out


def _amortissements_ecriture(nets, sortie):
    credits, out = _somme(nets, ("281", "282", "283"), -1), defaultdict(lambda: defaultdict(lambda: ZERO))
    dotation = credits and _somme(nets, DOTATIONS_AMORT, 1) == credits
    sort = bool(sortie) or bool(_somme(nets, ("21", "22", "23"), -1) and not _somme(nets, ("21", "22", "23"), 1))
    for c, v in nets.items():
        if not c.startswith(("281", "282", "283")): continue
        if v < 0: out[c]["dotation" if dotation else "autres"] += -v
        elif sort: out[c]["sortie"] += v
        else: out[c]["autres"] -= v
    return out


def _provisions_ecriture(nets):
    out = defaultdict(lambda: defaultdict(lambda: ZERO))
    for sens, familles, prefixe in ((-1, DOTATIONS_PROV, "dot_"), (1, REPRISES_PROV, "rep_")):
        cats = {p: _somme(nets, (p,), sens) for _, p, _ in PROVISIONS}
        cats = {p: v for p, v in cats.items() if v}
        natures = {n: _somme(nets, pre, -sens) for n, pre in familles.items()}
        natures = {n: v for n, v in natures.items() if v}
        egal = sum(cats.values(), ZERO) == sum(natures.values(), ZERO)
        for p, v in cats.items():
            memes = [n for n, x in natures.items() if x == v]
            if egal and len(natures) == 1: out[p][prefixe + next(iter(natures))] += v
            elif egal and len(cats) == 1:
                for n, x in natures.items(): out[p][prefixe + n] += x
            elif len(memes) == 1 and list(cats.values()).count(v) == 1: out[p][prefixe + memes[0]] += v
            else: out[p]["autres"] += -sens * v
    return out


def _mouvements(ecritures, sorties):
    """Cumule les écritures. Une contrepassation du même exercice annule la colonne de l'écriture d'origine."""
    connues = {e["id"] for e in ecritures}
    ouverture = defaultdict(lambda: ZERO)
    cumuls = [defaultdict(lambda: defaultdict(lambda: ZERO)) for _ in range(3)]
    for e in ecritures:
        nets = defaultdict(lambda: ZERO)
        for compte, debit, credit in e["lignes"]: nets[str(compte)] += money(debit) - money(credit)
        if e["journal"] == "AN":
            for c, v in nets.items(): ouverture[c] += v
            continue
        origine = e.get("contrepassation_de_id"); signe = 1
        if origine:
            if origine in connues: signe = -1; nets = {c: -v for c, v in nets.items()}
        sortie = sorties.get(origine if signe < 0 else e["id"])
        for cumul, res in zip(cumuls, (_immobilisations_ecriture(nets, sortie), _amortissements_ecriture(nets, sortie), _provisions_ecriture(nets))):
            for c, colonnes in res.items():
                for col, v in colonnes.items():
                    # Origine hors exercice : la correction n'est pas un mouvement ordinaire de l'année.
                    if origine and signe > 0 and col != "autres":
                        cumul[c]["autres"] += v if col in PLUS else -v
                    else: cumul[c][col] += signe * v
    return ouverture, cumuls


PLUS = {"acquisition", "production", "virement_plus", "dotation", "dot_exploitation", "dot_financier", "dot_non_courant", "autres"}


def rubrique(compte, position):
    """(section, libellé) du compte ; `position` : 0 pour les valeurs brutes, 1 pour les amortissements."""
    trouves = [(len(r[1 + position]), s, r[0]) for s, _, rs in RUBRIQUES for r in rs if compte.startswith(r[1 + position])]
    if trouves: return max(trouves)[1:]
    return next(((s, "Autres comptes de la rubrique") for s, racines, _ in RUBRIQUES if compte.startswith(racines[position])), None)


def _lignes_rubriques(ouverture, cumul, colonnes, position, sens):
    valeurs = defaultdict(lambda: defaultdict(lambda: ZERO))
    for section, racines, _ in RUBRIQUES:
        for compte in set(ouverture) | set(cumul):
            if not compte.startswith(racines[position]): continue
            cle = rubrique(compte, position)
            valeurs[cle]["debut"] += sens * ouverture.get(compte, ZERO)
            for col, v in cumul.get(compte, {}).items(): valeurs[cle][col] += v
    return _presenter([(s, [r[0] for r in rs] + ["Autres comptes de la rubrique"]) for s, _, rs in RUBRIQUES], valeurs, colonnes)


def _presenter(sections, valeurs, colonnes, total="Total général"):
    cles = [c for c, _ in colonnes]
    def ligne(type_, libelle, v):
        v = {**v, "fin": v.get("debut", ZERO) + sum((x if c in PLUS else -x for c, x in v.items() if c not in ("debut", "fin")), ZERO)}
        return {"type": type_, "libelle": libelle, **{c: float(money(v.get(c, ZERO)) + ZERO) for c in cles}}
    lignes, general = [], defaultdict(lambda: ZERO)
    for section, libelles in sections:
        somme = defaultdict(lambda: ZERO); lignes.append({"type": "titre", "libelle": section})
        for libelle in libelles:
            v = valeurs.get((section, libelle), {})
            if libelle.startswith("Autres comptes") and not any(v.values()): continue
            for c, x in v.items(): somme[c] += x; general[c] += x
            lignes.append(ligne("ligne", libelle, v))
        lignes.append(ligne("total", f"Total — {section}", somme))
    lignes.append(ligne("total", total, general))
    return lignes


def _nettoyer(lignes, colonnes, quoi):
    """La colonne « à préciser » n'apparaît que si elle sert."""
    if any(l.get("autres") for l in lignes):
        return colonnes, [f"« À préciser » : {quoi} que les écritures ne permettent pas de classer avec certitude. À vérifier avec le comptable."]
    for l in lignes: l.pop("autres", None)
    return [c for c in colonnes if c[0] != "autres"], []


def tableaux_immobilisations(ecritures, sorties):
    ouverture, (immos, amorts, provs) = _mouvements(ecritures, sorties)
    out = []
    for code, titre, cumul, position, sens, colonnes, quoi in (
        ("IMMOBILISATIONS", "Tableau des immobilisations autres que financières", immos, 0, 1,
         [("debut", "Brut début"), ("acquisition", "Acquisition"), ("production", "Production pour elle-même"), ("virement_plus", "Virement +"),
          ("cession", "Cession"), ("retrait", "Retrait"), ("virement_moins", "Virement −"), ("autres", "À préciser"), ("fin", "Brut fin")], "mouvements"),
        ("AMORTISSEMENTS", "Tableau des amortissements", amorts, 1, -1,
         [("debut", "Cumul début"), ("dotation", "Dotation de l'exercice"), ("sortie", "Sur immobilisations sorties"), ("autres", "À préciser"), ("fin", "Cumul fin")], "reprises ou corrections"),
    ):
        lignes = _lignes_rubriques(ouverture, cumul, colonnes, position, sens)
        colonnes, notes = _nettoyer(lignes, colonnes, quoi)
        out.append(_tableau(code, "IMMO", titre, colonnes, lignes, notes))

    colonnes = [("debut", "Début"), ("dot_exploitation", "Dotations exploitation"), ("dot_financier", "Dotations financières"), ("dot_non_courant", "Dotations non courantes"),
                ("rep_exploitation", "Reprises exploitation"), ("rep_financier", "Reprises financières"), ("rep_non_courant", "Reprises non courantes"), ("autres", "À préciser"), ("fin", "Fin")]
    noms = {"A": "Provisions durables (A)", "B": "Autres provisions (B)"}; valeurs = {}
    for libelle, prefixe, groupe in PROVISIONS:
        v = defaultdict(lambda: ZERO, provs.get(prefixe, {}))
        v["debut"] = -sum((x for c, x in ouverture.items() if c.startswith(prefixe)), ZERO)
        valeurs[(noms[groupe], libelle)] = v
    lignes = _presenter([(noms[g], [l for l, _, x in PROVISIONS if x == g]) for g in "AB"], valeurs, colonnes, "Total (A + B)")
    colonnes, notes = _nettoyer(lignes, colonnes, "dotations, reprises ou utilisations")
    out.append(_tableau("PROVISIONS", "IMMO", "Tableau des provisions", colonnes, lignes, notes))
    return out


# ── Passage du résultat comptable au résultat fiscal ─────────────────────────
def _nature_retraitement(compte_source):
    comptes = re.findall(r"\b[67]\d{2,}", str(compte_source or ""))
    if comptes and all(c[:2] in ("61", "63", "71", "73") for c in comptes): return "courantes"
    if comptes and all(c[:2] in ("65", "67", "75") for c in comptes): return "non courantes"
    return "à classer (courantes ou non courantes)"


def passage_fiscal(fiscal, exercice):
    calc = (fiscal or {}).get("calcul") or {}
    if not calc: return None
    is_comptabilise = money((fiscal.get("source_comptable") or {}).get("is_deja_comptabilise"))
    net = money(calc.get("resultat_comptable_avant_is")) - is_comptabilise
    lignes, notes = [], []

    def ajouter(type_, libelle, montant=None):
        lignes.append({"type": type_, "libelle": libelle, "montant": None if montant is None else float(money(montant) + ZERO)})

    ajouter("titre", "I. Résultat net comptable")
    ajouter("ligne", "Bénéfice net", max(net, ZERO)); ajouter("ligne", "Perte nette", max(-net, ZERO))
    attendus = {"reintegration": money(calc.get("reintegrations")) + is_comptabilise, "deduction": money(calc.get("deductions"))}
    for type_, titre, total in (("reintegration", "II. Réintégrations fiscales", "Total des réintégrations"), ("deduction", "III. Déductions fiscales", "Total des déductions")):
        ajouter("titre", titre)
        groupes = defaultdict(list)
        if type_ == "reintegration" and is_comptabilise: groupes["non courantes"].append(("Impôt sur les résultats comptabilisé", is_comptabilise))
        for r in fiscal.get("retraitements") or []:
            if r.get("type") == type_ and r.get("montant"): groupes[_nature_retraitement(r.get("compte_source"))].append((r.get("libelle"), money(r["montant"])))
        for nature in ("courantes", "non courantes", "à classer (courantes ou non courantes)"):
            if groupes[nature]:
                ajouter("sous_titre", nature[0].upper() + nature[1:])
                for libelle, montant in groupes[nature]: ajouter("ligne", libelle, montant)
        if not any(groupes.values()): ajouter("ligne", "Néant", ZERO)
        if groupes["à classer (courantes ou non courantes)"]:
            notes.append("Des retraitements n'indiquent pas un compte qui permette de les dire courants ou non courants. Précisez le compte dans Résultat fiscal / IS.")
        ecart = attendus[type_] - sum((m for g in groupes.values() for _, m in g), ZERO)
        if ecart: ajouter("ligne", "Écart avec le calcul fiscal — à vérifier", ecart)
        ajouter("total", total, attendus[type_])
    brut = money(calc.get("resultat_fiscal_avant_deficit"))
    ajouter("titre", "IV. Résultat brut fiscal")
    ajouter("ligne", "Bénéfice brut fiscal (A)", max(brut, ZERO)); ajouter("ligne", "Déficit brut fiscal (B)", max(-brut, ZERO))

    deficits = fiscal.get("deficits") or {}
    impute, amort_impute = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
    for p in deficits.get("proposition") or []:
        (amort_impute if p["nature"] == "amortissements" else impute)[int(p["exercice_origine"])] += money(p["montant"])
    ajouter("titre", "V. Reports déficitaires imputés (C)")
    for annee in range(exercice - 4, exercice): ajouter("ligne", f"Exercice {annee}", impute[annee])
    ajouter("ligne", "Amortissements fiscalement différés", sum(amort_impute.values(), ZERO))
    ajouter("total", "Total des reports imputés", calc.get("deficit_impute"))
    if deficits.get("proposition") and not deficits.get("confirmation_a_jour"):
        notes.append("L'imputation des déficits est une proposition : elle reste à confirmer dans Résultat fiscal / IS.")
    ajouter("titre", "VI. Résultat net fiscal")
    ajouter("total", "Bénéfice net fiscal (A − C)", calc.get("benefice_fiscal_imposable")); ajouter("total", "Déficit net fiscal (B)", max(-brut, ZERO))

    genere = deficits.get("deficit_genere_propose") or {}
    lots = [l for l in deficits.get("inventaire") or [] if int(l["exercice_origine"]) < exercice]
    differes = sum((money(l.get("amortissements_eligibles")) for l in lots), ZERO) - sum(amort_impute.values(), ZERO) + money(genere.get("part_amortissements"))
    ajouter("titre", "VII. Restant à reporter après l'exercice")
    ajouter("ligne", "Cumul des amortissements fiscalement différés", differes)
    restants = {a: sum((money(l.get("ordinaire_eligible")) for l in lots if int(l["exercice_origine"]) == a), ZERO) - impute[a] for a in range(exercice - 3, exercice)}
    restants[exercice] = money(genere.get("part_ordinaire"))
    for annee, montant in restants.items(): ajouter("ligne", f"Déficit de l'exercice {annee}", montant)
    ajouter("total", "Total restant à reporter", differes + sum(restants.values(), ZERO))
    return _tableau("PASSAGE", "FISCAL", "Passage du résultat net comptable au résultat net fiscal", (("montant", "Montant"),), lignes, notes)


# ── Lecture de la base ───────────────────────────────────────────────────────
def lire_ecritures(db, societe_id, exercice):
    """Écritures validées qui touchent un compte suivi, hors clôture technique, et sorties du registre."""
    import models
    from services.etats_synthese_service import _est_cloture_technique
    E, L = models.Ecriture, models.LigneEcriture
    suivis = ("21", "22", "23", "28", "29", "39", "59", "135", "15", "45", "31")
    base = (E.societe_id == societe_id, E.exercice == exercice, E.est_validee.is_(True), ~_est_cloture_technique())
    from sqlalchemy import or_, select
    ids = select(L.ecriture_id).join(E, E.id == L.ecriture_id).where(*base, or_(*(L.compte.like(p + "%") for p in suivis)))
    rows = (db.query(E.id, E.journal, E.contrepassation_de_id, L.compte, L.debit, L.credit)
            .join(L, L.ecriture_id == E.id).filter(E.id.in_(ids)).order_by(E.id, L.id).all())
    ecritures = {}
    for r in rows:
        e = ecritures.setdefault(r.id, {"id": r.id, "journal": getattr(r.journal, "value", r.journal), "contrepassation_de_id": r.contrepassation_de_id, "lignes": []})
        e["lignes"].append((str(r.compte), r.debit, r.credit))
    I = models.Immobilisation
    sorties = {i: t for i, t in db.query(I.ecriture_sortie_id, I.type_sortie).filter(I.societe_id == societe_id, I.ecriture_sortie_id.isnot(None))}
    return list(ecritures.values()), sorties


def construire_tableaux(db, societe_id, exercice, soldes, soldes_n1, n1_disponible, fiscal):
    from services.liasse_annexes_service import construire_annexes
    passage = passage_fiscal(fiscal, int(exercice))
    ecritures, sorties = lire_ecritures(db, societe_id, exercice)
    immos, amorts, provs = tableaux_immobilisations(ecritures, sorties)
    dotations, stocks = construire_annexes(db, societe_id, exercice, soldes, ecritures, amorts)
    return [postes_cpc(soldes, soldes_n1, n1_disponible), immos, amorts, dotations, provs, stocks] + ([passage] if passage else [])
