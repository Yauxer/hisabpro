"""990 — temps partiel payé à l'heure, du réglage au bulletin, dans le navigateur. PG nonce, données fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import pytest
from sqlalchemy import text
from browser_support import chromium_executable
from test_paie988_pointage_isole import application as application136, application135, application132
from test_paie990_temps_isole import application, salarie as salarie990
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, client, connexion, observer, ok, grant, activer, CAPS, V, S, B, dec)

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.mark.parametrize('largeur', [1440, 390])
def test_990_temps_partiel_a_l_heure(application, largeur):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.valider_regles_paie', 'personnel.lire_identifiants_sensibles'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE990'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        eid = salarie990(eq, 'E990', '40.00'); nom = 'Salarié FICTIF990 E990'
        with app['engine'].begin() as db:
            db.execute(text('UPDATE employes SET personnes_charge_ir=0 WHERE id=:i'), {'i': eid})
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}); page.set_default_timeout(30000)
                dialogues = []; page.on('dialog', lambda d: (dialogues.append(d.message), d.accept()))
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                page.goto(app['web_url'] + '/personnel-paie/personnel')
                page.get_by_role('link', name='Pointage', exact=True).click()
                page.get_by_label('Mois du pointage', exact=True).fill('2026-11')
                table = page.get_by_role('table', name='Pointage par salarié'); expect(table).to_contain_text('Payé à l’heure')
                page.get_by_role('button', name=f'Durée du travail de {nom}', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Heures par semaine', exact=True).fill('24')
                for j in ('mardi', 'jeudi', 'samedi'):
                    d.get_by_label(j, exact=True).uncheck()
                d.get_by_label('Motif', exact=True).fill('Contrat à temps partiel fictif')
                d.screenshot(path=str(PREUVES / f'duree990_{largeur}.png'))
                d.get_by_role('button', name='Enregistrer la durée', exact=True).click()
                expect(table).to_contain_text('24 h par semaine : lundi, mercredi, vendredi')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.screenshot(path=str(PREUVES / f'liste990_{largeur}.png'), full_page=True)
                page.get_by_role('button', name=f'Ouvrir le pointage de {nom}', exact=True).click()
                page.get_by_role('button', name='Remplir les jours vides', exact=True).click()
                expect(page.get_by_label('Arrivée le 02/11/2026', exact=True)).to_have_value('08:00')
                expect(page.get_by_label('Arrivée le 03/11/2026', exact=True)).to_have_value('')          # mardi, non travaillé
                page.get_by_label('Jour férié le 06/11/2026', exact=True).check()
                for n in ('Arrivée', 'Pause', 'Reprise', 'Départ'):
                    page.get_by_label(f'{n} le 06/11/2026', exact=True).fill('')
                page.get_by_label('Arrivée le 10/11/2026', exact=True).fill('08:00'); page.get_by_label('Départ le 10/11/2026', exact=True).fill('10:00')
                page.get_by_role('button', name='Enregistrer le pointage', exact=True).click()
                temps = page.get_by_role('region', name='Temps à payer')
                # 13 lundis, mercredis et vendredis dont un férié : 12 × 8 + 2 = 98 h ; 2 h au-delà de 24 h la 2e semaine.
                expect(temps).to_contain_text('Heures travaillées : 98 h'); expect(temps).to_contain_text('Jours fériés payés : 8 h')
                expect(page.get_by_role('region', name='Heures à payer en plus')).to_contain_text('Jour, +25 % : 2 h')
                temps.screenshot(path=str(PREUVES / f'temps990_{largeur}.png'))
                page.get_by_role('button', name='Approuver le pointage', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Motif de la décision', exact=True).fill('Accord'); d.get_by_role('button', name='Approuver', exact=True).click()
                expect(page.get_by_label('Arrivée le 02/11/2026', exact=True)).to_be_disabled()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.goto(app['web_url'] + '/personnel-paie/charges-sociales')
                page.get_by_role('button', name='Charger le modèle CNSS (à vérifier)', exact=True).click()
                expect(page.locator('[data-notification="succes"]')).to_contain_text('6 cotisation(s) proposée(s)')
                with app['engine'].connect() as db:
                    ids = db.scalars(text("SELECT id FROM paie_branche_sociale_versions WHERE societe_id=:s AND statut='PROPOSEE'"), {'s': me['societe_id']}).all()
                for i in ids:
                    ok(api.post(f'{S}/versions/{i}/approuver', json=dec(verification_reglementaire_confirmee=True)))
                page.goto(app['web_url'] + '/personnel-paie/paie-du-mois'); page.get_by_label('Mois de paie', exact=True).fill('2026-11')
                page.get_by_role('button', name='Calculer la paie du mois', exact=True).click()
                resultat = page.get_by_role('region', name='Résultat du calcul du mois')
                expect(resultat).to_contain_text('Bulletins établis : 1', timeout=60000)
                expect(resultat).to_contain_text('Heures travaillées : 98 h × 40,00 DH'); expect(resultat).to_contain_text('même occasionnel ou saisonnier'); expect(resultat).not_to_contain_text('ce bulletin ne convient pas')
                assert 'salaire à l’heure ou à la journée' in dialogues[-1]
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.screenshot(path=str(PREUVES / f'paie990_{largeur}.png'), full_page=True)
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        b = ok(api.get(f'{B}/bulletins/{ok(api.get(B + "/bulletins", params={"annee": 2026}))["elements"][0]["id"]}'))['contenu']
        # 98 × 40 = 3 920 ; 8 × 40 = 320 ; majoration 2 × 40 × 25 % = 20.
        assert b['gains'] == [{'libelle': 'Heures travaillées : 98 h × 40,00 DH', 'montant': '3920.00'}, {'libelle': 'Jours fériés payés : 8 h × 40,00 DH', 'montant': '320.00'},
                              {'libelle': 'Majoration heures supplémentaires +25 % : 2 h', 'montant': '20.00'}] and b['brut'] == '4260.00', b
        # CNSS 4,48 % = 190,85 ; AMO 2,26 % = 96,28.
        assert b['cotisations_salariales'] == '287.13' and b['brut_imposable'] == '4260.00', b
        # Congé payé après le bulletin : refusé, il changerait le salaire.
        r = api.post('/api/employes/personnel/absences', json={'employe_id': eid, 'type_absence': 'CONGE_PAYE', 'remuneree': True, 'date_debut': '2026-11-18', 'date_fin': '2026-11-18', 'motif': 'Tard'})
        assert r.status_code == 409 and 'déjà établi' in r.json()['detail']
        c = next(x for x in ok(api.get(f'/api/employes/personnel/{eid}/documents'))['documents'] if x['type'] == 'contrat'); assert c
    finally:
        api.close()
