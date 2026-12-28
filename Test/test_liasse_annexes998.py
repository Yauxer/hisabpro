"""998 — état de dotations aux amortissements et état détaillé des stocks. Cas fictifs calculés à la main."""
from datetime import date
from decimal import Decimal as D
from io import BytesIO
from types import SimpleNamespace
import re

import pytest
from pypdf import PdfReader
from liasse_excel_support import ouvrir
from services import liasse_service as liasse
from services.liasse_annexes_service import ecarts_dotations, etat_dotations, etat_stocks
from services.liasse_controles_service import controles_annexes
from services.liasse_pdf import generer_liasse_pdf
from services.liasse_tableaux_service import tableaux_immobilisations
from test_liasse_bilan985 import COMPTES
from test_liasse_excel997 import dossier, soldes
from test_liasse_tableaux996 import ecriture, ligne

DEBUT, FIN = date(2026, 1, 1), date(2026, 12, 31)


def immo(id_, nom, acquis, prix, duree=5, amort='28355', **plus):
    return SimpleNamespace(**{'id': id_, 'designation': nom, 'date_acquisition': acquis, 'date_mise_en_service': acquis, 'prix_acquisition_ht': D(prix),
        'taux_tva': D(20), 'tva_recuperable_pct': D(100), 'valeur_brute': D(prix), 'valeur_residuelle': D(0), 'amortissable': True, 'duree_amort': duree,
        'methode': 'lineaire', 'taux_degressif': None, 'compte_amort': amort, 'date_sortie': None, 'type_sortie': None, **plus})


REGISTRE = [
    immo(1, 'Ordinateur ancien', date(2024, 1, 1), 1000),                                      # 400 antérieurs, 200, 600
    immo(2, 'Ordinateur acheté', date(2026, 7, 1), 2000),                                      # 6 mois : 200
    immo(3, 'Ordinateur cédé', date(2025, 1, 1), 5000, date_sortie=date(2026, 6, 30), type_sortie='cession'),   # 1 000 puis 500
    immo(4, 'Camion', date(2025, 1, 1), 10000, 4, '2834'),                                     # 25 % : 2 500 puis 2 500
    immo(5, 'Terrain', date(2025, 1, 1), 9000, None, '2831', amortissable=False),
    immo(6, 'Sorti avant', date(2020, 1, 1), 700, date_sortie=date(2025, 6, 30), type_sortie='rebut'),
    immo(7, 'Acheté après', date(2027, 1, 1), 800),
]


def test_998_dotations_par_nature_et_par_taux():
    t = etat_dotations(REGISTRE, DEBUT, FIN)
    assert [l['libelle'] for l in t['lignes'] if l['type'] == 'titre'] == ['Matériel de transport — 25\u00a0%', 'Matériel informatique — 20\u00a0%']
    vu = {l['libelle']: tuple(l.get(c) for c in ('date_entree', 'prix', 'anterieurs', 'taux', 'duree', 'dotation', 'cumul')) for l in t['lignes'] if l['type'] == 'ligne'}
    assert vu == {'Camion': ('2025', 10000, 2500, '25\u00a0%', '4', 2500, 5000), 'Ordinateur ancien': ('2024', 1000, 400, '20\u00a0%', '5', 200, 600),
                  'Ordinateur acheté': ('07/2026', 2000, 0, '20\u00a0%', '5', 200, 200), 'Ordinateur cédé': ('2025', 5000, 1000, '20\u00a0%', '5', 500, 1500)}
    assert 'Cédé le 30/06/2026' in ligne(t, 'Ordinateur cédé')['observations'] and 'TVA déductible : 1\u00a0000,00' in ligne(t, 'Ordinateur cédé')['observations']
    total = t['lignes'][-1]; assert [total[c] for c in ('prix', 'anterieurs', 'dotation', 'cumul')] == [18000, 3900, 3400, 7300]
    s = ligne(t, 'Total Matériel informatique — 20\u00a0%'); assert (s['anterieurs'], s['dotation'], s['cumul']) == (1400, 900, 2300)
    assert all(l.get('reevaluee') is None for l in t['lignes'])           # jamais inventée


