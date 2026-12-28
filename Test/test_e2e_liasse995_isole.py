"""995 — CPC en deux colonnes, passif et ESG détaillés : API, PostgreSQL isolé et navigateur, ordinateur et téléphone."""
from io import BytesIO
from pathlib import Path
import uuid

import httpx
import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from browser_support import chromium_executable
from test_e2e_administration_isole import connexion, observer
from test_e2e_facturation_isole import application

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests' / 'liasse995'
SOLDES = {'5141': 1487, '7111': -1000, '7118': -50, '6111': 300, '6118': 20, '61931': 100, '6147': 30, '28321': -100,
          '1111': -600, '1140': -40, '1152': -60, '1410': -87}


def nombre(texte):
    return float(texte.replace('\u202f', '').replace('\u00a0', '').replace(' ', '').replace('.', '').replace(',', '.'))


@pytest.mark.parametrize('largeur', [1440, 390])
def test_995_liasse_detaillee(application, tmp_path, largeur):
    playwright = pytest.importorskip('playwright.sync_api')
    executable = chromium_executable()
    if not executable:
        pytest.skip('Chromium/Edge requis')
    assert sum(SOLDES.values()) == 0
    suffixe = uuid.uuid4().hex[:10]; email, password = suffixe + '@example.com', 'LiasseDetail2026!'
    with httpx.Client(base_url=application['api_url'], timeout=30) as api:
        r = api.post('/api/auth/register', json={'nom': 'Liasse fictive', 'email': email, 'password': password, 'raison_sociale': 'Liasse fictive ' + suffixe})
        assert r.status_code == 200, r.text
        api.headers['Authorization'] = 'Bearer ' + r.json()['access_token']
        r = api.post('/api/ecritures', json={'date': '2026-01-01', 'journal': 'OD', 'reference': 'L995', 'libelle': 'Liasse fictive',
            'lignes': [{'compte': c, 'debit': max(v, 0), 'credit': max(-v, 0)} for c, v in SOLDES.items()]})
        assert r.status_code == 201, r.text
        assert api.post(f"/api/ecritures/{r.json()['id']}/valider").status_code == 200
        r = api.get('/api/etats/liasse/2026'); assert r.status_code == 200, r.text
        etats = r.json()['etats']
        xiii = next(l for l in etats['cpc']['lignes'] if l['code'] == 'XIII')
        assert (xiii['propre'], xiii['anterieur'], xiii['montant'], xiii['n1']) == (570, 30, 600, None)
        assert next(l for l in etats['esg']['detail']['lignes'] if l['code'] == 'AF')['montant'] == 700
        assert next(l for l in etats['tableau_financement']['synthese'] if 'permanent' in l['libelle'])['n'] is not None
        pdf = api.get('/api/etats/liasse/2026/pdf'); assert pdf.status_code == 200
        texte = ' '.join(' '.join(p.extract_text() or '' for p in PdfReader(BytesIO(pdf.content)).pages).split())
        assert all(t in texte for t in ('Exercices précédents', 'Réserve légale', 'Autofinancement'))
        PREUVES.mkdir(parents=True, exist_ok=True); (PREUVES / 'liasse.pdf').write_bytes(pdf.content)
        for etat, attendu in (('esg', 'Autofinancement'), ('bilan_passif', 'Réserve légale')):
            r = api.get(f'/api/etats/pdf-officiel/{etat}/2026'); assert r.status_code == 200, r.text
            assert attendu in ' '.join(' '.join(p.extract_text() or '' for p in PdfReader(BytesIO(r.content)).pages).split())
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(executable_path=executable, headless=True)
            try:
                page = browser.new_page(accept_downloads=True, viewport={'width': largeur, 'height': 900})
                erreurs, serveur = observer(page, application['api_url'])
                connexion(page, application['web_url'], email, password)
                page.goto(application['web_url'] + '/liasse-fiscale')
                def cellules(texte):
                    ligne = page.locator('tbody tr').filter(has_text=texte).last; ligne.wait_for()
                    return ligne.locator('td').all_text_contents()
                def onglet(nom, texte):
                    page.get_by_role('button', name=nom, exact=True).click()
                    c = cellules(texte)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.locator('table').first.scroll_into_view_if_needed()
                    page.screenshot(path=str(PREUVES / f'{nom.lower()}_{largeur}.png'), full_page=True)
                    return c
                assert [nombre(x) for x in onglet('CPC', "Résultat net de l'exercice")[2:5]] == [570, 30, 600]
                assert nombre(onglet('Bilan', 'Réserve légale')[2]) == 40
                assert nombre(onglet('ESG', 'Autofinancement')[2]) == 700
                with page.expect_download() as download:
                    page.get_by_role('button', name='Excel', exact=True).click()
                cible = tmp_path / 'liasse.xlsx'; download.value.save_as(cible)
                w = load_workbook(cible, data_only=True)
                assert next(r for r in w['CPC'].values if r[0] == 'XIII')[2:5] == (570, 30, 600)
                assert next(r for r in w['ESG'].values if r[0] == 'AF')[2] == 700
                page.goto(application['web_url'] + '/bilan')
                page.locator('button').filter(has_text='ESG').first.wait_for()
                page.wait_for_function("[...document.querySelectorAll('tbody tr')].some(r => r.innerText.includes('Réserve légale') && r.innerText.includes('40'))")
                assert nombre(cellules('Réserve légale')[2]) == 40
                page.screenshot(path=str(PREUVES / f'etats_{largeur}.png'), full_page=True)
                assert erreurs == [] and serveur == []
            finally:
                browser.close()
