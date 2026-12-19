"""Repères de la liasse : codes ETIC d'origine, aucun numéro « T » confondable avec la DGI (lot 985)."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import json
import re
import shutil
import subprocess

import pytest
from pypdf import PdfReader
from services.etic_service import CATALOGUE_ETIC
from services.liasse_presentation import NOTE_REPERES
from services.liasse_pdf import generer_liasse_pdf
from services.liasse_service import empreinte_liasse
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


@pytest.mark.skipif(not shutil.which('node'), reason='Node absent')
@pytest.mark.parametrize("avec_logo", [False, True])
def test_excel_reel_toutes_sections_archives_et_inconnus(avec_logo):
    script = r'''
const assert=require('node:assert/strict'), fs=require('node:fs'), XLSX=require('xlsx');
const NOTE_REPERES=new Function(fs.readFileSync('src/utils/liassePresentation.js','utf8').replaceAll('export ','')+'; return NOTE_REPERES;')();
const source=fs.readFileSync('src/pages/LiasseFiscale.jsx','utf8');
const code=source.slice(source.indexOf('function flattenBilan(data, side)'),source.indexOf('export default function'));
const capture=require('./Test/liasse_xlsx_capture.cjs').capturerXlsx();
const exporter=new Function('XLSX','NOTE_REPERES','telechargerXlsxAvecLogo',code+'; return exporterExcel;')(
 XLSX,NOTE_REPERES,capture.telecharger);
const codes=__CODES__.reverse();
const data={societe:__SOCIETE__,exercice:2026,statut:'finalisee',archive:{version:1,empreinte_sha256:'ancienne-empreinte'},
 etic:{sections:[...codes,'ancien-code'].map(code=>({code,titre:'Tableau conservé',contenu:{texte:'Justificatif'}}))},
 etats:{cpc:{lignes:[{code:'XV',libelle:'Résultat',montant:-3000,n1:0}]}}};
const before=JSON.stringify(data); exporter(data); assert.equal(JSON.stringify(data),before);
const bytes=capture.lire(), reloaded=XLSX.read(bytes,{type:'array'});
assert.equal(capture.nom(),'HISABPRO_LIASSE_2026_FINAL.xlsx');
const zip=XLSX.CFB.read(new Uint8Array(bytes),{type:'array'});
assert.equal(Boolean(XLSX.CFB.find(zip,'/xl/media/hisabpro-logo.png')),Boolean(data.societe.logo_url));
assert.equal(reloaded.SheetNames[0]==='Logo société',Boolean(data.societe.logo_url));
assert.ok(reloaded.SheetNames.includes('Bilan Actif')); assert.ok(reloaded.SheetNames.includes('Bilan Passif'));
const cpc=XLSX.utils.sheet_to_json(reloaded.Sheets['CPC'],{header:1});
assert.deepEqual(cpc[1],['XV','Résultat',-3000,0]);
const rows=XLSX.utils.sheet_to_json(reloaded.Sheets.ETIC,{header:1});
codes.forEach(c=>assert.ok(rows.some(r=>r[0]===c)));
assert.ok(rows.some(r=>r[0]==='ancien-code')); assert.ok(rows.some(r=>r[1]==='Justificatif'));
const synthese=XLSX.utils.sheet_to_json(reloaded.Sheets.Synthese,{header:1});
assert.ok(synthese.some(r=>r[0]==='Empreinte SHA-256' && r[1]==='ancienne-empreinte'));
assert.ok(synthese.some(r=>r[0]==='Repérage des tableaux' && r[1]===NOTE_REPERES));
console.log('OK repères Excel réel, montants et archive inchangés');
'''
    from test_logo_societe import image_data
    script = script.replace('__SOCIETE__', json.dumps({'raison_sociale': 'Société fictive', 'logo_url': image_data() if avec_logo else None}))
    script = script.replace('__CODES__', json.dumps([s['code'] for s in CATALOGUE_ETIC]))
    result = subprocess.run(['node', '-e', script], cwd=ROOT, capture_output=True,
                            text=True, encoding='utf-8', timeout=30)
    assert result.returncode == 0, result.stderr
    assert 'OK repères' in result.stdout
