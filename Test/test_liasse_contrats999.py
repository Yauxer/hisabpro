"""999 — locations et emprunts hors banque : saisie, tableaux, contrôles et exports. Données fictives, totaux calculés à la main."""
from datetime import date
from io import BytesIO
import re

import pytest
from pypdf import PdfReader
from liasse_excel_support import ouvrir
from services import liasse_contrats_service as c
from services.liasse_pdf import generer_liasse_pdf
from test_liasse_excel997 import dossier, soldes
from test_liasse_tableaux996 import ligne

FIN = date(2026, 12, 31)
BAIL = {'nature': 'Local fictif', 'lieu': 'Ville fictive', 'proprietaire': 'Bailleur fictif', 'adresse': '1 rue fictive', 'identifiant_fiscal': '00000001', 'piece_identite': '',
        'date_acte': '2024-02-01', 'montant_annuel': '12000', 'loyer_exercice': '12 000,00', 'contrat': 'ordinaire', 'periode': ''}
PRET = {'categorie': 'associe', 'nom': 'Associé fictif', 'adresse': '2 rue fictive', 'identifiant_fiscal': None, 'piece_identite': 'ZZ000', 'montant': '100000', 'date_pret': '2025-01-01', 'duree_mois': '36',
        'taux': '2.50', 'charge_globale': '5000', 'ant_principal': '20000', 'ant_interets': '2500', 'ex_principal': '30000', 'ex_interets': '2000', 'observations': None}


def valide(code, *lignes): return c.valider(code, {'neant': False, 'lignes': list(lignes)}, FIN)


def test_999_locations():
    s = valide('LOCATIONS', BAIL, {**BAIL, 'nature': 'Photocopieur', 'contrat': 'leasing', 'periode': '2e', 'montant_annuel': '3000.5', 'loyer_exercice': '1500'})
    t = c.tableau('LOCATIONS', s); l = ligne(t, 'Local fictif')
    assert (l['date_acte'], l['montant_annuel'], l['contrat'], l['piece_identite']) == ('01/02/2024', 12000, 'Bail ordinaire', None)
    assert ligne(t, 'Photocopieur')['contrat'] == 'Leasing (2e période)'
    assert (t['lignes'][-1]['montant_annuel'], t['lignes'][-1]['loyer_exercice']) == (15000.5, 13500) and len(t['notes']) == 1


def test_999_interets_par_categorie_et_total_inconnu():
    s = valide('INTERETS', PRET, {**PRET, 'categorie': 'tiers', 'nom': 'Tiers fictif', 'montant': '60000', 'ex_interets': ''})
    t = c.tableau('INTERETS', s)
    assert [l['libelle'] for l in t['lignes']] == ['A. Associés', 'Associé fictif', 'Total associés', 'B. Tiers', 'Tiers fictif', 'Total tiers', 'Total général']
    assert ligne(t, 'Associé fictif')['taux'] == '2,5\u00a0%' and ligne(t, 'Total associés')['ex_interets'] == 2000
    g = t['lignes'][-1]; assert (g['montant'], g['ant_principal'], g['ex_principal'], g['ex_interets']) == (160000, 40000, 60000, None)      # inconnu, jamais zéro
    assert 'à compléter' in t['notes'][-1]
    seul = c.tableau('INTERETS', valide('INTERETS', PRET)); assert seul['lignes'][4]['libelle'] == 'Néant' and seul['lignes'][-1]['montant'] == 100000


def test_999_vide_et_neant():
    assert c.tableau('LOCATIONS', None)['lignes'] == [{'type': 'ligne', 'libelle': 'À compléter'}]
    assert c.tableau('INTERETS', c.valider('INTERETS', {'neant': True, 'lignes': []}, FIN))['lignes'] == [{'type': 'ligne', 'libelle': 'Néant'}]


@pytest.mark.parametrize('code, change, message', [
    ('LOCATIONS', {'nature': ' '}, 'Location 1 : « Nature du bien loué » est obligatoire'), ('LOCATIONS', {'contrat': 'autre'}, 'choix inconnu'),
    ('LOCATIONS', {'date_acte': '2026-02-30'}, 'date invalide'), ('LOCATIONS', {'date_acte': '20260201'}, 'date invalide'), ('LOCATIONS', {'date_acte': '2027-01-01'}, "après la fin de l'exercice"),
    ('LOCATIONS', {'montant_annuel': '-1'}, 'montant positif'), ('LOCATIONS', {'montant_annuel': '1.234'}, 'deux décimales'), ('LOCATIONS', {'montant_annuel': 'NaN'}, 'montant positif'),
    ('LOCATIONS', {'montant_annuel': 'abc'}, 'nombre invalide'), ('LOCATIONS', {'montant_annuel': '1e30'}, 'montant positif'), ('LOCATIONS', {'lieu': 'x' * 201}, '200 caractères'),
    ('INTERETS', {'taux': '101'}, 'taux entre 0 et 100'), ('INTERETS', {'duree_mois': '0'}, 'mois entre 1'), ('INTERETS', {'duree_mois': '1.5'}, 'mois entre 1'),
    ('INTERETS', {'montant': ''}, 'obligatoire'), ('INTERETS', {'ex_principal': '80000.01'}, 'dépasse le montant du prêt')])
