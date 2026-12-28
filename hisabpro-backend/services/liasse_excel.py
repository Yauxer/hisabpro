# -*- coding: utf-8 -*-
"""Classeur Excel de la liasse (lot 997) : un onglet par tableau, prêt à imprimer.

Lit uniquement le dictionnaire de la liasse, recalculée ou archivée : aucun calcul
comptable ici. Les colonnes absentes d'une ancienne archive ne sont pas inventées.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from math import ceil
import re

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from services.etic_service import CATALOGUE_ETIC
from services.liasse_presentation import NOTE_REPERES
from services.logo_export_service import ajouter_logo_xlsx

ENTETE = PatternFill("solid", fgColor="FEF2E8")
BANDE = PatternFill("solid", fgColor="F3F3F1")
FIN, MOYEN = Side(style="thin", color="BFBFBF"), Side(style="medium", color="595959")
MONTANT = "#,##0.00"

FEUILLES = {"POSTES_CPC": "Postes CPC", "IMMOBILISATIONS": "Immobilisations", "AMORTISSEMENTS": "Amortissements",
            "DOTATIONS": "Dotations", "PROVISIONS": "Provisions", "STOCKS": "Stocks", "LOCATIONS": "Locations", "INTERETS": "Interets emprunts", "PASSAGE": "Passage fiscal"}
# En-têtes regroupés, comme sur les imprimés habituels.
GROUPES = {"IMMOBILISATIONS": {"acquisition": "Augmentations", "production": "Augmentations", "virement_plus": "Augmentations",
                              "cession": "Diminutions", "retrait": "Diminutions", "virement_moins": "Diminutions"},
           "PROVISIONS": {"dot_exploitation": "Dotations", "dot_financier": "Dotations", "dot_non_courant": "Dotations",
                          "rep_exploitation": "Reprises", "rep_financier": "Reprises", "rep_non_courant": "Reprises"},
           "DOTATIONS": {"prix": "Valeur à amortir", "reevaluee": "Valeur à amortir", "taux": "Amortissements déduits du bénéfice brut",
                         "duree": "Amortissements déduits du bénéfice brut", "dotation": "Amortissements déduits du bénéfice brut"},
           "LOCATIONS": {k: "Propriétaire" for k in ("proprietaire", "adresse", "identifiant_fiscal", "piece_identite")},
           "INTERETS": {"ant_principal": "Remboursements antérieurs", "ant_interets": "Remboursements antérieurs",
                        "ex_principal": "Remboursements de l'exercice", "ex_interets": "Remboursements de l'exercice"},
           "STOCKS": {"final_brut": "Stock final", "final_prov": "Stock final", "final_net": "Stock final",
                      "initial_brut": "Stock initial", "initial_prov": "Stock initial", "initial_net": "Stock initial"}}
COURTS = {"proprietaire": "Nom ou raison sociale", "adresse": "Adresse", "identifiant_fiscal": "IF", "ant_principal": "Principal", "ant_interets": "Intérêts",
          "ex_principal": "Principal", "ex_interets": "Intérêts", "reevaluee": "Valeur comptable après réévaluation", "dotation": "Normaux ou accélérés de l'exercice",
          "final_brut": "Montant brut", "final_prov": "Provision pour dépréciation", "final_net": "Montant net",
          "initial_brut": "Montant brut", "initial_prov": "Provision pour dépréciation", "initial_net": "Montant net",
          "virement_plus": "Virement", "virement_moins": "Virement", "dot_exploitation": "Exploitation", "dot_financier": "Financières",
          "dot_non_courant": "Non courantes", "rep_exploitation": "Exploitation", "rep_financier": "Financières", "rep_non_courant": "Non courantes"}
LABELS = {
    "compte": "Compte", "intitule": "Intitulé", "montant": "Montant", "debut": "Début exercice", "augmentations": "Augmentations",
    "diminutions": "Diminutions", "fin_module": "Fin — suivi", "solde_comptable_fin": "Fin — comptabilité", "ecart": "Écart",
    "cumul_debut": "Cumul début", "dotations": "Dotations", "amort_sorties": "Amort. sur sorties", "cumul_fin": "Cumul fin", "date": "Date",
    "designation": "Désignation", "type": "Type", "valeur_entree": "Valeur d'entrée", "vna": "VNA", "prix_cession": "Prix de cession",
    "plus_moins_value": "+ / - value", "reprises_utilisations": "Reprises / utilisations", "fin": "Fin exercice", "nature": "Nature",
    "rubrique": "Rubrique", "solde_debut": "Solde début", "operations": "Opérations comptables", "declarations": "Déclarations TVA",
    "solde_fin": "Solde fin", "exercice": "Exercice", "situation_nette": "Situation nette", "chiffre_affaires_ht": "CA HT",
    "resultat_avant_impots": "Résultat avant impôts", "impots_resultats": "Impôts sur résultats", "resultat_net": "Résultat net",
    "salaires_bruts": "Salaires bruts", "effectif_indicatif": "Effectif indicatif",
}
SAISIE = {s["code"]: {c["cle"]: c["label"] for c in s.get("colonnes_saisie", [])} for s in CATALOGUE_ETIC}
MODES = {"auto": "Automatique", "assiste": "À confirmer", "manuel": "À renseigner"}
VENTILATION = ("compte", "intitule", "total", "plus_un_an", "moins_un_an", "echues", "devises", "etat_organismes_publics", "entreprises_liees", "effets")


def _nombre(v):
    return isinstance(v, (int, float, Decimal)) and not isinstance(v, bool)


class _Feuille:
    def __init__(self, wb, nom, titre, data, largeurs, sommaire):
        nom = re.sub(r"[\\/*?:\[\]]", "-", nom)[:31]
        self.ws = ws = wb.create_sheet(nom)
        self.n, self.ligne = len(largeurs), 1
        for i, l in enumerate(largeurs, 1): ws.column_dimensions[get_column_letter(i)].width = l
        ws.sheet_view.showGridLines = False
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.orientation = "landscape" if sum(largeurs) > 150 else "portrait"
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_options.horizontalCentered = True
        ws.page_margins.left = ws.page_margins.right = 0.4; ws.page_margins.top, ws.page_margins.bottom = 0.5, 0.8
        ws.oddFooter.left.text, ws.oddFooter.right.text = "HisabPro", "&A — page &P / &N"
        s, e = data.get("societe") or {}, data.get("exercice_comptable") or {}
        self._bandeau(titre, Font(bold=True, size=14), 26)
        identite = [str(s.get("raison_sociale") or "")] + [f"{k} : {s[c]}" for k, c in (("IF", "identifiant_fiscal"), ("ICE", "ice")) if s.get(c)]
        self._bandeau("  —  ".join(x for x in identite if x), Font(bold=True), 16)
        periode = f" du {_date(e['date_debut'])} au {_date(e['date_fin'])}" if e.get("date_debut") and e.get("date_fin") else ""
        self._bandeau(f"Exercice {data.get('exercice')}{periode}" + ("" if data.get("archive") else "  —  Provisoire"), Font(italic=True), 16)
        self.ligne += 1
        if sommaire is not None: sommaire.append((ws.title, titre))

    def _ecrire(self, col, v, gras=False, retrait=0, centre=False, fmt=None):
        c = self.ws.cell(self.ligne, col)
        if v is None or v == "": return c
        if _nombre(v):
            c.value, c.number_format = float(v) if isinstance(v, Decimal) else v, fmt or MONTANT
            c.alignment = Alignment(vertical="center")
        else:
            c.value = ILLEGAL_CHARACTERS_RE.sub("", _date(v) if isinstance(v, (date, datetime)) else str(v))
            c.data_type = "s"        # un nom qui commence par « = » n'est jamais une formule
            c.alignment = Alignment(horizontal="center" if centre else "left", vertical="center", wrap_text=True, indent=retrait)
        c.font = Font(bold=gras)
        return c

    def _bandeau(self, texte, police, hauteur):
        c = self._ecrire(1, texte, centre=True); c.font = police
        if self.n > 1: self.ws.merge_cells(start_row=self.ligne, start_column=1, end_row=self.ligne, end_column=self.n)
        self.ws.row_dimensions[self.ligne].height = hauteur; self.ligne += 1

    def _hauteur(self, textes):
        """Hauteur utile : Excel ne l'ajuste pas seul pour les cellules fusionnées."""
        lignes = max((sum(max(1, ceil(len(p) / l)) for p in str(t).split("\n")) for t, l in textes if t), default=1)
        if lignes > 1: self.ws.row_dimensions[self.ligne].height = min(400, 15 * lignes)

    def largeur(self, i):
        return self.ws.column_dimensions[get_column_letter(i)].width

    def entetes(self, labels, groupes=None, figer=True):
        debut = self.ligne; ws = self.ws
        if groupes and any(groupes):
            for i, (label, groupe) in enumerate(zip(labels, groupes), 1):
                self._ecrire(i, groupe or label, gras=True, centre=True)
                self.ligne += 1; self._ecrire(i, label if groupe else None, gras=True, centre=True); self.ligne -= 1
            i = 1
            while i <= len(labels):
                j = i
                while groupes[i - 1] and j < len(labels) and groupes[j] == groupes[i - 1]: j += 1
                for k in range(i + 1, j + 1): ws.cell(debut, k).value = None
                if not groupes[i - 1]: ws.merge_cells(start_row=debut, start_column=i, end_row=debut + 1, end_column=i)
                elif j > i: ws.merge_cells(start_row=debut, start_column=i, end_row=debut, end_column=j)
                i = j + 1
            self.ligne += 1
        else:
            for i, label in enumerate(labels, 1): self._ecrire(i, label, gras=True, centre=True)
        self._hauteur([(l, self.largeur(i)) for i, l in enumerate(labels, 1)])
        for r in range(debut, self.ligne + 1):
            for i in range(1, len(labels) + 1):
                c = ws.cell(r, i); c.fill = ENTETE; c.border = Border(left=MOYEN, right=MOYEN, top=MOYEN, bottom=MOYEN)
        if figer:
            ws.freeze_panes = ws.cell(self.ligne + 1, 1); ws.print_title_rows = f"{debut}:{self.ligne}"
        self.ligne += 1

    def rangee(self, valeurs, type_="ligne", retrait_col=None, fmts=None):
        fort = type_ not in ("ligne", "detail")
        for i, v in enumerate(valeurs, 1):
            c = self._ecrire(i, v, gras=fort, retrait=1 if retrait_col == i and not fort else 0, fmt=(fmts or {}).get(i))
            c.border = Border(left=FIN, right=FIN, top=MOYEN if type_ == "total" else FIN, bottom=MOYEN if type_ == "total" else FIN)
            if fort: c.fill = BANDE
        self._hauteur([(v, self.largeur(i)) for i, v in enumerate(valeurs, 1) if isinstance(v, str)])
        self.ligne += 1

    def paire(self, label, valeur, gras=False):
        """Un intitulé, puis une valeur qui occupe le reste de la largeur."""
        self._ecrire(1, label, gras=True); c = self._ecrire(2, valeur, gras=gras, fmt="0")
        if _nombre(valeur): c.alignment = Alignment(horizontal="left")
        if self.n > 2: self.ws.merge_cells(start_row=self.ligne, start_column=2, end_row=self.ligne, end_column=self.n)
        self._hauteur([(label, self.largeur(1)), (valeur, sum(self.largeur(i) for i in range(2, self.n + 1)))])
        self.ligne += 1

    def note(self, texte):
        c = self._ecrire(1, texte); c.font = Font(italic=True, size=9)
        if self.n > 1: self.ws.merge_cells(start_row=self.ligne, start_column=1, end_row=self.ligne, end_column=self.n)
        self._hauteur([(texte, sum(self.largeur(i) for i in range(1, self.n + 1)))]); self.ligne += 1

    def saut(self): self.ligne += 1


