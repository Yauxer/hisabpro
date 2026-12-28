from io import BytesIO
from pathlib import Path
import pytest
from pypdf import PdfReader
from liasse_excel_support import ouvrir, rangees
from test_patch09_3_liasse_fiscale import _dummy_liasse
from services.liasse_pdf import generer_liasse_pdf

ROOT = Path(__file__).resolve().parents[1]


def section(code="B6"):
    return {"code": code, "titre": "État", "mode": "assiste", "complete": False,
            "automatique": {"colonnes": ["compte", "montant"], "lignes": [
                {"compte": "3421", "montant": 120, "echeance_auto_total": 120,
                 "echeance_auto_ecart": 0, "echeance_auto_non_qualifie": 40,
                 "echeance_auto_anomalies_sources": [{"facture_id": 1, "numero": "02",
                    "reste_du": 40, "motifs": ["Écriture <absente> & échéance inconnue."]}]}]},
            "ventilation": [{"compte": "3421", "intitule": "Clients <test> & associés",
                "total": 120, "plus_un_an": 0, "moins_un_an": None, "echues": 80,
                "devises": 0, "etat_organismes_publics": 0, "entreprises_liees": 0, "effets": 0}],
            "erreurs_ventilation": ["Ventilation incomplète : 40 MAD à compléter."],
            "contenu": {"notes": "Pièce <02> & référence <002> à revoir."}}


@pytest.mark.parametrize("code", ["B6", "B7"])
def test_pdf_conserve_ventilation_et_diagnostics_avec_caracteres_speciaux(code):
    data = _dummy_liasse()
    data["etic"]["sections"] = [section(code)]
    reader = PdfReader(BytesIO(generer_liasse_pdf(data)))
    texte = " ".join("\n".join(page.extract_text() for page in reader.pages).split())
    assert "Échues non recouvrées" in texte if code == "B6" else "Échues non payées" in texte
    assert "Clients <test> & associés" in texte
    assert "source non qualifiée 40.00" in texte
    assert "Écriture <absente> & échéance inconnue." in texte
    assert "Ventilation incomplète" in texte
    assert "Pièce <02> & référence <002>" in texte


def test_export_excel_reel_preserve_zero_inconnus_et_diagnostics():
    s = {'code': 'B7', 'titre': 'Dettes', 'automatique': {'colonnes': ['compte', 'montant'], 'lignes': [
        {'compte': '4411', 'montant': 120, 'echeance_auto_total': 120, 'echeance_auto_ecart': 0, 'echeance_auto_non_qualifie': 40,
         'echeance_auto_anomalies_sources': [{'numero': '002', 'reste_du': 40, 'motifs': ['Écriture absente']}],
         'echeance_auto_sources_hors_solde': [{'compte': '44110001', 'total_source': 960, 'anomalies_sources': [{'numero': 'FA-016', 'motifs': ['Compte divergent']}]}]}]},
         'ventilation': [{'compte': '4411', 'intitule': 'Fournisseurs', 'total': 120, 'plus_un_an': 0, 'moins_un_an': None, 'echues': 80,
                          'devises': 0, 'etat_organismes_publics': 0, 'entreprises_liees': 0, 'effets': 0}], 'erreurs_ventilation': ['40 MAD à compléter']}
    rows = rangees(ouvrir({'exercice': 2026, 'statut': 'brouillon', 'etic': {'sections': [s]}}), 'ETIC B7')
    header = next(i for i, r in enumerate(rows) if r[0] == 'Compte' and r[5] == 'Échues non payées')
    assert rows[header + 1] == ['4411', 'Fournisseurs', 120, 0, 'À compléter', 80, 0, 0, 0, 0]
    assert any(r[0] == 'Source à vérifier' and r[2] == '002' for r in rows)
    assert any(r[0] == 'Source à vérifier' and r[2] == 'FA-016' for r in rows)
    assert any(r[0] == 'Rapprochement' and r[5] == 120 and r[9] == 40 for r in rows)
    assert any(r[:2] == ['Contrôle de ventilation', '40 MAD à compléter'] for r in rows)
    assert any(r[:3] == ['Compte source absent des soldes', '44110001', 960] for r in rows)

