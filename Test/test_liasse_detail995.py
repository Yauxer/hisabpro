"""995 — CPC en deux colonnes, passif, ESG, CAF et autofinancement détaillés. Balances fictives calculées à la main."""
from copy import deepcopy
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path
import json
import re
import shutil
import subprocess

import pytest
from pypdf import PdfReader
from services import liasse_service as liasse
from services.bilan_presentation import SPEC, lignes_bilan_detaille
from services.liasse_pdf import generer_liasse_pdf
from test_liasse_bilan985 import COMPTES, LIAISON, PLAN, balance
from test_patch09_3_liasse_fiscale import _dummy_liasse

ROOT = Path(__file__).resolve().parents[1]


def soldes(**comptes):
    """c6111=300 : débit de 300 ; c7111=-1000 : crédit de 1000."""
    return {c[1:]: {'debit': max(v, 0), 'credit': max(-v, 0)} for c, v in comptes.items()}


SOLDES = soldes(c7111=-1000, c7118=-50, c6111=300, c6118=20, c61931=100, c6147=30, c7511=-400, c6513=250, c6701=60,
                c1111=-1000, c1119=200, c1140=-40, c1152=-60, c1410=-500, c1481=-300, c1511=-10, c1551=-5, c5520=-7, c5530=-3)


def cpc_ventile(s):
    cpc = liasse.calculer_cpc(s)
    liasse.ventiler_cpc(cpc, s)
    return cpc


def test_995_cpc_deux_colonnes_calcul_a_la_main():
    lignes = {r['code']: r for r in cpc_ventile(SOLDES)['lignes'] if r['type'] == 'total'}
    trio = lambda c: tuple(lignes[c][k] for k in ('propre', 'anterieur', 'montant'))
    assert trio('I') == (1000, 50, 1050)
    assert trio('II') == (430, 20, 450)
    assert trio('XIII') == (660, 30, 690)       # 1450 − 760
    assert trio('XIV') == (1400, 50, 1450) and trio('XV') == (740, 20, 760)


def test_995_comptes_anterieurs_exactement_ceux_du_plan():
    plan = {c for c, l in PLAN.items() if c[0] in '67' and re.search('antérieur|précédent', l)}
    assert plan == {c for c in plan if c.startswith(liasse.COMPTES_ANTERIEURS)}
    assert {c for c in PLAN if c.startswith(liasse.COMPTES_ANTERIEURS)} == plan


def test_995_invariants_pour_chaque_compte_du_plan():
    for compte in COMPTES:
        for sens in 'DC':
            s = balance(compte, sens)
            cpc = cpc_ventile(s)
            net = cpc['resultat_net']
            assert all(D(str(r['propre'])) + D(str(r['anterieur'])) == D(str(r['montant'])) for r in cpc['lignes'] if r['montant'] is not None), compte
            esg = {r['code']: r['montant'] for r in liasse.calculer_esg(s)['lignes']}
            detail = {r['code']: r['montant'] for r in liasse.detailler_esg(s, {}, {}, {}, False)['lignes'] if r['type'] == 'total'}
            assert {k: detail[k] for k in esg} == esg and detail['AF'] == esg['CAF'], compte
            if compte in LIAISON:
                continue
            bilan = liasse.calculer_bilan(s, net)
            lignes = lignes_bilan_detaille(bilan, s, liasse.calculer_bilan({}, 0), {}, 'passif', False)
            parent = None; somme = {}
            for r in lignes:
                if r['type'] == 'rubrique': parent = r; somme[r['numero']] = [r['valeurs'][0], None]
                elif r['type'] == 'detail': somme[parent['numero']][1] = round((somme[parent['numero']][1] or 0) + r['valeurs'][0], 2)
            assert all(d is None or d == m for m, d in somme.values()), (compte, sens, somme)
            assert not any(r.get('numero') == '…' for r in lignes), compte


def test_995_passif_detaille_calcul_a_la_main():
    bilan = liasse.calculer_bilan(SOLDES, 690)
    lignes = {r.get('numero'): r['valeurs'] for r in lignes_bilan_detaille(bilan, SOLDES, liasse.calculer_bilan({}, 0), {}, 'passif', False) if r.get('numero')}
    attendu = {'1111': 1000, '1119': -200, '114': 40, '115': 60, '141': 500, '148': 300, '151': 10, '155': 5, '552': 7, '553': 3}
    assert {c: lignes[c][0] for c in attendu} == attendu
    assert all(lignes[c][1] is None for c in attendu)      # aucun N-1 inventé


def test_995_esg_caf_et_autofinancement_calcul_a_la_main():
    detail = liasse.detailler_esg(SOLDES, {'distributions_benefices': 100}, {}, {}, False)
    v = {r['libelle']: r['montant'] for r in detail['lignes']}
    assert v["Marge brute sur ventes en l'état"] == 730 and v["- Autres charges externes"] == 30
    assert v['Résultat net : bénéfice (+)'] == 690 and v['Résultat net : perte (-)'] == 0
    assert v["+ Dotations d'exploitation (éléments durables)"] == 100
    assert v["- Produits des cessions d'immobilisations"] == 400
    # 690 + 100 − 400 + 250 = 640 ; moins 100 de distributions = 540
    assert v["Capacité d'autofinancement"] == 640 and v['Autofinancement'] == 540
    assert all(r['n1'] is None for r in detail['lignes']) and detail['notes'] == []


