"""996 — postes du CPC, immobilisations, amortissements, provisions et passage fiscal. Cas fictifs calculés à la main."""
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path
import json
import shutil
import subprocess

import pytest
from pypdf import PdfReader
from services import liasse_service as liasse
from services.liasse_pdf import generer_liasse_pdf
from services.liasse_tableaux_service import POSTES_CPC, passage_fiscal, postes_cpc, tableaux_immobilisations
from test_liasse_bilan985 import COMPTES, PLAN, balance
from test_patch09_3_liasse_fiscale import _dummy_liasse

ROOT = Path(__file__).resolve().parents[1]


def ecriture(id_, journal='OD', origine=None, **comptes):
    """c2340=100 : débit ; c5141=-100 : crédit. Toujours équilibrée."""
    assert sum(comptes.values()) == 0
    return {'id': id_, 'journal': journal, 'contrepassation_de_id': origine,
            'lignes': [(c[1:], max(v, 0), max(-v, 0)) for c, v in comptes.items()]}


def ligne(tableau, libelle):
    return next(l for l in tableau['lignes'] if l['libelle'] == libelle)


def verifier_equations(tables):
    immos, amorts, provs = tables
    for t, plus, moins in ((immos, ('debut', 'acquisition', 'production', 'virement_plus', 'autres'), ('cession', 'retrait', 'virement_moins')),
                           (amorts, ('debut', 'dotation', 'autres'), ('sortie',)),
                           (provs, ('debut', 'dot_exploitation', 'dot_financier', 'dot_non_courant', 'autres'), ('rep_exploitation', 'rep_financier', 'rep_non_courant'))):
        for l in t['lignes']:
            if l['type'] != 'titre':
                assert round(sum(l.get(c, 0) for c in plus) - sum(l.get(c, 0) for c in moins), 2) == l['fin'], (t['code'], l)


ECRITURES = [
    ecriture(1, 'AN', c2340=1000, c2834=-400, c2397=200, c2355=300, c1511=-50, c3942=-20, c1111=-1030),
    ecriture(2, 'AC', c2351=500, c4481=-500),                                   # acquisition
    ecriture(3, 'OD', c2321=700, c7143=-700),                                   # production pour elle-même
    ecriture(4, 'OD', c2332=600, c2397=-200, c4481=-400),                       # virement 200 + acquisition 400
    ecriture(5, 'OD', c2834=250, c6513=150, c2340=-400),                        # sortie du registre : cession
    ecriture(6, 'OD', c28355=100, c6513=200, c2355=-300),                       # sortie du registre : rebut
    ecriture(7, 'OD', c61934=100, c61935=60, c2834=-100, c28351=-60),           # dotations
    ecriture(8, 'OD', c6196=30, c6393=40, c3942=-30, c1511=-40),                # deux natures, montants distincts
    ecriture(9, 'OD', c3942=20, c7196=-20),                                     # reprise
    ecriture(10, 'AC', c2351=90, c4481=-90), ecriture(11, 'AC', 10, c2351=-90, c4481=90),  # contrepassation : aucun effet
]