def _date(v):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(v))
    return f"{m[3]}/{m[2]}/{m[1]}" if m else str(v)


def _lignes_bilan(bilan, cote):
    cles = ("brut", "amort_prov", "net", "net_n1") if cote == "actif" else ("montant", "n1")
    detail = (bilan.get("detail") or {}).get(cote)
    if detail:
        return [(r.get("type"), [r.get("numero") or "", r.get("label"), *((r.get("valeurs") or []) + [None] * 4)[:len(cles)]]) for r in detail]
    # Archives anciennes : leurs seules rubriques figées.
    sections = ((("immobilise", "ACTIF IMMOBILISÉ"), ("circulant", "ACTIF CIRCULANT"), ("tresorerie", "TRÉSORERIE-ACTIF")) if cote == "actif" else
                (("capitaux_propres", "CAPITAUX PROPRES"), ("financement_permanent", "FINANCEMENT PERMANENT"), ("passif_circulant", "PASSIF CIRCULANT"), ("tresorerie", "TRÉSORERIE-PASSIF")))
    out = []
    for cle, libelle in sections:
        out.append(("titre", ["", libelle] + [None] * len(cles)))
        out += [("ligne", [r.get("code"), r.get("libelle"), *(r.get(k) for k in cles)]) for r in (bilan.get(cote) or {}).get(cle) or []]
    return out


