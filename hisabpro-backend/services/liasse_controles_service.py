# -*- coding: utf-8 -*-
"""Rapprochements entre tableaux avant finalisation (lot 997). Lecture seule."""
from __future__ import annotations

from decimal import Decimal

from services.liasse_tableaux_service import ZERO, money

MARGE = Decimal("0.01")
RESULTATS = ("116", "118", "119")          # report à nouveau, résultats en instance, résultat non affecté


def _net(soldes, prefixes):
    """Solde créditeur net des comptes commençant par ces préfixes."""
    return money(sum((money(v.get("credit")) - money(v.get("debit")) for c, v in soldes.items() if str(c).startswith(tuple(prefixes))), ZERO))


def _ecart(nom, tableau, autre, titre_autre):
    return "" if abs(tableau - autre) <= MARGE else f"{nom} : tableau {tableau:.2f} / {titre_autre} {autre:.2f} MAD."


def controles_tableaux(tableaux, bilan, soldes_n1, n1_disponible):
    """[(code, libellé, ok, détail, bloquant)] : tableaux ↔ bilan, ouverture ↔ N-1, montants à préciser."""
    t = {x["code"]: x for x in tableaux}
    if not {"IMMOBILISATIONS", "AMORTISSEMENTS", "PROVISIONS"} <= set(t): return []
    total = lambda code, cle: money(t[code]["lignes"][-1].get(cle))
    prov = {l["libelle"][0]: l for l in t["PROVISIONS"]["lignes"] if l["type"] == "ligne"}
    provisions = lambda numeros, cle: money(sum((money(prov[n].get(cle)) for n in numeros), ZERO))
    passif = sum((money(r["montant"]) for s in ("financement_permanent", "passif_circulant") for r in bilan["passif"][s] if r["code"] in ("151/155", "45")), ZERO)
    brut = sum((money(r["brut"]) for r in bilan["actif"]["immobilise"] if r["code"] in ("21", "22", "23")), ZERO)
    ecarts = [_ecart("Valeurs brutes des immobilisations", total("IMMOBILISATIONS", "fin"), brut, "bilan"),
              _ecart("Amortissements et provisions de l'actif", total("AMORTISSEMENTS", "fin") + provisions("146", "fin"), money(bilan["actif"]["total"]["amort_prov"]), "bilan"),
              _ecart("Provisions du passif", provisions("35", "fin"), money(passif), "bilan")]
    out = [("TABLEAUX_BILAN", "Immobilisations, amortissements et provisions égaux au bilan", not any(ecarts), " ".join(filter(None, ecarts)), True)]
    if n1_disponible:
        ecarts = [_ecart("Valeurs brutes", total("IMMOBILISATIONS", "debut"), -_net(soldes_n1, ("21", "22", "23")), "fin N-1"),
                  _ecart("Amortissements", total("AMORTISSEMENTS", "debut"), _net(soldes_n1, ("28",)), "fin N-1"),
                  _ecart("Provisions", total("PROVISIONS", "debut"), _net(soldes_n1, ("29", "135", "15", "39", "45", "59")), "fin N-1")]
        out.append(("TABLEAUX_OUVERTURE", "Début des tableaux égal à la fin de l'exercice précédent", not any(ecarts),
                    " ".join(filter(None, ecarts)) + (" Vérifiez les à-nouveaux." if any(ecarts) else ""), False))
    flous = [x["titre"] for x in (t[c] for c in ("IMMOBILISATIONS", "AMORTISSEMENTS", "PROVISIONS")) if any(l.get("autres") for l in x["lignes"])]
    out.append(("TABLEAUX_A_PRECISER", "Aucun mouvement à préciser dans les tableaux", not flous, ("À préciser : " + ", ".join(flous) + ".") if flous else "", False))
    return out


def controle_affectation(soldes, soldes_n1, resultat_n1, n1_disponible, affectations, c2=None):
    """Report à nouveau et résultats en attente ↔ résultat N-1 et affectations comptabilisées.

    `affectations` : lignes (compte, débit, crédit) des écritures d'affectation de l'exercice.
    """
    code, libelle = "AFFECTATION_RESULTAT", "Affectation du résultat cohérente avec le report à nouveau"
    if not n1_disponible:
        return code, libelle, True, "Exercice précédent absent : contrôle non applicable.", False
    distribue = money(sum((money(c) - money(d) for compte, d, c in affectations if not str(compte).startswith(RESULTATS)), ZERO))
    attendu = _net(soldes_n1, RESULTATS) + money(resultat_n1) - distribue
    reel = _net(soldes, RESULTATS)
    details = []
    if abs(attendu - reel) > MARGE:
        details.append(f"Report à nouveau et résultats en attente : attendu {attendu:.2f} (fin N-1 {_net(soldes_n1, RESULTATS):.2f} + résultat N-1 {money(resultat_n1):.2f} "
                       f"− réserves et dividendes affectés {distribue:.2f}), comptabilisé {reel:.2f}, écart {reel - attendu:.2f} MAD. "
                       "Vérifiez les à-nouveaux et l'affectation du résultat.")
    if affectations and (c2 or {}).get("neant"):
        details.append("L'ETIC C2 indique « Néant » alors qu'une affectation est comptabilisée dans l'exercice.")
    return code, libelle, not details, " ".join(details), False


def lignes_affectation(db, societe_id, exercice):
    """Écritures d'affectation validées de l'exercice et leurs contrepassations."""
    import models
    from sqlalchemy import or_, select
    E, L = models.Ecriture, models.LigneEcriture
    ids = select(E.id).where(E.societe_id == societe_id, E.reference.like("AFFECT-RESULTAT-%"), E.est_validee.is_(True))
    return [(r.compte, r.debit, r.credit) for r in db.query(L.compte, L.debit, L.credit).join(E, E.id == L.ecriture_id).filter(
        E.societe_id == societe_id, E.exercice == exercice, E.est_validee.is_(True), or_(E.id.in_(ids), E.contrepassation_de_id.in_(ids)))]
