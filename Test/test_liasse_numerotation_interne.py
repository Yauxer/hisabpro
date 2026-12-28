"""Repères de la liasse : codes ETIC d'origine, aucun numéro « T » confondable avec la DGI (lot 985)."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import re

import pytest
from pypdf import PdfReader
from services.etic_service import CATALOGUE_ETIC
from services.liasse_presentation import NOTE_REPERES
from services.liasse_pdf import generer_liasse_pdf
from services.liasse_service import empreinte_liasse
from liasse_excel_support import ouvrir, rangees
from test_patch09_3_liasse_fiscale import _dummy_liasse

ROOT = Path(__file__).resolve().parents[1]


def test_catalogue_complet_et_aucun_numero_t():
    codes = [s['code'] for s in CATALOGUE_ETIC]
    assert len(codes) == 23
    assert NOTE_REPERES in (ROOT / 'src/utils/liassePresentation.js').read_text(encoding='utf-8')  # même note écran / PDF
    page = (ROOT / 'src/pages/LiasseFiscale.jsx').read_text(encoding='utf-8')
    assert not re.search(r'\bT([1-9]|1[0-9]|2[0-5])\b', page)


def test_pdf_ancien_snapshot_sections_desordonnees_conserve_empreinte():
    data = _dummy_liasse()
    data['etic']['sections'] = [dict(s, contenu={'texte': 'Justificatif conservé'}) for s in reversed(CATALOGUE_ETIC)]
    data['etic']['sections'].append({'code': 'ancien-code', 'titre': 'Ancien <libellé> & texte', 'contenu': {}})
    before = deepcopy(data)
    empreinte = empreinte_liasse(data)
    texte = ' '.join(page.extract_text() or '' for page in PdfReader(BytesIO(generer_liasse_pdf(data))).pages)
    for code in (s['code'] for s in CATALOGUE_ETIC):
        assert f'{code} - ETIC' in texte
    assert 'Bilan - Actif' in texte and 'Compte de Produits et Charges' in texte
    assert not re.search(r'\bT([1-9]|1[0-9]|2[0-5]) (-|/)', texte)
    assert 'ancien-code - ETIC - Ancien <libellé> & texte' in texte
    assert 'Ce ne sont pas les numéros de tableaux de la DGI' in texte
    assert data == before and empreinte_liasse(data) == empreinte


@pytest.mark.parametrize("avec_logo", [False, True])
def test_excel_reel_toutes_sections_archives_et_inconnus(avec_logo):
    from test_logo_societe import image_data
    codes = [s['code'] for s in CATALOGUE_ETIC][::-1] + ['ancien-code']
    data = {'societe': {'raison_sociale': 'Société fictive', 'logo_url': image_data() if avec_logo else None}, 'exercice': 2026,
            'statut': 'finalisee', 'archive': {'version': 1, 'empreinte_sha256': 'ancienne-empreinte'},
            'etic': {'sections': [{'code': c, 'titre': 'Tableau conservé', 'contenu': {'texte': 'Justificatif'}} for c in codes]},
            'etats': {'cpc': {'lignes': [{'code': 'XV', 'libelle': 'Résultat', 'montant': -3000, 'n1': 0}]}}}
    before = deepcopy(data)
    w = ouvrir(data)
    assert data == before
    assert (w.sheetnames[0] == 'Logo société') is avec_logo
    assert not avec_logo or len(w['Logo société']._images) == 1
    assert {'Bilan Actif', 'Bilan Passif'} <= set(w.sheetnames)
    assert ['XV', 'Résultat', -3000, 0] in rangees(w, 'CPC')
    assert {r[0] for r in rangees(w, 'ETIC')} >= set(codes)
    for code in codes:
        assert ['Texte', 'Justificatif'] in [r[:2] for r in rangees(w, f'ETIC {code}')]
    synthese = [r[:2] for r in rangees(w, 'Synthese')]
    assert ['Empreinte SHA-256', 'ancienne-empreinte'] in synthese and ['Repérage des tableaux', NOTE_REPERES] in synthese