def _etic(wb, data, sommaire):
    sections = (data.get("etic") or {}).get("sections") or []
    f = _Feuille(wb, "ETIC", "ETIC — État des Informations Complémentaires", data, [12, 62, 16, 16], sommaire)
    f.entetes(["Tableau", "Section", "Mode", "État"])
    for s in sections:
        f.rangee([s.get("code"), s.get("titre"), MODES.get(s.get("mode"), s.get("mode")), "Complet" if s.get("complete") else "À compléter"])
    for s in sections:
        code = str(s.get("code") or "")
        auto, contenu = s.get("automatique") or {}, s.get("contenu") or {}
        cols, lignes = auto.get("colonnes") or [], auto.get("lignes") or []
        saisies = contenu.get("lignes") if isinstance(contenu.get("lignes"), list) else []
        saisies = [l for l in saisies if isinstance(l, dict)]
        cles = list(dict.fromkeys([k for k in SAISIE.get(code, {}) if any(k in l for l in saisies)] + [k for l in saisies for k in l]))
        ventile = code in ("B6", "B7")
        n = max(len(cols), len(cles), 10 if ventile else 0, 4)
        larges = {"intitule", "designation", "rubrique", "nature", "indication", "justification", "influence", "observation", "objet", "associe", "identifiant", "bien"}
        largeurs = [max(22 if i == 0 else 16, *(34 if len(k) > i and k[i] in larges else 0 for k in (cols, cles, VENTILATION if ventile else ()))) for i in range(n)]
        f = _Feuille(wb, f"ETIC {code}", f"{code} — {s.get('titre') or ''}", data, largeurs, sommaire)
        f.paire("État", "Complet" if s.get("complete") else "À compléter", gras=True); f.saut()
        if cols and lignes:
            f.entetes([LABELS.get(c, c) for c in cols], figer=not ventile)
            fmts = {i: "0" for i, c in enumerate(cols, 1) if c in ("exercice", "effectif_indicatif")}
            for l in lignes: f.rangee([l.get(c) for c in cols], fmts=fmts)
            f.saut()
        if auto.get("avertissement"): f.paire("Contrôle", auto["avertissement"])
        if ventile:
            f.saut(); f.note("Ventilation par échéance et analyses complémentaires")
            f.entetes(["Compte", "Intitulé", "Total", "+ 1 an", "- 1 an", "Échues non recouvrées" if code == "B6" else "Échues non payées",
                       "Devises", "État / organismes publics", "Entreprises liées", "Effets"], figer=False)
            for v in s.get("ventilation") or []:
                f.rangee([v.get(k) if v.get(k) is not None else "À compléter" for k in VENTILATION])
            for e in s.get("erreurs_ventilation") or []: f.paire("Contrôle de ventilation", e)
            _rapprochements(f, lignes)
        if contenu.get("neant"): f.paire("Complément", "Néant pour l’exercice")
        if contenu.get("texte"): f.paire("Texte", contenu["texte"])
        if contenu.get("notes"): f.paire("Notes", contenu["notes"])
        if cles:
            f.saut(); f.entetes([SAISIE.get(code, {}).get(k) or LABELS.get(k, k) for k in cles], figer=False)
            for l in saisies: f.rangee([str(l[k]) if isinstance(l.get(k), (list, dict, bool)) else l.get(k) for k in cles])
        if not (lignes or contenu.get("neant") or contenu.get("texte") or contenu.get("notes") or cles):
            f.note("Aucune donnée pour cette section.")