def test_999_saisies_refusees(code, change, message):
    with pytest.raises(ValueError, match=re.escape(message)): valide(code, {**(BAIL if code == 'LOCATIONS' else PRET), **change})


def test_999_neant_avec_lignes_et_trop_de_lignes():
    with pytest.raises(ValueError, match='Néant'): c.valider('LOCATIONS', {'neant': True, 'lignes': [BAIL]}, FIN)
    with pytest.raises(ValueError, match='200 lignes'): valide('LOCATIONS', *[BAIL] * 201)
    assert valide('INTERETS', {**PRET, 'ex_principal': '80000'})['lignes'][0]['ex_principal'] == '80000.00'


def test_999_reprise_de_l_exercice_precedent():
    p = c.reprendre('INTERETS', valide('INTERETS', PRET, {**PRET, 'ant_interets': None}))
    assert (p[0]['ant_principal'], p[0]['ant_interets'], p[0]['ex_principal'], p[0]['ex_interets'], p[0]['montant']) == ('50000.00', '4500.00', None, None, '100000.00')
    assert p[1]['ant_interets'] is None
    l = c.reprendre('LOCATIONS', valide('LOCATIONS', BAIL))[0]; assert l['loyer_exercice'] is None and l['montant_annuel'] == '12000.00'
    assert c.reprendre('LOCATIONS', {}) == []


def test_999_controles_en_alerte():
    lire = lambda saisies, s: {x[0]: x for x in c.controles(saisies, s)}
    bon = {'LOCATIONS': valide('LOCATIONS', BAIL), 'INTERETS': valide('INTERETS', PRET)}
    s = soldes(c61312=12000, c61317=50, c4463=-1000, c63114=30)
    x = lire(bon, s); assert all(i[2] and i[4] is False for i in x.values()), x
    x = lire({}, s); assert '6131 portent 12000.00' in x['TABLEAU_LOCATIONS'][3] and '4463) : 1000.00' in x['TABLEAU_INTERETS'][3] and not any(i[2] or i[4] for i in x.values())
    neant = {k: {'neant': True, 'lignes': []} for k in c.SAISIES}
    assert 'indique « Néant »' in lire(neant, s)['TABLEAU_LOCATIONS'][3] and 'est exact' in lire(neant, s)['TABLEAU_INTERETS'][3]
    assert all(i[2] for i in lire(neant, {}).values()) and not any(i[2] for i in lire({}, {}).values())
    assert 'Loyers saisis 12000.00 / comptes 6131 15000.00' in lire(bon, soldes(c61318=15000))['TABLEAU_LOCATIONS'][3]
    flou = {'LOCATIONS': valide('LOCATIONS', {**BAIL, 'contrat': 'leasing', 'identifiant_fiscal': '', 'loyer_exercice': ''}), 'INTERETS': bon['INTERETS']}
    d = lire(flou, s)['TABLEAU_LOCATIONS'][3]; assert all(k in d for k in ('Location 1', 'Loyer compris', 'Identifiant fiscal ou CNI', 'Période du leasing'))


def test_999_pdf_et_excel():
    d = dossier()
    d['etats']['tableaux'] = d['etats']['tableaux'] + [c.tableau('LOCATIONS', valide('LOCATIONS', {**BAIL, 'nature': '=1+1'})), c.tableau('INTERETS', valide('INTERETS', PRET))]
    w = ouvrir(d); x = w['Interets emprunts']
    assert [v.value for v in x[5]][9:13] == ['Remboursements antérieurs', None, "Remboursements de l'exercice", None] and [v.value for v in x[6]][9:13] == ['Principal', 'Intérêts'] * 2
    assert next(r for r in x.values if r[0] == 'Total général')[9:13] == (20000, 2500, 30000, 2000)
    assert [v.value for v in w['Locations'][5]][2] == 'Propriétaire' and any(k.value == '=1+1' and k.data_type == 's' for r in w['Locations'].iter_rows() for k in r)
    texte = re.sub(r'\s+', ' ', ' '.join(p.extract_text() or '' for p in PdfReader(BytesIO(generer_liasse_pdf(d))).pages))
    assert all(k in texte for k in ('locations et baux autres', 'Associé fictif', 'Total général'))
