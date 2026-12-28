"""997 — classeur Excel présenté par tableau et rapprochements avant finalisation."""
from copy import deepcopy
import json

from liasse_excel_support import debute, ouvrir, rangees, rangees_etic
from services import liasse_service as liasse
from services.liasse_controles_service import controle_affectation, controles_tableaux
from services.liasse_tableaux_service import tableaux_immobilisations
from services.etic_service import CATALOGUE_ETIC
from test_liasse_detail995 import dossier as dossier995
from test_liasse_tableaux996 import dossier as dossier996
from test_patch09_3_liasse_fiscale import _dummy_liasse


def dossier():
    d = dossier996(); d['etats'].update({k: v for k, v in dossier995()['etats'].items() if k in ('cpc', 'esg')})
    d['exercice_comptable'] = {'date_debut': '2026-01-01', 'date_fin': '2026-12-31'}
    d['etic'] = {'sections': [{'code': s['code'], 'titre': s['titre'], 'mode': s['mode'], 'complete': False, 'contenu': {}} for s in CATALOGUE_ETIC]}
    return json.loads(json.dumps(d, default=str))


def test_997_un_onglet_par_tableau_presente_et_imprimable():
    d = dossier(); avant = deepcopy(d); w = ouvrir(d)
    assert d == avant and w.sheetnames[0] == 'Synthese'
    attendues = {'Bilan Actif', 'Bilan Passif', 'CPC', 'Postes CPC', 'Immobilisations', 'Amortissements', 'Provisions', 'Passage fiscal', 'Detail CPC', 'Fiscal', 'ESG', 'Financement', 'ETIC'}
    assert attendues | {f"ETIC {s['code']}" for s in CATALOGUE_ETIC} == set(w.sheetnames) - {'Synthese'}
    for ws in w:
        assert ws.page_setup.fitToWidth == 1 and ws.sheet_properties.pageSetUpPr.fitToPage and ws.page_setup.orientation in ('portrait', 'landscape')
        assert 'Exercice 2026' in ws['A3'].value, ws.title
    # chaque lien du sommaire mène à une feuille existante
    liens = [c.hyperlink.location or c.hyperlink.target for r in w['Synthese'].iter_rows() for c in r if c.hyperlink]
    assert len(liens) == len(w.sheetnames) - 1 and all(x.lstrip('#').split("'")[1] in w.sheetnames for x in liens)
    i = w['Immobilisations']
    assert [c.value for c in i[5]][1:8] == ['Brut début', 'Augmentations', None, None, 'Diminutions', None, None]
    assert [c.value for c in i[6]][2:5] == ['Acquisition', 'Production pour elle-même', 'Virement']
    assert 'C5:E5' in {str(m) for m in i.merged_cells.ranges} and i.freeze_panes == 'A7'
    total = next(r for r in i.iter_rows() if r[0].value == 'Total général')
    assert total[0].font.b and total[-1].number_format == '#,##0.00' and total[-1].value == 2399


def test_997_textes_jamais_formules_et_archive_ancienne():
    d = _dummy_liasse(); d['societe']['raison_sociale'] = '=1+1'; d['archive'] = {'version': 1, 'empreinte_sha256': 'abc'}
    d['etic'] = {'sections': [{'code': 'x/1', 'titre': '=SOMME(A1)', 'contenu': {'texte': '=2+2\x07'}}]}
    w = ouvrir(d)
    assert not any(c.data_type == 'f' for ws in w for r in ws.iter_rows() for c in r)
    assert ['Raison sociale', '=1+1'] in [r[:2] for r in rangees(w, 'Synthese')]
    assert 'Provisoire' not in w['CPC']['A3'].value and 'Immobilisations' not in w.sheetnames
    assert any(debute(r, ['Texte', '=2+2']) for r in rangees_etic(w))
    ouvrir({'exercice': 2026})                       # dossier vide : aucun plantage


def soldes(**k):
    return {c[1:]: {'debit': max(m, 0), 'credit': max(-m, 0)} for c, m in k.items()}


def lire(controles): return {c[0]: c for c in controles}


def test_997_tableaux_et_bilan():
    s = soldes(c2355=1000, c28355=-300, c2935=-50, c1511=-70, c3942=-20, c1351=-40, c4501=-5, c5141=-515)
    e = [{'id': 1, 'journal': 'AN', 'contrepassation_de_id': None, 'lignes': [(c, v['debit'], v['credit']) for c, v in s.items()]}]
    t = tableaux_immobilisations(e, {}); bilan = liasse.calculer_bilan(s, 0)
    c = lire(controles_tableaux(t, bilan, s, True))
    assert all(x[2] for x in c.values()), c
    assert c['TABLEAUX_BILAN'][4] is True and c['TABLEAUX_OUVERTURE'][4] is False
    # 100 de matériel en plus au bilan ; amortissements de N-1 à 250 au lieu de 300
    faux = lire(controles_tableaux(t, liasse.calculer_bilan({**s, **soldes(c2351=100)}, 0), {**s, **soldes(c28355=-250)}, True))
    assert not faux['TABLEAUX_BILAN'][2] and 'tableau 1000.00 / bilan 1100.00' in faux['TABLEAUX_BILAN'][3]
    assert not faux['TABLEAUX_OUVERTURE'][2] and 'tableau 300.00 / fin N-1 250.00' in faux['TABLEAUX_OUVERTURE'][3]
    assert 'TABLEAUX_OUVERTURE' not in lire(controles_tableaux(t, bilan, {}, False)) and controles_tableaux([], bilan, {}, True) == []



def test_997_montants_a_preciser():
    e = [{'id': 1, 'journal': 'OD', 'contrepassation_de_id': None, 'lignes': [('2355', 0, 100), ('4481', 100, 0)]}]
    t = tableaux_immobilisations(e, {})
    x = lire(controles_tableaux(t, liasse.calculer_bilan(soldes(c2355=-100, c4481=100), 0), {}, False))['TABLEAUX_A_PRECISER']
    assert not x[2] and 'immobilisations' in x[3] and x[4] is False


def test_997_affectation_du_resultat():
    n1 = soldes(c1161=-500, c1140=-100)               # report de 500, résultat N-1 de 1 000
    aff = [('1191', 1000, 0), ('1140', 0, 50), ('4465', 0, 300), ('1161', 0, 650)]
    ok = soldes(c1161=-1150, c1140=-150, c4465=-300)
    assert controle_affectation(ok, n1, 1000, True, aff)[2]
    assert controle_affectation(soldes(c1161=-500, c1191=-1000), n1, 1000, True, [])[2]      # pas encore affecté
    assert controle_affectation(soldes(c1161=-500, c1181=-1000), n1, 1000, True, [])[2]      # en instance
    assert controle_affectation(soldes(c1161=-500, c1169=1000), n1, -1000, True, [('1169', 1000, 0), ('1199', 0, 1000)])[2]
    _, _, bon, detail, bloquant = controle_affectation(soldes(c1161=-500), n1, 1000, True, [])
    assert not bon and not bloquant and 'attendu 1500.00' in detail and 'écart -1000.00' in detail
    neant = controle_affectation(ok, n1, 1000, True, aff, {'neant': True})
    assert not neant[2] and 'C2' in neant[3]
    assert controle_affectation(ok, {}, 0, False, [])[2]
