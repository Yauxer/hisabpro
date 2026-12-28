# -*- coding: utf-8 -*-
"""Lot 999 : locations et baux, intérêts des emprunts auprès des associés et des tiers.

Saisie manuelle : la comptabilité ne connaît ni le bail, ni le propriétaire, ni le contrat
de prêt. Colonnes relevées dans des liasses publiées (docs/audit/
SOURCES_LIASSE_TABLEAUX_ABSENTS_20261228_998.md), et non sur l'imprimé officiel.
Une information inconnue reste vide et signalée, jamais mise à zéro.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import json
import re

from sqlalchemy import text

from services.liasse_tableaux_service import ZERO, money

CONTRATS = {"ordinaire": "Bail ordinaire", "leasing": "Leasing"}
CATEGORIES = {"associe": "Associé", "tiers": "Autre tiers (hors banque)"}
MAX_LIGNES, PLAFOND = 200, Decimal("9999999999999.99")


def _c(cle, label, type_="texte", **plus):
    return {"cle": cle, "label": label, "type": type_, **plus}


SAISIES = {
    "LOCATIONS": {"titre": "Tableau des locations et baux autres que le crédit-bail", "ligne": "Location", "champs": [
        _c("nature", "Nature du bien loué", requis=True), _c("lieu", "Lieu de situation"), _c("proprietaire", "Nom ou raison sociale du propriétaire", requis=True),
        _c("adresse", "Adresse du propriétaire"), _c("identifiant_fiscal", "Identifiant fiscal du propriétaire"), _c("piece_identite", "CNI ou carte de séjour"),
        _c("date_acte", "Date de l'acte de location", "date"), _c("montant_annuel", "Montant annuel de location", "montant"),
        _c("loyer_exercice", "Loyer compris dans les charges de l'exercice", "montant", annuel=True), _c("contrat", "Nature du contrat", "choix", requis=True, options=CONTRATS),
        _c("periode", "Leasing : période en cours (1re, 2e…)", facultatif=True, annuel=True)]},
    "INTERETS": {"titre": "État des intérêts des emprunts contractés auprès des associés et des tiers autres que les organismes de banque ou de crédit", "ligne": "Emprunt", "champs": [
        _c("categorie", "Prêteur", "choix", requis=True, options=CATEGORIES), _c("nom", "Nom ou raison sociale", requis=True), _c("adresse", "Adresse"),
        _c("identifiant_fiscal", "Identifiant fiscal"), _c("piece_identite", "CNI ou carte de séjour"), _c("montant", "Montant du prêt", "montant", requis=True),
        _c("date_pret", "Date du prêt", "date"), _c("duree_mois", "Durée en mois", "entier"), _c("taux", "Taux d'intérêt annuel (%)", "taux"),
        _c("charge_globale", "Charge financière globale", "montant"),
        _c("ant_principal", "Remboursé avant l'exercice : principal", "montant"), _c("ant_interets", "Remboursé avant l'exercice : intérêts", "montant"),
        _c("ex_principal", "Remboursé dans l'exercice : principal", "montant", annuel=True), _c("ex_interets", "Remboursé dans l'exercice : intérêts", "montant", annuel=True),
        _c("observations", "Observations", facultatif=True)]},
}


# ── Validation ───────────────────────────────────────────────────────────────
def _valeur(champ, v):
    """Valeur normalisée (texte ou None) ; ValueError avec un message lisible."""
    if v is None or (isinstance(v, str) and not v.strip()): return None
    if isinstance(v, (bool, list, dict, float)): raise ValueError("valeur invalide")
    v, type_ = " ".join(str(v).split()), champ["type"]
    if type_ == "choix":
        if v not in champ["options"]: raise ValueError("choix inconnu")
    elif type_ == "date":
        try: valide = re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) and 1900 <= date.fromisoformat(v).year <= 2100
        except ValueError: valide = False
        if not valide: raise ValueError("date invalide")
    elif type_ == "entier":
        if not re.fullmatch(r"\d{1,4}", v) or not 1 <= int(v) <= 1200: raise ValueError("nombre de mois entre 1 et 1200 attendu")
        v = str(int(v))
    elif type_ in ("montant", "taux"):
        try: n = Decimal(v.replace(" ", "").replace(",", "."))
        except InvalidOperation: raise ValueError("nombre invalide")
        if not n.is_finite() or n < 0 or n > (100 if type_ == "taux" else PLAFOND) or n != n.quantize(Decimal("0.01")):
            raise ValueError("taux entre 0 et 100, deux décimales au plus" if type_ == "taux" else "montant positif, deux décimales au plus")
        v = f"{n:.2f}"
    elif len(v) > 200: raise ValueError("200 caractères au plus")
    return v


def valider(code, contenu, date_fin):
    """Contenu normalisé ; ValueError qui nomme la ligne et le champ."""
    modele = SAISIES[code]; lignes = contenu.get("lignes") or []; neant = contenu.get("neant") is True
    if not isinstance(lignes, list) or len(lignes) > MAX_LIGNES or not all(isinstance(l, dict) for l in lignes): raise ValueError(f"{MAX_LIGNES} lignes au plus.")
    if neant and lignes: raise ValueError("« Néant » n'est possible que sans aucune ligne.")
    out = []
    for i, brute in enumerate(lignes, 1):
        l, nom = {}, f"{modele['ligne']} {i}"
        for c in modele["champs"]:
            try: l[c["cle"]] = _valeur(c, brute.get(c["cle"]))
            except ValueError as e: raise ValueError(f"{nom}, « {c['label']} » : {e}.")
            if c.get("requis") and l[c["cle"]] is None: raise ValueError(f"{nom} : « {c['label']} » est obligatoire.")
        jour = l.get("date_acte") or l.get("date_pret")
        if jour and jour > date_fin.isoformat(): raise ValueError(f"{nom} : la date est après la fin de l'exercice.")
        if code == "INTERETS" and money(l["ant_principal"]) + money(l["ex_principal"]) > money(l["montant"]):
            raise ValueError(f"{nom} : le principal remboursé dépasse le montant du prêt.")
        out.append(l)
    return {"neant": neant, "lignes": out}


def manques(code, l):
    """Libellés des champs encore vides ; un seul identifiant suffit."""
    vides = [c["label"] for c in SAISIES[code]["champs"] if not c.get("facultatif") and l.get(c["cle"]) is None and c["cle"] not in ("identifiant_fiscal", "piece_identite")]
    if not l.get("identifiant_fiscal") and not l.get("piece_identite"): vides.append("Identifiant fiscal ou CNI")
    if l.get("contrat") == "leasing" and not l.get("periode"): vides.append("Période du leasing")
    return vides


def reprendre(code, contenu):
    """Lignes de l'exercice précédent : l'annuel est à ressaisir, les remboursements s'ajoutent aux antérieurs."""
    out = []
    for l in contenu.get("lignes") or []:
        n = dict(l)
        if code == "INTERETS":
            for a, e in (("ant_principal", "ex_principal"), ("ant_interets", "ex_interets")):
                n[a] = None if None in (l.get(a), l.get(e)) else f"{money(l[a]) + money(l[e]):.2f}"
        for c in SAISIES[code]["champs"]:
            if c.get("annuel"): n[c["cle"]] = None
        out.append(n)
    return out