def test_995_dotation_anterieure_aux_amortissements_dans_la_caf_autres_signalees():
    assert liasse.calculer_esg(soldes(c61981=100, c28321=-100))['caf'] == 0
    assert liasse.calculer_esg(soldes(c71981=-100, c28321=100))['caf'] == 0
    note, = liasse.detailler_esg(soldes(c61984=100, c1511=-100), {}, {}, {}, False)['notes']
    assert '61984' in note and 'À vérifier' in note
    assert '6708' in liasse.notes_cpc(soldes(c6708=10, c5141=-10))[0] and liasse.notes_cpc(SOLDES) == []


def dossier(ancien=False):
    data = _dummy_liasse()
    cpc = liasse.calculer_cpc(SOLDES) if ancien else cpc_ventile(SOLDES)
    for r in cpc['lignes']: r['n1'] = None
    esg = liasse.calculer_esg(SOLDES)
    data['etats'].update(cpc={'lignes': cpc['lignes']}, esg={'lignes': [{**r, 'n1': None} for r in esg['lignes']]})
    if not ancien:
        data['etats']['cpc']['notes'] = ['Note CPC fictive']
        data['etats']['esg']['detail'] = {**liasse.detailler_esg(SOLDES, {'distributions_benefices': 100}, {}, {}, False), 'notes': ['Note CAF fictive']}
    return data


@pytest.mark.parametrize('ancien', [False, True])
def test_995_pdf_nouveau_et_archive_ancienne(ancien):
    data = dossier(ancien); avant = deepcopy(data)
    texte = ' '.join(' '.join(p.extract_text() or '' for p in PdfReader(BytesIO(generer_liasse_pdf(data))).pages).split())
    assert "Total des charges" in texte and data == avant
    for t in ('Exercices précédents', 'Autofinancement', 'Note CPC fictive', 'Note CAF fictive'):
        assert (t in texte) is not ancien, t


@pytest.mark.skipif(not shutil.which('node'), reason='Node absent')
def test_995_excel_et_ecran_bilan_identiques_au_serveur():
    script = r'''
const fs=require('fs'), XLSX=require('xlsx');
const lire=f=>fs.readFileSync(f,'utf8').replace(/^import .*$/mg,'').replaceAll('export ','');
const NOTE_REPERES=new Function(lire('src/utils/liassePresentation.js')+'; return NOTE_REPERES;')();
const source=fs.readFileSync('src/pages/LiasseFiscale.jsx','utf8');
const code=source.slice(source.indexOf('function flattenBilan(data, side)'),source.indexOf('export default function'));
const e=JSON.parse(fs.readFileSync(0,'utf8'));
const feuilles=d=>{const c=require('./Test/liasse_xlsx_capture.cjs').capturerXlsx();
 new Function('XLSX','NOTE_REPERES','telechargerXlsxAvecLogo',code+';return exporterExcel;')(XLSX,NOTE_REPERES,c.telecharger)(d);
 const w=XLSX.read(c.lire(),{type:'array'});return Object.fromEntries(['CPC','ESG'].map(n=>[n,XLSX.utils.sheet_to_json(w.Sheets[n],{header:1,defval:null})]))};
const m=new Function(lire('src/data/etatsSynthese.js')+'; return {calculerCPC,calculerBilan,calculerESG};')();
const presenter=new Function('rubriques',lire('src/data/bilanPresentation.js')+'; return presenterBilan;')(JSON.parse(fs.readFileSync('src/data/bilanRubriques.json','utf8')));
const b=m.calculerBilan(e.soldes,m.calculerCPC(e.soldes).resultatNet), z=m.calculerBilan({},0);
const passif=presenter(b,e.soldes,z,{},false).filter(s=>s.side==='passif').flatMap(s=>s.groups).flatMap(g=>g.details.map(d=>[d.code,d.montant,d.montantN1]));
console.log(JSON.stringify({neuf:feuilles(e.neuf),ancien:feuilles(e.ancien),passif,caf:m.calculerESG(e.soldes).caf,caf81:m.calculerESG(e.s81).caf}));
'''
    r = subprocess.run(['node', '-e', script], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=60,
                       input=json.dumps({'soldes': SOLDES, 'neuf': dossier(), 'ancien': dossier(True), 's81': soldes(c61981=100, c28321=-100)}))
    assert r.returncode == 0, r.stderr
    x = json.loads(r.stdout)
    ligne = lambda f, code: next(l for l in f if l[0] == code)
    assert x['neuf']['CPC'][0] == ['Réf.', 'Libellé', "Propres à l'exercice", 'Exercices précédents', 'Total N', 'Total N-1']
    assert ligne(x['neuf']['CPC'], 'XIII')[2:5] == [660, 30, 690] and ligne(x['neuf']['ESG'], 'AF')[2] == 540
    assert x['ancien']['CPC'][0] == ['Réf.', 'Libellé', 'N', 'N-1'] and ligne(x['ancien']['ESG'], 'CAF')[2] == 640
    serveur = lignes_bilan_detaille(liasse.calculer_bilan(SOLDES, 690), SOLDES, liasse.calculer_bilan({}, 0), {}, 'passif', False)
    assert x['passif'] == [[l['numero'], *l['valeurs']] for l in serveur if l['type'] == 'detail'] and len(x['passif']) == sum(len(g['details']) for s in SPEC if s['side'] == 'passif' for g in s['groups'])
    assert x['caf'] == 640 and x['caf81'] == 0