def _rapprochements(f, lignes):
    def anomalies(compte, liste):
        for a in liste or []:
            f.rangee(["Source à vérifier", compte, a.get("numero") or a.get("facture_id"), a.get("reste_du"), " ".join(a.get("motifs") or [])])
    for l in lignes:
        if l.get("echeance_auto_total") is not None:
            f.rangee(["Rapprochement", l.get("compte"), "Solde comptable", l.get("montant"), "Source factures", l["echeance_auto_total"],
                      "Écart", l.get("echeance_auto_ecart"), "Source non qualifiée", l.get("echeance_auto_non_qualifie") or 0])
        anomalies(l.get("compte"), l.get("echeance_auto_anomalies_sources"))
        for s in l.get("echeance_auto_sources_hors_solde") or []:
            f.rangee(["Compte source absent des soldes", s.get("compte"), s.get("total_source"), "À vérifier sans reclassification automatique"])
            anomalies(s.get("compte"), s.get("anomalies_sources"))


def _synthese(wb, data, sommaire):
    f = _Feuille(wb, "Synthese", "Liasse fiscale — modèle normal", data, [44, 22, 70], None)
    s, e, a = data.get("societe") or {}, data.get("exercice_comptable") or {}, data.get("archive")
    for label, v in (("Raison sociale", s.get("raison_sociale")), ("IF", s.get("identifiant_fiscal")), ("ICE", s.get("ice")), ("RC", s.get("rc")),
                     ("Période", f"{_date(e.get('date_debut') or '')} au {_date(e.get('date_fin') or '')}"), ("Statut", data.get("statut")), ("Repérage des tableaux", NOTE_REPERES),
                     *((("Version archive", a.get("version")), ("Empreinte SHA-256", a.get("empreinte_sha256"))) if a else ())):
        f.paire(label, v)
    f.saut(); f.entetes(["Contrôle", "État", "Détail"], figer=False)
    for c in (data.get("controles") or {}).get("items") or []:
        f.rangee([c.get("libelle"), "OK" if c.get("ok") else "BLOQUANT" if c.get("bloquant") else "ALERTE", c.get("details")])
    f.saut(); f.entetes(["Tableau", "Onglet"], figer=False)
    for nom, titre in sommaire:
        lien = f.ligne; f.rangee([titre, nom])
        c = f.ws.cell(lien, 2); c.hyperlink = f"#'{nom}'!A1"; c.font = Font(color="0563C1", underline="single")
    wb.move_sheet(f.ws, -(len(wb.sheetnames) - 1))


