"""988 — réglage, pointage et paie dans le navigateur. PG nonce, données fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import pytest
from sqlalchemy import text
from browser_support import chromium_executable
from test_paie988_pointage_isole import application, application135, application132, P
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, salarie, client, connexion, observer, ok, grant, activer, CAPS, V, S, B, dec)

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.mark.parametrize('largeur', [1440, 390])
def test_988_pointage_puis_paie(application, largeur):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.valider_regles_paie'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE988'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        eid = salarie(eq, 'P988', 'Pointé FICTIF988', personnes_charge_ir=0)
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}); page.set_default_timeout(30000)
                dialogues = []; page.on('dialog', lambda d: (dialogues.append(d.message), d.accept()))
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                page.goto(app['web_url'] + '/personnel-paie/personnel')
                page.get_by_role('link', name='Pointage', exact=True).click()
                page.get_by_label('Mois du pointage', exact=True).fill('2026-11')
                page.get_by_role('button', name='Régler', exact=True).click(); d = page.get_by_role('dialog')
                expect(d.get_by_label('Calculer la prime d’ancienneté', exact=True)).to_be_checked()
                d.get_by_label('Arrivée habituelle (facultatif)', exact=True).fill('08:00'); d.get_by_label('Départ habituel (facultatif)', exact=True).fill('18:00')
                d.get_by_label('Motif', exact=True).fill('Choix fictif'); d.get_by_role('button', name='Enregistrer le réglage', exact=True).click()
                expect(page.get_by_role('region', name='Durée du travail et ancienneté')).to_contain_text('calculée automatiquement')
                page.get_by_role('button', name='Cas particulier d’ancienneté de Pointé FICTIF988', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Compter l’ancienneté depuis (facultatif)', exact=True).fill('2021-11-20'); d.get_by_label('Motif', exact=True).fill('Service antérieur fictif')
                d.get_by_role('button', name='Enregistrer le cas particulier', exact=True).click()
                expect(page.get_by_role('table', name='Pointage par salarié')).to_contain_text('Prime de 10 %')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.screenshot(path=str(PREUVES / f'pointage988_liste_{largeur}.png'), full_page=True)
                page.get_by_role('button', name='Ouvrir le pointage de Pointé FICTIF988', exact=True).click()
                page.get_by_role('button', name='Remplir les jours vides', exact=True).click()
                expect(page.get_by_label('Arrivée le 02/11/2026', exact=True)).to_have_value('08:00')
                expect(page.get_by_label('Arrivée le 08/11/2026', exact=True)).to_have_value('')          # dimanche
                page.get_by_label('Jour férié le 06/11/2026', exact=True).check()
                for n in ('Arrivée', 'Pause', 'Reprise', 'Départ'):
                    page.get_by_label(f'{n} le 06/11/2026', exact=True).fill('')
                page.get_by_label('Arrivée le 10/11/2026', exact=True).fill('08:20')
                page.get_by_label('Pause le 11/11/2026', exact=True).fill('')
                page.get_by_role('button', name='Enregistrer le pointage', exact=True).click()
                expect(page.get_by_role('alert')).to_contain_text('Horaires incomplets le 11/11/2026')
                page.get_by_label('Pause le 11/11/2026', exact=True).fill('12:00')
                page.get_by_role('button', name='Enregistrer le pointage', exact=True).click()
                payer = page.get_by_role('region', name='Heures à payer en plus')
                # Semaines : 3,33 h (férié), 48 h - 20 min = 3,67 h, 4 h, 4 h.
                expect(payer).to_contain_text('Jour, +25 % : 15 h')
                expect(page.get_by_role('region', name='Résumé du mois')).to_contain_text('Retards : 20 min')
                payer.screenshot(path=str(PREUVES / f'pointage988_{largeur}.png'))
                page.get_by_role('region', name='Heures par jour').screenshot(path=str(PREUVES / f'jours988_{largeur}.png'))
                page.get_by_role('button', name='Approuver le pointage', exact=True).click(); d = page.get_by_role('dialog')
                expect(d).to_contain_text('Jour, +25 % : 15 h'); d.get_by_label('Motif de la décision', exact=True).fill('Accord'); d.get_by_role('button', name='Approuver', exact=True).click()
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
                expect(resultat).to_contain_text("Prime d'ancienneté 10 %")
                assert 'prime d’ancienneté' in dialogues[-1]
                page.screenshot(path=str(PREUVES / f'paie988_{largeur}.png'), full_page=True)
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        b = ok(api.get(f'{B}/bulletins/{ok(api.get(B + "/bulletins", params={"annee": 2026}))["elements"][0]["id"]}'))['contenu']
        # 9 000,10 × 12 / 2 288 = 47,2033 ; × 1,25 × 15 = 885,06. Prime : 10 % × 9 885,16 = 988,52.
        assert b['gains'] == [{'libelle': 'Salaire de base', 'montant': '9000.10'}, {'libelle': 'Heures supplémentaires +25 % : 15 h', 'montant': '885.06'},
                              {'libelle': "Prime d'ancienneté 10 %", 'montant': '988.52'}] and b['brut'] == '10873.68'
        # CNSS plafonnée à 6 000 : 31,20 + 237,60 ; AMO 2,26 % × 10 873,68 = 245,75.
        assert b['cotisations_salariales'] == '514.55' and b['brut_imposable'] == '10873.68', b
        assert next(x for x in b['cotisations'] if x['code'] == 'TAXE_FORMATION_PRO')['patronal'] == '173.98'
        assert ok(api.get(P, params={'periode': '2026-11-01'}))['elements'][0]['employe_id'] == eid
    finally:
        api.close()