def test_996_immobilisations_amortissements_provisions_a_la_main():
    tables = immos, amorts, provs = tableaux_immobilisations(ECRITURES, {5: 'cession', 6: 'rebut'})
    verifier_equations(tables)
    t = ligne(immos, 'Matériel de transport'); assert (t['debut'], t['cession'], t['fin']) == (1000, 400, 600)
    t = ligne(immos, 'Matériel informatique'); assert (t['debut'], t['retrait'], t['fin']) == (300, 300, 0)
    t = ligne(immos, 'Installations techniques, matériel et outillage'); assert (t['virement_plus'], t['acquisition'], t['fin']) == (200, 400, 600)
    t = ligne(immos, 'Immobilisations corporelles en cours'); assert (t['debut'], t['virement_moins'], t['fin']) == (200, 200, 0)
    assert ligne(immos, 'Constructions')['production'] == 700
    assert ligne(immos, 'Mobilier, matériel de bureau et aménagements divers')['acquisition'] == 500
    total = immos['lignes'][-1]
    assert [total[c] for c in ('debut', 'acquisition', 'production', 'virement_plus', 'cession', 'retrait', 'virement_moins', 'fin')] == [1500, 900, 700, 200, 400, 300, 200, 2400]
    t = ligne(amorts, 'Matériel de transport'); assert (t['debut'], t['dotation'], t['sortie'], t['fin']) == (400, 100, 250, 250)
    assert amorts['lignes'][-1]['dotation'] == 160 and amorts['lignes'][-1]['sortie'] == 350
    t = ligne(provs, '3. Provisions durables pour risques et charges'); assert (t['debut'], t['dot_financier'], t['fin']) == (50, 40, 90)
    t = ligne(provs, "4. Provisions pour dépréciation de l'actif circulant (hors trésorerie)")
    assert (t['debut'], t['dot_exploitation'], t['rep_exploitation'], t['fin']) == (20, 30, 20, 30)
    for x in tables:   # tout est classé : ni colonne ni note « à préciser »
        assert x['notes'] == [] and 'autres' not in {c['cle'] for c in x['colonnes']}


@pytest.mark.parametrize('ecritures, table, libelle, montant', [
    # avoir fournisseur : ni cession ni retrait prouvés
    ([ecriture(1, c4481=50, c2351=-50)], 0, 'Mobilier, matériel de bureau et aménagements divers', -50),
    # deux acquisitions et une avance : répartition du virement impossible
    ([ecriture(1, c2332=300, c2351=300, c2397=-200, c4481=-400)], 0, 'Immobilisations corporelles en cours', -200),
    # sortie manuelle sans prix ni fiche : cession ou retrait inconnu
    ([ecriture(1, c6513=80, c2351=-80)], 0, 'Mobilier, matériel de bureau et aménagements divers', -80),
    # amortissements repris sans sortie
    ([ecriture(1, c2834=70, c7193=-70)], 1, 'Matériel de transport', -70),
    # provision utilisée sans reprise
    ([ecriture(1, c1511=60, c5141=-60)], 2, '3. Provisions durables pour risques et charges', -60),
    # contrepassation d'une écriture d'un exercice précédent
    ([ecriture(1, 'AC', 999, c4481=40, c2351=-40)], 0, 'Mobilier, matériel de bureau et aménagements divers', -40),
])
def test_996_cas_ambigus_jamais_classes_au_hasard(ecritures, table, libelle, montant):
    tables = tableaux_immobilisations(ecritures, {})
    verifier_equations(tables)
    t = ligne(tables[table], libelle)
    assert t['autres'] == montant == t['fin'] and tables[table]['notes'], t


def test_996_tous_les_comptes_du_plan_entrent_dans_un_tableau_et_recoupent_le_bilan():
    prefixes = (('21', '22', '23'), ('281', '282', '283'), ('29', '135', '15', '39', '45', '59'))
    vus = 0
    for compte in COMPTES:
        for sens in (1, -1):
            e = [ecriture(1, 'AN', c1111=-100 * sens, **{f'c{compte}': 100 * sens}), ecriture(2, 'OD', c5141=-7 * sens, **{f'c{compte}': 7 * sens})]
            tables = tableaux_immobilisations(e, {}); verifier_equations(tables)
            for t, p, s in zip(tables, prefixes, (1, -1, -1)):
                attendu = 107 * sens * s if compte.startswith(p) else 0
                assert t['lignes'][-1]['fin'] == attendu, (compte, t['code']); vus += bool(attendu)
    assert vus > 200
    soldes = {}
    for e in ECRITURES:
        for c, d, k in e['lignes']:
            x = soldes.setdefault(c, {'debit': D(0), 'credit': D(0)}); x['debit'] += d; x['credit'] += k
    bilan = liasse.calculer_bilan(soldes, 0)['actif']['immobilise'][:3]
    immos, amorts, provs = tableaux_immobilisations(ECRITURES, {5: 'cession', 6: 'rebut'})
    assert sum(r['brut'] for r in bilan) == immos['lignes'][-1]['fin']
    assert sum(r['amort_prov'] for r in bilan) == amorts['lignes'][-1]['fin'] + ligne(provs, "1. Provisions pour dépréciation de l'actif immobilisé")['fin']