# ── Base ─────────────────────────────────────────────────────────────────────
def installee(db):
    return db.get_bind().dialect.name == "postgresql" and bool(db.scalar(text("SELECT to_regclass('public.liasse_contrats_saisies') IS NOT NULL")))


def lire(db, societe_id, exercice):
    """{code: contenu} des saisies de l'exercice ; None si la migration 141 n'est pas installée."""
    if not installee(db): return None
    r = db.execute(text("SELECT code,contenu FROM liasse_contrats_saisies WHERE societe_id=:s AND exercice=:e"), {"s": societe_id, "e": exercice})
    return {x.code: x.contenu for x in r}


def enregistrer(db, societe_id, exercice, code, contenu, auteur_id):
    db.execute(text("""INSERT INTO liasse_contrats_saisies(societe_id,exercice,code,contenu,updated_by) VALUES(:s,:e,:c,CAST(:j AS jsonb),:u)
        ON CONFLICT(societe_id,exercice,code) DO UPDATE SET contenu=excluded.contenu,updated_by=excluded.updated_by,updated_at=clock_timestamp()"""),
               {"s": societe_id, "e": exercice, "c": code, "j": json.dumps(contenu, ensure_ascii=False), "u": auteur_id})


# ── Tableaux ─────────────────────────────────────────────────────────────────
COLONNES = {
    "LOCATIONS": (("libelle", "Nature du bien loué", 28, False), ("lieu", "Lieu de situation", 26, False), ("proprietaire", "Propriétaire", 26, False), ("adresse", "Adresse du propriétaire", 28, False),
                  ("identifiant_fiscal", "IF du propriétaire", 14, False), ("piece_identite", "CNI ou carte de séjour", 14, False), ("date_acte", "Date de l'acte", 15, False),
                  ("montant_annuel", "Montant annuel", 17, True), ("loyer_exercice", "Loyer en charges de l'exercice", 17, True), ("contrat", "Nature du contrat", 22, False)),
    "INTERETS": (("libelle", "Nom ou raison sociale", 26, False), ("adresse", "Adresse", 24, False), ("identifiant_fiscal", "IF", 13, False), ("piece_identite", "CNI", 13, False),
                 ("montant", "Montant du prêt", 16, True), ("date_pret", "Date du prêt", 16, False), ("duree_mois", "Durée (mois)", 12, False), ("taux", "Taux annuel", 12, False),
                 ("charge_globale", "Charge financière globale", 15, True), ("ant_principal", "Antérieurs : principal", 15, True), ("ant_interets", "Antérieurs : intérêts", 15, True),
                 ("ex_principal", "Exercice : principal", 15, True), ("ex_interets", "Exercice : intérêts", 15, True), ("observations", "Observations", 20, False)),
}


