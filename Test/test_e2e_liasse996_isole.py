"""996 — cession et rebut réels du registre, amende et locations : liasse, PDF, Excel et écran sur base isolée."""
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
from test_e2e_liasse995_isole import nombre

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests' / 'liasse996'


def ok(r, code=200):
    assert r.status_code == code, r.text
    return r.json()


def preparer(api):
    def valider_tout():
        for e in ok(api.get('/api/ecritures', params={'exercice': 2026, 'limit': 200})):
            if not e['est_validee']: ok(api.post(f"/api/ecritures/{e['id']}/valider"))
    for nom, prix, sortie in (('Ordinateur cédé fictif', 10000, {'type_sortie': 'cession', 'prix_cession_ht': 7500}), ('Ordinateur au rebut fictif', 5000, {'type_sortie': 'rebut'}), ('Ordinateur gardé fictif', 6000, None)):
        i = ok(api.post('/api/immobilisations', json={'designation': nom, 'categorie': 'Matériel informatique', 'date_acquisition': '2026-01-01', 'date_mise_en_service': '2026-01-01',
            'prix_acquisition_ht': prix, 'duree_amort': 5, 'methode': 'lineaire', 'compte_immo': '2355', 'compte_amort': '28355', 'compte_dotation': '61935'}), 201)
        valider_tout()
        if sortie: ok(api.post(f"/api/immobilisations/{i['id']}/sortie", json={**sortie, 'date_sortie': '2026-06-30', 'encaissement_immediat': False}))
        valider_tout()
    e = ok(api.post('/api/ecritures', json={'date': '2026-07-01', 'journal': 'OD', 'reference': 'L996', 'libelle': 'Charges fictives', 'lignes': [
        {'compte': '65831', 'debit': 300, 'credit': 0}, {'compte': '61311', 'debit': 1200, 'credit': 0}, {'compte': '5141', 'debit': 0, 'credit': 1500}]}), 201)
    ok(api.post(f"/api/ecritures/{e['id']}/valider"))


@pytest.mark.parametrize('largeur', [1440, 390])
def test_996_liasse_tableaux(application, tmp_path, largeur):
    playwright = pytest.importorskip('playwright.sync_api')
    executable = chromium_executable()
    if not executable:
        pytest.skip('Chromium/Edge requis')
    suffixe = uuid.uuid4().hex[:10]; email, password = suffixe + '@example.com', 'LiasseTableaux2026!'
    with httpx.Client(base_url=application['api_url'], timeout=30) as api:
        api.headers['Authorization'] = 'Bearer ' + ok(api.post('/api/auth/register', json={'nom': 'Liasse fictive', 'email': email, 'password': password, 'raison_sociale': 'Tableaux fictifs ' + suffixe}))['access_token']
        preparer(api)
        data = ok(api.get('/api/etats/liasse/2026')); t = {x['code']: x for x in data['etats']['tableaux']}
        ligne = lambda code, libelle: next(l for l in t[code]['lignes'] if l['libelle'] == libelle)
        i = ligne('IMMOBILISATIONS', 'Matériel informatique')
        assert (i['debut'], i['acquisition'], i['cession'], i['retrait'], i['fin']) == (0, 21000, 10000, 5000, 6000)
        a = ligne('AMORTISSEMENTS', 'Matériel informatique')
        assert (a['dotation'], a['sortie'], a['fin']) == (1500, 1500, 0)       # 6 mois de 2 000 et de 1 000 par an
        assert t['IMMOBILISATIONS']['notes'] == [] == t['AMORTISSEMENTS']['notes']
        actif = data['etats']['bilan']['actif']['immobilise'][2]
        assert (actif['brut'], actif['amort_prov']) == (6000, 0)
        assert ligne('POSTES_CPC', 'Locations et charges locatives')['montant'] == 1200
        controles = {c['code']: c for c in data['controles']['items']}
        assert all(controles[c]['ok'] for c in ('TABLEAUX_BILAN', 'TABLEAUX_A_PRECISER', 'AFFECTATION_RESULTAT')), controles
        assert api.get('/api/etats/liasse/2026/xlsx', params={'archive': True}).status_code == 404
        p = t['PASSAGE']; assert not any('Écart' in l['libelle'] for l in p['lignes'])
        # B2 (registre) et le tableau (grand livre) donnent la même valeur de fin
        b2 = next(s for s in data['etic']['sections'] if s['code'] == 'B2')['automatique']['lignes']
        assert sum(l['fin_module'] for l in b2) == 6000
        pdf = api.get('/api/etats/liasse/2026/pdf'); assert pdf.status_code == 200
        texte = ' '.join(' '.join(x.extract_text() or '' for x in PdfReader(BytesIO(pdf.content)).pages).split())
        assert all(x in texte for x in ('Tableau des immobilisations autres que financières', 'Détail des postes du CPC', 'Restant à reporter'))
        PREUVES.mkdir(parents=True, exist_ok=True); (PREUVES / 'liasse.pdf').write_bytes(pdf.content)
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=executable, headless=True)
            try:
                page = browser.new_page(accept_downloads=True, viewport={'width': largeur, 'height': 900})
                erreurs, serveur = observer(page, application['api_url'])
                connexion(page, application['web_url'], email, password)
                page.goto(application['web_url'] + '/liasse-fiscale')
                def onglet(nom, libelle):
                    page.get_by_role('button', name=nom, exact=True).click()
                    l = page.locator('tbody tr').filter(has_text=libelle).first; l.wait_for()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.locator('table').first.scroll_into_view_if_needed()
                    page.screenshot(path=str(PREUVES / f'{nom.split()[0].lower()}_{largeur}.png'))
                    return l.locator('td').all_text_contents()
                assert nombre(onglet('Postes du CPC', 'Locations et charges locatives')[2]) == 1200
                assert nombre(onglet('Immobilisations', 'Matériel informatique')[-1]) == 6000
                onglet('Fiscal', 'Restant à reporter')
                with page.expect_download() as download:
                    page.get_by_role('button', name='Excel', exact=True).click()
                cible = tmp_path / 'liasse.xlsx'; download.value.save_as(cible); w = load_workbook(cible, data_only=True)
                assert next(r for r in w['Immobilisations'].values if r[0] == 'Total général')[-1] == 6000
                assert {'Postes CPC', 'Amortissements', 'Provisions', 'Passage fiscal', 'ETIC B2', 'ETIC C2'} <= set(w.sheetnames)
                assert download.value.suggested_filename.endswith('_LIASSE_2026_PROVISOIRE.xlsx')
                page.get_by_role('button', name='Synthèse', exact=True).click()
                page.get_by_text('Immobilisations, amortissements et provisions égaux au bilan', exact=True).wait_for()
                assert erreurs == [] and serveur == []
            finally:
                browser.close()