def test_996_postes_du_cpc_recoupent_les_lignes_du_cpc():
    libelles = {'613/614': 'Autres charges externes', '738': 'Intérêts et autres produits financiers'}
    codes = [p[0] for p in POSTES_CPC]
    for compte in (c for c in COMPTES if c[0] in '67'):
        s = balance(compte, 'D')
        lignes = postes_cpc(s, {}, False)['lignes']
        assert all(l['n1'] is None for l in lignes)
        totaux = {l['code']: l['montant'] for l in lignes if l['type'] == 'total'}
        attendu = 100 if compte[0] == '6' else -100
        for code, _, racine, _, _ in POSTES_CPC:
            assert totaux[code] == (attendu if compte.startswith(racine) else 0), (compte, code)
        en_cours = 0
        for l in lignes:
            if l['type'] == 'titre': en_cours = 0
            elif l['type'] == 'ligne': en_cours += l['montant']
            else: assert en_cours == l['montant']
        cpc = {l['libelle']: l['montant'] for l in liasse.calculer_cpc(s)['lignes'] if l['type'] == 'ligne'}
        assert all(cpc[v] == totaux[k] for k, v in libelles.items()) and len(codes) == 13
    s = {'6131': {'debit': 80, 'credit': 0}, '6149': {'debit': 0, 'credit': 5}, '7124': {'debit': 0, 'credit': 900}}
    t = postes_cpc(s, {'6131': {'debit': 70, 'credit': 0}}, True)
    assert (ligne(t, 'Locations et charges locatives')['montant'], ligne(t, 'Locations et charges locatives')['n1']) == (80, 70)
    assert ligne(t, 'Total Autres charges externes')['montant'] == 75
    assert ligne(t, 'Ventes de services au Maroc')['montant'] == 900


FISCAL = {
    'source_comptable': {'is_deja_comptabilise': 200},
    'calcul': {'resultat_comptable_avant_is': 1000, 'reintegrations': 130, 'deductions': 50, 'resultat_fiscal_avant_deficit': 1080, 'deficit_impute': 300, 'benefice_fiscal_imposable': 780},
    'retraitements': [
        {'type': 'reintegration', 'libelle': 'Cadeaux fictifs', 'montant': 30, 'compte_source': '61447*'},
        {'type': 'reintegration', 'libelle': 'Amendes fictives', 'montant': 60, 'compte_source': '6583*'},
        {'type': 'reintegration', 'libelle': 'Espèces fictives', 'montant': 40, 'compte_source': 'Règlements en espèces'},
        {'type': 'deduction', 'libelle': 'Dividendes fictifs', 'montant': 50, 'compte_source': '7321* / 7328*'}],
    'deficits': {'proposition': [{'exercice_origine': 2023, 'nature': 'ordinaire', 'montant': 100}, {'exercice_origine': 2024, 'nature': 'amortissements', 'montant': 200}],
                 'inventaire': [{'exercice_origine': 2023, 'ordinaire_eligible': 100, 'amortissements_eligibles': 0},
                                {'exercice_origine': 2024, 'ordinaire_eligible': 0, 'amortissements_eligibles': 250}],
                 'confirmation_a_jour': False, 'deficit_genere_propose': {'part_ordinaire': 0, 'part_amortissements': 0}},
}