def _presenter(code, l):
    champs = {c["cle"]: c["type"] for c in SAISIES[code]["champs"]}; out = {"type": "ligne"}
    for cle, v in l.items():
        t = champs.get(cle)
        out[cle] = None if v is None else float(money(v)) if t == "montant" else "/".join(reversed(v.split("-"))) if t == "date" else v
    if l.get("taux") is not None: out["taux"] = f"{Decimal(l['taux']).normalize():f}".replace(".", ",") + "\u00a0%"
    if code == "LOCATIONS":
        out["libelle"] = out.pop("nature"); out["contrat"] = CONTRATS[l["contrat"]] + (f" ({l['periode']} période)" if l["contrat"] == "leasing" and l.get("periode") else ""); out.pop("periode", None)
    else: out["libelle"] = out.pop("nom"); out.pop("categorie")
    return out


def tableau(code, contenu):
    contenu = contenu or {}; saisies = contenu.get("lignes") or []; sommes = [c for c, _, _, num in COLONNES[code] if num]

    def total(libelle, source):
        # Une valeur inconnue rend le total inconnu.
        return {"type": "total", "libelle": libelle, **{c: None if any(l.get(c) is None for l in source) else float(sum((money(l[c]) for l in source), ZERO)) for c in sommes}}
    if not saisies: lignes = [{"type": "ligne", "libelle": "Néant" if contenu.get("neant") else "À compléter"}]
    elif code == "LOCATIONS": lignes = [_presenter(code, l) for l in saisies] + [total("Total", saisies)]
    else:
        lignes = []
        for cle, titre, fin in (("associe", "A. Associés", "Total associés"), ("tiers", "B. Tiers", "Total tiers")):
            groupe = [l for l in saisies if l["categorie"] == cle]
            lignes += [{"type": "titre", "libelle": titre}] + ([_presenter(code, l) for l in groupe] or [{"type": "ligne", "libelle": "Néant"}]) + [total(fin, groupe)]
        lignes.append(total("Total général", saisies))
    notes = ["Informations saisies par l'entreprise."]
    if any(manques(code, l) for l in saisies): notes.append("Des informations restent à compléter : les cases vides et leurs totaux ne sont pas des zéros.")
    return {"code": code, "onglet": "CONTRATS", "titre": SAISIES[code]["titre"], "lignes": lignes, "notes": notes,
            "colonnes": [{"cle": c, "label": l, "poids": p, **({"num": True} if num else {})} for c, l, p, num in COLONNES[code]]}


def controles(saisies, soldes):
    """Alertes seules : tableau non rempli, informations manquantes, loyers ↔ comptes 6131."""
    def net(*racines):
        return sum((money(v.get("debit")) - money(v.get("credit")) for c, v in soldes.items() if str(c).startswith(racines)), ZERO)

    def incomplets(code):
        return " ".join(f"{SAISIES[code]['ligne']} {i} : {', '.join(m)}." for i, l in enumerate(lignes[code], 1) if (m := manques(code, l)))
    lignes = {c: (saisies.get(c) or {}).get("lignes") or [] for c in SAISIES}; neant = {c: bool((saisies.get(c) or {}).get("neant")) for c in SAISIES}
    loyers = net("6131") - net("61317"); d = incomplets("LOCATIONS")
    if not lignes["LOCATIONS"]:
        if loyers: d = f"Les comptes 6131 portent {loyers:.2f} MAD" + (" alors que le tableau indique « Néant »." if neant["LOCATIONS"] else " : remplissez le tableau, ou indiquez « Néant ».")
        elif not neant["LOCATIONS"]: d = "Remplissez le tableau, ou indiquez « Néant »."
    elif all(l["loyer_exercice"] is not None for l in lignes["LOCATIONS"]):
        saisi = sum((money(l["loyer_exercice"]) for l in lignes["LOCATIONS"]), ZERO)
        if abs(saisi - loyers) > money("0.01"):
            d = f"{d} Loyers saisis {saisi:.2f} / comptes 6131 {loyers:.2f} MAD. Des charges locatives peuvent expliquer l'écart.".strip()
    out = [("TABLEAU_LOCATIONS", "Tableau des locations et baux rempli", not d, d, False)]
    d = incomplets("INTERETS")
    if not lignes["INTERETS"]:
        dettes, charges = -net("1483", "1485", "1488", "4463"), net("63113", "63114")
        if dettes > 0 or charges > 0:
            d = (f"Dettes envers des associés ou des tiers (1483, 1485, 1488, 4463) : {dettes:.2f} MAD ; intérêts (63113, 63114) : {charges:.2f} MAD. "
                 + ("Vérifiez que « Néant » est exact." if neant["INTERETS"] else "Remplissez le tableau si ce sont des emprunts, sinon indiquez « Néant »."))
        elif not neant["INTERETS"]: d = "Remplissez le tableau, ou indiquez « Néant »."
    return out + [("TABLEAU_INTERETS", "État des intérêts des emprunts rempli", not d, d, False)]
