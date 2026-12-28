"""999 — saisie des locations et des emprunts : migration, accès, verrou, écran, PDF et Excel sur base isolée."""
from io import BytesIO
from pathlib import Path
import uuid

import httpx
import pytest
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from browser_support import chromium_executable
from postgres_isole import verifier_cible_isolee
from test_e2e_administration_isole import connexion, observer
from test_e2e_facturation_isole import application as application_base
from test_e2e_liasse996_isole import ok
from test_liasse_contrats999 import BAIL, PRET

R = Path(__file__).resolve().parents[1]
PREUVES = R / '.codex-tests' / 'liasse999'
U = '/api/etats/liasse/2026/contrats'


@pytest.fixture(scope='module')
def application(application_base):
    app = application_base; c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    with httpx.Client(base_url=app['api_url'], timeout=30) as api:          # avant la migration : liasse intacte, saisie refusée clairement
        societe(api)
        assert api.get(U).status_code == 409 and '141' in api.get(U).text
        assert not any(t['onglet'] == 'CONTRATS' for t in ok(api.get('/api/etats/liasse/2026'))['etats']['tableaux'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            for _ in range(2): cur.execute((R / 'hisabpro-backend/141_liasse_locations_emprunts.sql').read_text(encoding='utf8'))
            cur.execute("SELECT has_table_privilege('hisabpro','liasse_contrats_saisies','UPDATE'),has_table_privilege('hisabpro','liasse_contrats_saisies','DELETE')")
            assert cur.fetchone() == (True, False)
    finally: raw.close()
    return app


def societe(api):
    s = uuid.uuid4().hex[:10]; compte = (s + '@example.com', 'LiasseContrats2026!')
    api.headers['Authorization'] = 'Bearer ' + ok(api.post('/api/auth/register', json={'nom': 'Liasse fictive', 'email': compte[0], 'password': compte[1], 'raison_sociale': 'Contrats fictifs ' + s}))['access_token']
    return compte


def test_999_acces_reprise_et_verrou(application):
    with httpx.Client(base_url=application['api_url'], timeout=30) as api, httpx.Client(base_url=application['api_url'], timeout=30) as autre:
        assert api.get(U).status_code in (401, 403) and api.put(U + '/LOCATIONS', json={}).status_code in (401, 403)
        societe(api); societe(autre)
        ok(api.put(U + '/INTERETS', json={'lignes': [PRET]})); ok(api.put(U + '/INTERETS', json={'lignes': [PRET]}))
        assert ok(autre.get(U))['saisies']['INTERETS']['contenu']['lignes'] == []           # société cloisonnée
        assert api.put(U + '/AUTRE', json={}).status_code == 404 and api.put(U + '/INTERETS', json={'lignes': [{**PRET, 'taux': '200'}]}).status_code == 422
        assert api.put(U + '/INTERETS', json={'lignes': [{'nom': 5}]}).status_code == 422 and api.put('/api/etats/liasse/1900/contrats/INTERETS', json={}).status_code == 422
        n = ok(api.get('/api/etats/liasse/2027/contrats'))['saisies']['INTERETS']
        assert n['contenu']['lignes'] == [] and n['precedent'][0]['ant_principal'] == '50000.00' and n['precedent'][0]['ex_principal'] is None
        with application['engine'].begin() as db:
            sid = db.scalar(text("SELECT societe_id FROM liasse_contrats_saisies WHERE code='INTERETS'"))
            db.execute(text("INSERT INTO liasses_fiscales_archives(societe_id,exercice,version,contenu_json,empreinte_sha256) VALUES(:s,2026,1,'{}',:h)"), {'s': sid, 'h': '0' * 64})
        assert ok(api.get(U))['verrouillee'] and api.put(U + '/INTERETS', json={'neant': True}).status_code == 409
        for q in ("UPDATE liasse_contrats_saisies SET contenu='{}' WHERE societe_id=:s", "UPDATE liasse_contrats_saisies SET exercice=2030 WHERE societe_id=:s",
                  "INSERT INTO liasse_contrats_saisies(societe_id,exercice,code,contenu) VALUES(:s,2026,'LOCATIONS','{}')"):
            with pytest.raises(DBAPIError, match='verrouillée'):
                with application['engine'].begin() as db: db.execute(text(q), {'s': sid})


@pytest.mark.parametrize('largeur', [1440, 390])
def test_999_saisie_ecran(application, tmp_path, largeur):
    playwright = pytest.importorskip('playwright.sync_api')
    executable = chromium_executable()
    if not executable: pytest.skip('Chromium/Edge requis')
    with httpx.Client(base_url=application['api_url'], timeout=30) as api:
        email, password = societe(api)
        e = ok(api.post('/api/ecritures', json={'date': '2026-07-01', 'journal': 'OD', 'reference': 'L999', 'libelle': 'Loyer fictif', 'lignes': [{'compte': '61312', 'debit': 12000, 'credit': 0}, {'compte': '5141', 'debit': 0, 'credit': 12000}]}), 201)
        ok(api.post(f"/api/ecritures/{e['id']}/valider"))
        controles = lambda: {c['code']: c for c in ok(api.get('/api/etats/liasse/2026'))['controles']['items']}
        c = controles()['TABLEAU_LOCATIONS']; assert not c['ok'] and not c['bloquant'] and '12000.00' in c['details']
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=executable, headless=True)
            try:
                page = browser.new_page(accept_downloads=True, viewport={'width': largeur, 'height': 900})
                erreurs, serveur = observer(page, application['api_url'])
                connexion(page, application['web_url'], email, password)
                page.goto(application['web_url'] + '/liasse-fiscale')
                page.get_by_role('button', name='Locations et emprunts', exact=True).click()

                def remplir(bouton, code, valeurs):
                    page.get_by_role('button', name=bouton, exact=True).click()
                    page.get_by_role('button', name='Ajouter une ligne', exact=True).click()
                    for cle, v in valeurs.items():
                        if v: (lambda l: l.select_option(v) if cle in ('contrat', 'categorie') else l.fill(v))(page.locator(f'#{code}-0-{cle}'))
                    page.locator(f'#{code}-0-adresse').scroll_into_view_if_needed()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=str(PREUVES / f'saisie_{code.lower()}_{largeur}.png'))
                    page.get_by_role('button', name='Enregistrer', exact=True).click()
                PREUVES.mkdir(parents=True, exist_ok=True)
                remplir('Saisir les locations', 'LOCATIONS', BAIL)
                page.locator('tbody tr').filter(has_text='Local fictif').wait_for(); page.get_by_text('Enregistré : Tableau des locations', exact=False).wait_for()
                remplir('Saisir les emprunts', 'INTERETS', {**PRET, 'taux': '2,5'})
                l = page.locator('tbody tr').filter(has_text='Associé fictif'); l.wait_for(); l.scroll_into_view_if_needed()
                assert '2,5\u00a0%' in l.locator('td').all_text_contents() and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(PREUVES / f'tableaux_{largeur}.png'))
                with page.expect_download() as download: page.get_by_role('button', name='Excel', exact=True).click()
                cible = tmp_path / 'liasse.xlsx'; download.value.save_as(cible); (PREUVES / 'liasse.xlsx').write_bytes(cible.read_bytes())
                w = load_workbook(cible, data_only=True); assert next(r for r in w['Locations'].values if r[0] == 'Total')[7:9] == (12000, 12000)
                assert erreurs == [] and serveur == []
            finally: browser.close()
        c = controles(); assert c['TABLEAU_LOCATIONS']['ok'] and c['TABLEAU_INTERETS']['ok'], c
        pdf = api.get('/api/etats/liasse/2026/pdf'); assert pdf.status_code == 200; (PREUVES / 'liasse.pdf').write_bytes(pdf.content)
        assert 'Bailleur fictif' in ' '.join(' '.join(x.extract_text() or '' for x in PdfReader(BytesIO(pdf.content)).pages).split())