def generer_liasse_xlsx(data) -> bytes:
    wb = Workbook(); wb.remove(wb.active); sommaire = []
    etats = data.get("etats") or {}; bilan = etats.get("bilan") or {}

    def simple(nom, titre, largeurs, labels, lignes, groupes=None, notes=()):
        f = _Feuille(wb, nom, titre, data, largeurs, sommaire); f.entetes(labels, groupes)
        for type_, valeurs in lignes: f.rangee(valeurs, type_ or "ligne", retrait_col=2 if type_ == "detail" else None)
        if notes:
            f.saut()
            for n in notes: f.note(n)
        return f

    note_bilan = ["Sous-postes pour mémoire : non additionnés aux rubriques."] if bilan.get("detail") else []
    simple("Bilan Actif", "Bilan — Actif", [9, 54, 18, 18, 18, 18], ["Réf.", "Libellé", "Brut", "Amort. et prov.", "Net", "Net"],
           _lignes_bilan(bilan, "actif"), [None, None, "Exercice", "Exercice", "Exercice", "Exercice précédent"], note_bilan)
    simple("Bilan Passif", "Bilan — Passif", [9, 62, 20, 20], ["Réf.", "Libellé", "Exercice", "Exercice précédent"], _lignes_bilan(bilan, "passif"), None, note_bilan)

    cpc = etats.get("cpc") or {}; lignes = cpc.get("lignes") or []
    if any("propre" in r for r in lignes):
        simple("CPC", "Compte de produits et charges", [9, 54, 19, 19, 19, 19],
               ["Réf.", "Libellé", "Propres à l'exercice", "Exercices précédents", "Totaux de l'exercice", "Totaux de l'exercice précédent"],
               [(r.get("type"), [r.get("code"), r.get("libelle"), *(r.get(k) for k in ("propre", "anterieur", "montant", "n1"))]) for r in lignes],
               [None, None, "Opérations", "Opérations", None, None], cpc.get("notes") or [])
    else:  # archives finalisées avant le lot 995
        simple("CPC", "Compte de produits et charges", [9, 62, 20, 20], ["Réf.", "Libellé", "Exercice", "Exercice précédent"],
               [(r.get("type"), [r.get("code"), r.get("libelle"), r.get("montant"), r.get("n1")]) for r in lignes], None, cpc.get("notes") or [])

    for t in etats.get("tableaux") or []:
        cols = t["colonnes"]; groupes = GROUPES.get(t["code"], {}); nums = sum(bool(c.get("num")) for c in cols)
        f = _Feuille(wb, FEUILLES.get(t["code"], t["code"]), t["titre"], data,
                     [c["poids"] for c in cols] if cols[0].get("poids") else [17 if c.get("num") else 56 if c["cle"] == "libelle" else 9 for c in cols] if nums > 1 else [80, 22], sommaire)
        f.entetes([COURTS.get(c["cle"], c["label"]) if groupes.get(c["cle"]) else c["label"] for c in cols], [groupes.get(c["cle"]) for c in cols])
        libelle = next(i for i, c in enumerate(cols, 1) if c["cle"] == "libelle")
        for r in t["lignes"]: f.rangee([r.get(c["cle"]) for c in cols], r.get("type") or "ligne", retrait_col=libelle)
        if t.get("notes"):
            f.saut()
            for n in t["notes"]: f.note(n)

    simple("Detail CPC", "Détail du CPC par compte", [12, 56, 16, 20], ["Compte", "Intitulé", "Nature", "Montant"],
           [("ligne", [r.get("compte"), r.get("intitule"), r.get("nature"), r.get("montant")]) for r in etats.get("detail_cpc") or []])

    fiscal = data.get("fiscal") or {}; liq = (fiscal.get("situation") or {}).get("liquidation") or {}
    f = simple("Fiscal", "Résultat fiscal et impôt", [70, 22], ["Passage du résultat comptable au résultat fiscal", "Montant"],
               [("ligne", [r.get("rubrique"), r.get("montant")]) for r in fiscal.get("passage_resultat_fiscal") or []])
    f.saut(); f.entetes(["Impôt", "Montant"], figer=False)
    for label, cle in (("IS théorique", "is_theorique"), ("CM exigible", "cm_exigible"), ("Impôt dû avant acomptes", "impot_du_avant_acomptes"),
                       ("Solde à payer", "solde_a_payer"), ("Excédent total", "excedent_total")):
        f.rangee([label, liq.get(cle) or 0])

    esg = etats.get("esg") or {}; detail = esg.get("detail") or {}
    simple("ESG", "État des soldes de gestion", [9, 62, 20, 20], ["Réf.", "Libellé", "Exercice", "Exercice précédent"],
           [(r.get("type"), [r.get("code"), r.get("libelle"), r.get("montant"), r.get("n1")]) for r in detail.get("lignes") or esg.get("lignes") or []], None, detail.get("notes") or [])

    tf = etats.get("tableau_financement") or {}
    f = _Feuille(wb, "Financement", "Tableau de financement", data, [58, 20, 20, 20, 20], sommaire)
    if tf.get("applicable", True) is False:
        f.paire("Non applicable", tf.get("motif_non_applicable") or "Comparatif N-1 indisponible.")
    else:
        f.entetes(["Masse", "Exercice", "Exercice précédent", "Emplois", "Ressources"])
        for r in tf.get("synthese") or []: f.rangee([r.get("libelle"), r.get("n"), r.get("n1"), r.get("emploi"), r.get("ressource")])
        for titre, cle in (("Ressources", "ressources"), ("Emplois", "emplois")):
            f.saut(); f.entetes([titre, "Montant"], figer=False)
            for r in tf.get(cle) or []: f.rangee([r.get("libelle"), r.get("montant")])

    _etic(wb, data, sommaire)
    _synthese(wb, data, sommaire)
    wb.active = 0
    for ws in wb: ws.sheet_view.tabSelected = ws is wb.worksheets[0]
    ajouter_logo_xlsx(wb, data.get("societe") or {})
    sortie = BytesIO(); wb.save(sortie)
    return sortie.getvalue()