def test_998_degressif_tva_non_recuperable_exercice_decale_et_plan_invalide():
    i = immo(1, 'Machine', date(2026, 4, 1), 10000, 5, '28332', methode='degressif', taux_degressif=D(2), valeur_brute=D(11000), tva_recuperable_pct=D(50))
    t = etat_dotations([i, immo(2, 'Plan faux', date(2026, 4, 1), 100, 2, methode='degressif')], date(2026, 4, 1), date(2027, 3, 31))
    l = ligne(t, 'Machine')
    assert (l['date_entree'], l['prix'], l['taux'], l['anterieurs']) == ('04/2026', 11000, '40\u00a0%', 0) and l['cumul'] == l['dotation'] > 0
    assert 'Dégressif, coefficient 2' in l['observations'] and 'TVA déductible : 1\u00a0000,00' in l['observations']
    assert 'Plan faux' in t['notes'][-1] and not any(x['libelle'] == 'Plan faux' for x in t['lignes'])
    assert ligne(etat_dotations([immo(3, 'Tiers', date(2026, 1, 1), 300, 3)], DEBUT, FIN), 'Tiers')['taux'] == '33,33\u00a0%'
    vide = etat_dotations([], DEBUT, FIN); assert [x['libelle'] for x in vide['lignes']] == ['Total général'] and vide['lignes'][0]['dotation'] == 0


def test_998_registre_et_grand_livre():
    dot = etat_dotations(REGISTRE, DEBUT, FIN)
    ecritures = [ecriture(1, 'AN', c2355=6000, c28355=-1400, c2340=10000, c2834=-2500, c5141=-12100),
                 ecriture(2, 'AM', c61935=900, c28355=-900), ecriture(3, 'AM', c61934=2500, c2834=-2500)]
    assert ecarts_dotations(dot, tableaux_immobilisations(ecritures, {})[1]) == []
    # la dotation du camion n'est pas comptabilisée ; des frais préliminaires amortis ne sont pas au registre
    autres = ecritures[:2] + [ecriture(4, 'AM', c61911=50, c2811=-50)]
    assert ecarts_dotations(dot, tableaux_immobilisations(autres, {})[1]) == [
        ('Matériel de transport', "dotation de l'exercice", 2500, 0), ('Frais préliminaires', "dotation de l'exercice", 0, 50)]


def nets(**k): return {c[1:]: D(v) for c, v in k.items()}


FINAL = nets(c3111=1000, c31211=400, c31223=60, c31227=40, c31231=30, c31232=20, c31233=10, c31311=100, c31341=200, c31342=300, c31343=50,
             c3151=500, c31451=5, c31452=6, c31453=7, c3911=-100, c3913=-15, c3915=-50)


def test_998_stocks_classes_a_la_main():
    t = etat_stocks(nets(c3111=1500, c3911=-200), FINAL)
    v = lambda libelle: tuple(ligne(t, libelle).get(c) for c in ('final_brut', 'final_prov', 'final_net', 'initial_brut', 'initial_prov', 'initial_net', 'variation'))
    assert v("Biens et produits destinés à la revente en l'état") == (1000, 100, 900, 1500, 200, 1300, 400)     # initial − final
    assert v('Matières premières') == (400, 0, 400, 0, 0, 0, -400) and v('Matières consommables')[0] == 100
    assert (v('Emballages')[0], v('dont récupérables')[0], v('dont perdus')[0]) == (60, 20, 30)
    assert v("Total des stocks d'approvisionnement") == (1560, 100, 1460, 1500, 200, 1300, -160)
    # 3913 couvre quatre lignes : seulement au total du groupe
    assert v('Produits en cours') == (100, None, None, 0, 0, 0, None) and v('Total des stocks en cours') == (650, 15, 635, 0, 0, 0, -635)
    assert v('Produits finis') == (500, 50, 450, 0, 0, 0, -450) and v('Total des stocks de produits résiduels')[0] == 18
    assert v('Total général') == (2728, 165, 2563, 1500, 200, 1300, -1263)
    for vide in ('Biens immeubles', 'Biens meubles', 'Pièces détachées', 'dont vendus', 'Biens finis'): assert set(ligne(t, vide)) == {'type', 'libelle'}
    texte = ' '.join(t['notes']); assert all(x in texte for x in ('biens immeubles', 'pièces détachées', 'emballages', 'Une provision'))
    assert not any('à préciser' in l['libelle'] or 'intermédiaires' in l['libelle'] for l in t['lignes'])


