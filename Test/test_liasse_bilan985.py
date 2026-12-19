"""985 — chaque compte du plan est repris par les trois calculs du bilan (liasse, livre d'inventaire, écran).

Balances fictives équilibrées, un compte à la fois et dans les deux sens. Seuls les comptes de
liaison (160), normalement soldés, restent hors bilan : ils sont nommés dans le message.
"""
from decimal import Decimal as D
from pathlib import Path
import json
import re
import shutil
import subprocess

import pytest
from services import liasse_service as liasse, livre_inventaire_service as livre
from services.balance_import_service import preparer_balance_liasse
from services.plan_comptable import libelle_compte  # noqa: F401  (import réel du plan)

ROOT = Path(__file__).resolve().parents[1]
PLAN = dict(re.findall(r"'(\d{3,6})':\s*['\"](.+?)['\"],\s*$",
                       (ROOT / 'hisabpro-backend/services/plan_comptable.py').read_text(encoding='utf-8'), re.M))
COMPTES = [c for c in sorted(PLAN) if c[0] in '1234567' and c not in ('5141', '1111')]
LIAISON = {'1601', '1605'}


def balance(compte, sens):
    s = {compte: (100, 0) if sens == 'D' else (0, 100), '5141': (900, 0) if sens == 'D' else (1100, 0), '1111': (0, 1000)}
    return {c: {'debit': D(d), 'credit': D(k)} for c, (d, k) in s.items()}


def test_985_liasse_et_livre_inventaire_reprennent_tous_les_comptes():
    assert len(COMPTES) > 700 and '3941' in COMPTES
    ecarts_liasse, ecarts_livre = set(), set()
    for compte in COMPTES:
        for sens in 'DC':
            b = balance(compte, sens)
            if not liasse.calculer_bilan(b, liasse.calculer_cpc(b)['resultat_net'])['equilibre']:
                ecarts_liasse.add(compte)
            net = {c: v['debit'] - v['credit'] for c, v in b.items()}
            if not livre.calculer_bilan(net, livre.calculer_cpc(net)['resultat_net'])['equilibre']:
                ecarts_livre.add((compte, sens))
    assert ecarts_liasse == LIAISON
    # Le livre d'inventaire ne compense pas la trésorerie : un compte 55 ou 59 débiteur (sens anormal)
    # reste un écart affiché, comportement antérieur au lot 985.
    assert {c for c, _ in ecarts_livre if not c.startswith(('55', '59'))} == LIAISON
    assert {s for c, s in ecarts_livre if c.startswith(('55', '59'))} == {'D'}


def test_985_depreciation_3941_deduite_des_fournisseurs_debiteurs():
    soldes = {'3411': {'debit': 500, 'credit': 0}, '3941': {'debit': 0, 'credit': 120}, '1111': {'debit': 0, 'credit': 380}}
    b = liasse.calculer_bilan(soldes, 0)
    ligne = next(x for x in b['actif']['circulant'] if x['code'] == '341')
    assert (ligne['brut'], ligne['amort_prov'], ligne['net']) == (500, 120, 380) and b['equilibre']
    assert liasse.message_comptes_non_repris(soldes) == ''


def test_985_comptes_de_liaison_nommes_dans_le_message():
    soldes = balance('1601', 'D')
    message = liasse.message_comptes_non_repris(soldes)
    assert '1601 (100.00 MAD)' in message and 'doivent être soldés' in message and '5141' not in message
    rows = [{'compte': c, 'debit': float(v['debit']), 'credit': float(v['credit'])} for c, v in soldes.items()]
    with pytest.raises(ValueError, match=r'états incohérents.*1601 \(100\.00 MAD\)'):
        preparer_balance_liasse(rows, None, set(soldes))


@pytest.mark.skipif(not shutil.which('node'), reason='Node absent')
def test_985_ecran_bilan_reprend_tous_les_comptes():
    script = r'''
const fs=require('fs');
const source=fs.readFileSync('src/data/etatsSynthese.js','utf8').replace(/^import .*$/mg,'').replaceAll('export ','');
const m=new Function(source+'; return {calculerCPC,calculerBilan};')();
const ecarts=[];
for(const {compte,soldes} of JSON.parse(fs.readFileSync(0,'utf8'))){
 const b=m.calculerBilan(soldes,m.calculerCPC(soldes).resultatNet);
 if(Math.abs(b.totalActif.net-b.totalPassif)>0.01)ecarts.push(compte);
}
console.log(JSON.stringify([...new Set(ecarts)]));
'''
    cas = [{'compte': c, 'soldes': {k: {x: float(y) for x, y in v.items()} for k, v in balance(c, s).items()}} for c in COMPTES for s in 'DC']
    r = subprocess.run(['node', '-e', script], cwd=ROOT, input=json.dumps(cas), capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert r.returncode == 0, r.stderr
    assert set(json.loads(r.stdout)) == LIAISON
