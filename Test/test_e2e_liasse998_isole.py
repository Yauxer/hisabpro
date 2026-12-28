"""998 — dotations du registre et stocks réels dans la liasse : écran, PDF et Excel sur base isolée."""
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
from test_e2e_liasse996_isole import ok, preparer

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests' / 'liasse998'


@pytest.mark.parametrize('largeur', [1440, 390])
def test_998_dotations_et_stocks(application, tmp_path, largeur):
    playwright = pytest.importorskip('playwright.sync_api')
    executable = chromium_executable()
    if not executable: pytest.skip('Chromium/Edge requis')
    s = uuid.uuid4().hex[:10]; email, password = s + '@example.com', 'LiasseAnnexes2026!'
    with httpx.Client(base_url=application['api_url'], timeout=30) as api:
        api.headers['Authorization'] = 'Bearer ' + ok(api.post('/api/auth/register', json={'nom': 'Liasse fictive', 'email': email, 'password': password, 'raison_sociale': 'Annexes fictives ' + s}))['access_token']
        preparer(api)

        def ecrire(journal, date, ref, *lignes):
            e = ok(api.post('/api/ecritures', json={'date': date, 'journal': journal, 'reference': ref, 'libelle': 'Écriture fictive', 'lignes': [{'compte': c, 'debit': d, 'credit': k} for c, d, k in lignes]}), 201)
            ok(api.post(f"/api/ecritures/{e['id']}/valider"))

        def liasse():
            d = ok(api.get('/api/etats/liasse/2026')); return {x['code']: x for x in d['etats']['tableaux']}, {c['code']: c for c in d['controles']['items']}
        ligne = lambda t, code, libelle: next(l for l in t[code]['lignes'] if l['libelle'] == libelle)
        # stock initial 1 500, final 1 000 ; la variation est d'abord oubliée au CPC
        ecrire('AN', '2026-01-01', 'AN998', ('3111', 1500, 0), ('1111', 0, 1500))
        ecrire('OD', '2026-12-31', 'STK1', ('3111', 0, 1500), ('6114', 1500, 0))
        ecrire('OD', '2026-12-31', 'STK2', ('3111', 1000, 0), ('6588', 0, 1000))
        t, c = liasse()
        assert not c['ETAT_STOCKS']['ok'] and not c['ETAT_STOCKS']['bloquant'] and 'tableau 500.00' in c['ETAT_STOCKS']['details']
        ecrire('OD', '2026-12-31', 'STK3', ('6588', 1000, 0), ('6114', 0, 1000))
        t, c = liasse(); assert c['ETAT_STOCKS']['ok'], c['ETAT_STOCKS']
        assert [ligne(t, 'STOCKS', 'Total général')[k] for k in ('final_brut', 'initial_brut', 'variation')] == [1000, 1500, 500]
        # le bien gardé (6 000 sur 5 ans) n'a pas encore sa dotation : le registre l'annonce, l'alerte le signale
        assert ligne(t, 'DOTATIONS', 'Ordinateur gardé fictif')['dotation'] == 1200
        assert ligne(t, 'DOTATIONS', 'Ordinateur cédé fictif')['dotation'] == 1000 and 'Cédé le 30/06/2026' in ligne(t, 'DOTATIONS', 'Ordinateur cédé fictif')['observations']
        assert ligne(t, 'DOTATIONS', 'Total général')['dotation'] == 2700
        assert not c['DOTATIONS_REGISTRE']['ok'] and 'registre 2700.00 / comptabilité 1500.00' in c['DOTATIONS_REGISTRE']['details']
        ecrire('AM', '2026-12-31', 'DOT998', ('61935', 1200, 0), ('28355', 0, 1200))
        t, c = liasse(); assert c['DOTATIONS_REGISTRE']['ok'] and c['TABLEAUX_BILAN']['ok'], c
        assert ligne(t, 'AMORTISSEMENTS', 'Total général')['dotation'] == 2700
        pdf = api.get('/api/etats/liasse/2026/pdf'); assert pdf.status_code == 200
        texte = ' '.join(' '.join(x.extract_text() or '' for x in PdfReader(BytesIO(pdf.content)).pages).split())
        assert all(x in texte for x in ('État de dotations aux amortissements', 'Ordinateur au rebut fictif', 'État détaillé des stocks'))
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
                    l = page.locator('tbody tr').filter(has_text=libelle).last; l.wait_for(); l.scroll_into_view_if_needed()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=str(PREUVES / f'{nom.lower()}_{largeur}.png'))
                    return l.locator('td').all_text_contents()
                c = onglet('Immobilisations', 'Ordinateur gardé fictif'); assert c[1] == '01/2026' and c[5] == '20\u00a0%' and nombre(c[7]) == 1200
                c = onglet('Stocks', 'Total général'); assert [nombre(c[1]), nombre(c[4]), nombre(c[7])] == [1000, 1500, 500]
                with page.expect_download() as download: page.get_by_role('button', name='Excel', exact=True).click()
                cible = tmp_path / 'liasse.xlsx'; download.value.save_as(cible); w = load_workbook(cible, data_only=True)
                (PREUVES / 'liasse.xlsx').write_bytes(cible.read_bytes())
                assert next(r for r in w['Stocks'].values if r[0] == 'Total général')[7] == 500 and 'Dotations' in w.sheetnames
                assert erreurs == [] and serveur == []
            finally: browser.close()
