"""993 — prime de retraite avec impôt étalé, et départ volontaire, dans le navigateur. PG nonce, données fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import pytest
from sqlalchemy import text
from browser_support import chromium_executable
from test_paie991_fin_contrat_isole import application as application139, application138, application136, application135, application132, salarie, sortir, F
from test_paie992_regularisation_isole import application, situation, REPRISE, I
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, client, connexion, observer, ok, grant, activer, CAPS, V, S, B, dec)

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.mark.parametrize('largeur', [1440, 390])
def test_993_retraite_et_depart_volontaire(application, largeur):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.valider_regles_paie', 'personnel.lire_identifiants_sensibles'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE993'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        retraite = salarie(eq, 'R993', '9000.00', 'mensuelle'); depart = salarie(eq, 'D993', '9000.00', 'mensuelle')
        sortir(eq, retraite); sortir(eq, depart)
        with app['engine'].begin() as db:
            db.execute(text('UPDATE employes SET personnes_charge_ir=1 WHERE id IN (:i,:j)'), {'i': retraite, 'j': depart})
        s = {'motif': 'DEPART_VOLONTAIRE', 'categorie': 'EMPLOYE', 'jours_conge': '0', 'salaire_mensuel': '9000', 'salaire_moyen': '9000', 'indemnite_convenue': '50000'}
        assert api.post(F, json={'employe_id': depart, 'revision': 0, 'saisie': s}).status_code == 400
        f = ok(api.post(F, json={'employe_id': depart, 'revision': 0, 'saisie': {**s, 'indemnite_reference': 'Accord fictif', 'plafond_cnss': '37273.60'}}), 201)
        ok(api.post(f"{F}/{f['id']}/approuver", json={'motif': 'Accord', 'revision': f['revision']}))
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}); page.set_default_timeout(30000)
                page.on('dialog', lambda d: d.accept())
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                page.goto(app['web_url'] + '/personnel-paie/charges-sociales')
                page.get_by_role('button', name='Charger le modèle CNSS (à vérifier)', exact=True).click()
                expect(page.locator('[data-notification="succes"]')).to_contain_text('6 cotisation(s) proposée(s)')
                with app['engine'].connect() as db:
                    ids = db.scalars(text("SELECT id FROM paie_branche_sociale_versions WHERE societe_id=:s AND statut='PROPOSEE'"), {'s': me['societe_id']}).all()
                for i in ids:
                    ok(api.post(f'{S}/versions/{i}/approuver', json=dec(verification_reglementaire_confirmee=True)))
                page.goto(app['web_url'] + f'/personnel-paie/personnel/{retraite}')
                carte = page.get_by_role('region', name='Indemnités de fin de contrat')
                carte.get_by_role('button', name='Préparer les indemnités', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Motif de la fin du contrat', exact=True).select_option('RETRAITE'); d.get_by_label('Catégorie du salarié', exact=True).select_option('EMPLOYE')
                d.get_by_label('Jours de congé non pris', exact=True).fill('0'); d.get_by_label('Prime prévue (MAD)', exact=True).fill('50000')
                d.get_by_label('Accord, contrat ou convention (référence)', exact=True).fill('Convention fictive')
                expect(d.get_by_label('Montant non soumis à la CNSS, au plus (MAD)', exact=True)).to_have_value('37273.60')
                d.get_by_label('Mon comptable a calculé l’impôt de la prime étalé sur quatre ans', exact=True).check()
                d.get_by_label('Impôt de la prime (MAD)', exact=True).fill('6000'); d.get_by_label('Calcul fourni par', exact=True).fill('Cabinet fictif')
                expect(d.get_by_role('status')).to_contain_text('montant fourni')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'); d.screenshot(path=str(PREUVES / f'saisie993_{largeur}.png'))
                d.get_by_role('button', name='Enregistrer les indemnités', exact=True).click()
                carte.get_by_role('button', name='Modifier les indemnités', exact=True).click(); d = page.get_by_role('dialog')
                expect(d.get_by_label('Impôt de la prime (MAD)', exact=True)).to_have_value('6000'); d.get_by_role('button', name='Enregistrer les indemnités', exact=True).click()
                carte.get_by_role('button', name='Approuver les indemnités', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Motif de la décision', exact=True).fill('Accord'); d.get_by_role('button', name='Approuver', exact=True).click()
                expect(carte).to_contain_text('Approuvé')
                carte.screenshot(path=str(PREUVES / f'fiche993_{largeur}.png'))
                page.goto(app['web_url'] + '/personnel-paie/paie-du-mois'); page.get_by_label('Mois de paie', exact=True).fill('2026-11')
                expect(page.get_by_role('region', name='Impôt de l’année').locator('tbody tr')).to_have_count(2)
                bouton = page.get_by_role('button', name='Calculer la paie du mois', exact=True); bouton.click()
                resultat = page.get_by_role('region', name='Résultat du calcul du mois'); ligne = resultat.locator('tbody tr').filter(has_text='R993')
                expect(resultat).to_contain_text('à compléter : 1', timeout=60000); expect(ligne).to_contain_text('demande la régularisation')
                expect(resultat.locator('tbody tr').filter(has_text='D993')).to_contain_text('Bulletin établi')
                entree = ok(api.get(f'{F}/{retraite}'))['faits']['date_embauche'][:4]
                ok(api.post(I, json=situation(retraite, seul_employeur=True, reprise={**REPRISE, 'au': 10, 'brut_imposable': '90000.00', 'base_frais': '90000.00', 'cotisations': '4722.00', 'ir_retenu': '3722.30'})), 201)
                assert entree < '2026'
                bouton.click(); expect(ligne).to_contain_text('6000,00 DH pour la prime de retraite', timeout=60000)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.screenshot(path=str(PREUVES / f'paie993_{largeur}.png'), full_page=True)
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        b = {x['employe_id']: ok(api.get(f'{B}/bulletins/{x["id"]}'))['contenu'] for x in ok(api.get(B + '/bulletins', params={'periode': '2026-11-01'}))['elements']}
        r, v = b[retraite], b[depart]
        # Demi-mois 4 500 + 50 000 ; CNSS 4,48 % de 6 000 + AMO 2,26 % de 17 226,40 = 658,12.
        assert (r['brut'], r['brut_imposable'], r['cotisations_salariales']) == ('54500.00', '54500.00', '658.12'), r
        # Année : 94 500 − 5 380,12 − 23 625 = 65 494,88 → 65 500 ; impôt 3 100 − 600 + 6 000 = 8 500 ; − 3 722,30.
        assert (r['regularisation_ir']['impot_annuel'], r['ir_retenu'], r['net_a_payer']) == ('8500.00', '4777.70', '49064.18'), r
        assert (v['brut'], v['brut_imposable'], v['cotisations_salariales']) == ('54500.00', '4500.00', '658.12'), v
        etats = {x['employe_id']: x['etat'] for x in ok(api.get(I, params={'periode': '2026-11-01'}))['elements']}; assert etats == {retraite: 'FAIT', depart: 'SANS'}
    finally:
        api.close()