@pytest.mark.parametrize('comptes, attendus', [
    (nets(c3121=100, c3912=-10), {'Matières premières': 10, 'Matières consommables': 0}),               # une seule ligne possible
    (nets(c3121=100, c3122=50, c3912=-10), {'Matières premières': None, 'Matières consommables': None}),
    (nets(c31231=100, c3912=-10), {'Emballages': 10, 'dont perdus': 10, 'dont récupérables': 0}),
    (nets(c31231=100, c3121=50, c3912=-10), {'Emballages': None, 'dont perdus': None}),
    (nets(c31411=100, c3914=-10), {'Produits intermédiaires (sans ligne propre)': 10, 'Total des stocks de produits résiduels': 0}),
    (nets(c31411=100, c31451=20, c3914=-10), {'Produits intermédiaires (sans ligne propre)': None, 'Déchets': None, 'Produits résiduels à préciser': 10, 'Total des stocks de produits résiduels': 10}),
    (nets(c3148=100, c3914=-10), {'Produits résiduels à préciser': 10}),
])
def test_998_provisions_ventilees_seulement_si_certain(comptes, attendus):
    t = etat_stocks({}, comptes)
    assert {l: ligne(t, l)['final_prov'] for l in attendus} == attendus


def test_998_chaque_compte_de_stock_entre_une_fois_dans_les_totaux():
    for compte in [c for c in COMPTES if c.startswith(('31', '391'))] + ['31', '3199', '391', '3919']:
        sens = -1 if compte.startswith('39') else 1
        t = etat_stocks({}, {compte: D(100) * sens}); cle = 'final_prov' if sens < 0 else 'final_brut'
        assert t['lignes'][-1][cle] == 100, compte
        groupes = sum(l[cle] for l in t['lignes'][:-1] if l['type'] == 'total') + sum(l[cle] for l in t['lignes'] if l['libelle'].startswith('Autres comptes de stocks'))
        assert groupes == 100, compte
        assert all(round(l['initial_net'] - l['final_net'], 2) == l['variation'] for l in t['lignes'] if l.get('variation') is not None)


def test_998_controles_en_alerte():
    s = soldes(c3111=1000, c3911=-100, c6114=500, c61961=100, c1111=-1500)
    stocks = etat_stocks(nets(c3111=1500), nets(c3111=1000, c3911=-100)); amorts = tableaux_immobilisations([], {})[1]
    t = [amorts, etat_dotations([], DEBUT, FIN), stocks]
    lire = lambda tableaux, x: {c[0]: c for c in controles_annexes(tableaux, liasse.calculer_bilan(x, 0), x)}
    c = lire(t, s); assert all(x[2] and x[4] is False for x in c.values()) and set(c) == {'DOTATIONS_REGISTRE', 'ETAT_STOCKS'}, c
    c = lire([amorts, etat_dotations(REGISTRE, DEBUT, FIN), stocks], {**s, **soldes(c6114=0)})
    assert not c['ETAT_STOCKS'][2] and 'tableau 500.00' in c['ETAT_STOCKS'][3] and 'registre 2500.00 / comptabilité 0.00' in c['DOTATIONS_REGISTRE'][3]
    assert not any(x[4] for x in c.values()) and controles_annexes([], {}, {}) == []


def test_998_pdf_et_excel():
    d = dossier(); dot, stocks = etat_dotations(REGISTRE, DEBUT, FIN), etat_stocks(nets(c3111=1500), FINAL)
    d['etats']['tableaux'] = d['etats']['tableaux'] + [dot, stocks]
    w = ouvrir(d); x, s = w['Dotations'], w['Stocks']
    assert [c.value for c in x[5]] == ['Immobilisations concernées', "Date d'entrée", 'Valeur à amortir', None, 'Amortissements antérieurs',
        'Amortissements déduits du bénéfice brut', None, None, "Total à la fin de l'exercice", 'Observations']
    assert [c.value for c in x[6]][2:8] == ["Prix d'acquisition", 'Valeur comptable après réévaluation', None, 'Taux', 'Durée (ans)', "Normaux ou accélérés de l'exercice"]
    assert next(r for r in x.values if r[0] == 'Total général')[2:9] == (18000, None, 3900, None, None, 3400, 7300)
    assert [c.value for c in s[5]] == ['Stocks', 'Stock final', None, None, 'Stock initial', None, None, 'Variation']
    assert next(r for r in s.values if r[0] == 'Total général')[1:] == (2728, 165, 2563, 1500, 0, 1500, -1063)
    texte = re.sub(r'\s+', ' ', ' '.join(p.extract_text() or '' for p in PdfReader(BytesIO(generer_liasse_pdf(d))).pages))
    assert all(k in texte for k in ('État de dotations aux amortissements relatifs aux immobilisations', 'Ordinateur cédé', 'État détaillé des stocks', 'Total des stocks en cours'))
    ouvrir(dossier()); generer_liasse_pdf(dossier())                       # archive sans ces tableaux