def test_996_passage_fiscal_ligne_a_ligne():
    t = passage_fiscal(FISCAL, 2026); v = {l['libelle']: l['montant'] for l in t['lignes']}
    assert v['Bénéfice net'] == 800 and v['Impôt sur les résultats comptabilisé'] == 200
    rang = [l['libelle'] for l in t['lignes']]
    assert rang.index('Courantes') < rang.index('Cadeaux fictifs') < rang.index('Non courantes') < rang.index('Amendes fictives') < rang.index('Espèces fictives')
    # 800 + (30 + 60 + 40 + 200) − 50 = 1080 ; − 300 de déficits = 780
    assert v['Total des réintégrations'] == 330 and v['Total des déductions'] == 50
    assert v['Bénéfice brut fiscal (A)'] == 1080 and v['Bénéfice net fiscal (A − C)'] == 780
    assert v['Exercice 2023'] == 100 and v['Amortissements fiscalement différés'] == 200
    assert v['Cumul des amortissements fiscalement différés'] == 50 == v['Total restant à reporter']
    assert not any('Écart' in x for x in rang) and len(t['notes']) == 2
    fautif = {**FISCAL, 'retraitements': FISCAL['retraitements'][1:]}
    assert {l['libelle']: l['montant'] for l in passage_fiscal(fautif, 2026)['lignes']}['Écart avec le calcul fiscal — à vérifier'] == 30
    assert passage_fiscal({}, 2026) is None


def dossier():
    data = _dummy_liasse()
    data['etats']['tableaux'] = [postes_cpc({'6131': {'debit': 80, 'credit': 0}}, {}, False), *tableaux_immobilisations(ECRITURES + [ecriture(20, c4481=1, c2351=-1)], {5: 'cession', 6: 'rebut'}), passage_fiscal(FISCAL, 2026)]
    return json.loads(json.dumps(data, default=str))


def test_996_pdf_nouveau_et_ancien():
    lire = lambda d: ' '.join(' '.join(p.extract_text() or '' for p in PdfReader(BytesIO(generer_liasse_pdf(d))).pages).split())
    neuf, ancien = lire(dossier()), lire(_dummy_liasse())
    for t in ('Détail des postes du CPC', 'Tableau des amortissements', 'Tableau des provisions', 'Amendes fictives', 'À préciser'):
        assert t in neuf and t not in ancien, t
    assert 'Passage du résultat comptable au résultat fiscal' in ancien


@pytest.mark.skipif(not shutil.which('node'), reason='Node absent')
def test_996_excel():
    script = r'''
const fs=require('fs'), XLSX=require('xlsx');
const source=fs.readFileSync('src/pages/LiasseFiscale.jsx','utf8');
const code=source.slice(source.indexOf('function flattenBilan(data, side)'),source.indexOf('export default function'));
const c=require('./Test/liasse_xlsx_capture.cjs').capturerXlsx();
new Function('XLSX','NOTE_REPERES','telechargerXlsxAvecLogo',code+';return exporterExcel;')(XLSX,'note',c.telecharger)(JSON.parse(fs.readFileSync(0,'utf8')));
const w=XLSX.read(c.lire(),{type:'array'});
console.log(JSON.stringify(Object.fromEntries(w.SheetNames.map(n=>[n,XLSX.utils.sheet_to_json(w.Sheets[n],{header:1,defval:null})]))));
'''
    r = subprocess.run(['node', '-e', script], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=60, input=json.dumps(dossier()))
    assert r.returncode == 0, r.stderr
    w = json.loads(r.stdout)
    assert {'Postes CPC', 'Immobilisations', 'Amortissements', 'Provisions', 'Passage fiscal'} <= set(w)
    assert next(l for l in w['Immobilisations'] if l[0] == 'Total général')[-1] == 2399
    assert next(l for l in w['Passage fiscal'] if l[0] == 'Bénéfice net fiscal (A − C)')[1] == 780
