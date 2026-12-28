"""992 — impôt de l'année régularisé en décembre, dans le navigateur. PG nonce, données fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import pytest
from sqlalchemy import text
from browser_support import chromium_executable
from test_paie991_fin_contrat_isole import application as application139, application138, application136, application135, application132, salarie
from test_paie992_regularisation_isole import application, situation, REPRISE, I
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, client, connexion, observer, ok, grant, activer, CAPS, V, S, B, dec)

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.mark.parametrize('largeur', [1440, 390])
def test_992_decembre(application, largeur):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.valider_regles_paie', 'personnel.lire_identifiants_sensibles'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE992'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        annee = salarie(eq, 'A992', '9000.00', 'mensuelle'); recrue = salarie(eq, 'B992', '9000.00', 'mensuelle', entree='2026-09-01')
        with app['engine'].begin() as db:
            db.execute(text('UPDATE employes SET personnes_charge_ir=CASE WHEN id=:i THEN 1 ELSE 0 END WHERE id IN (:i,:j)'), {'i': annee, 'j': recrue})
        ok(api.post(I, json=situation(annee, reprise=REPRISE)), 201)
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}); page.set_default_timeout(30000)
                dialogues = []; page.on('dialog', lambda d: (dialogues.append(d.message), d.accept()))
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                page.goto(app['web_url'] + '/personnel-paie/charges-sociales')
                page.get_by_role('button', name='Charger le modèle CNSS (à vérifier)', exact=True).click()
                expect(page.locator('[data-notification="succes"]')).to_contain_text('6 cotisation(s) proposée(s)')
                with app['engine'].connect() as db:
                    ids = db.scalars(text("SELECT id FROM paie_branche_sociale_versions WHERE societe_id=:s AND statut='PROPOSEE'"), {'s': me['societe_id']}).all()
                for i in ids:
                    ok(api.post(f'{S}/versions/{i}/approuver', json=dec(verification_reglementaire_confirmee=True)))
                for m in (9, 10, 11):
                    r = ok(api.post(B + '/calculer-mois', json={'periode': f'2026-{m:02}-01', 'hypotheses_confirmees': True, 'regulariser_ir': True}))
                    assert r['etablis'] == 2, r
                endette = salarie(eq, 'C992', '9000.00', 'mensuelle')
                with app['engine'].begin() as db:
                    db.execute(text('UPDATE employes SET personnes_charge_ir=1 WHERE id=:i'), {'i': endette})
                ok(api.post(I, json=situation(endette, reprise={**REPRISE, 'au': 11, 'brut_imposable': '99000.00', 'base_frais': '99000.00', 'cotisations': '5194.20', 'ir_retenu': '3000.00'})), 201)
                ok(api.post(B + '/avances', json={'employe_id': endette, 'nature': 'PRET', 'date_octroi': '2026-12-01', 'montant': '8000.00', 'retenue_mensuelle': '8000.00',
                                                  'mode_versement': 'virement', 'motif': 'Prêt fictif'}), 201)
                page.goto(app['web_url'] + '/personnel-paie/paie-du-mois'); page.get_by_label('Mois de paie', exact=True).fill('2026-11')
                expect(page.get_by_role('list', name='Étapes de la paie du mois')).to_be_visible(); expect(page.get_by_role('region', name='Impôt de l’année')).to_have_count(0)
                page.get_by_label('Mois de paie', exact=True).fill('2026-12')
                carte = page.get_by_role('region', name='Impôt de l’année'); lignes = carte.locator('tbody tr')
                expect(lignes.filter(has_text='A992')).to_contain_text('Prêt'); expect(lignes.filter(has_text='A992')).to_contain_text('11 mois')
                expect(lignes.filter(has_text='B992')).to_contain_text('À confirmer')
                lignes.filter(has_text='B992').get_by_role('button').click(); d = page.get_by_role('dialog')
                d.get_by_label('Autre employeur dans l’année', exact=True).select_option('oui')
                d.get_by_label('Des salaires de 2026 ont été payés en dehors de HisabPro', exact=True).check()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'); d.screenshot(path=str(PREUVES / f'annee992_{largeur}.png'))
                d.get_by_label('Des salaires de 2026 ont été payés en dehors de HisabPro', exact=True).uncheck()
                d.get_by_label('Motif', exact=True).fill('Attestation fictive'); d.get_by_role('button', name='Enregistrer', exact=True).click()
                expect(lignes.filter(has_text='B992')).to_contain_text('Prêt')
                carte.screenshot(path=str(PREUVES / f'carte992_{largeur}.png'))
                page.get_by_role('button', name='Calculer la paie du mois', exact=True).click()
                resultat = page.get_by_role('region', name='Résultat du calcul du mois')
                expect(resultat).to_contain_text('Bulletins établis : 3', timeout=60000); assert 'impôt de l’année recalculé' in dialogues[-1]
                expect(resultat.locator('tbody tr').filter(has_text='A992')).to_contain_text('4468,00 DH dus')
                expect(resultat.locator('tbody tr').filter(has_text='B992')).to_contain_text('Trop retenu : 1266,69 DH')
                expect(lignes.filter(has_text='A992')).to_contain_text('Fait')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.screenshot(path=str(PREUVES / f'paie992_{largeur}.png'), full_page=True)
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        bulletins = {x['employe_id']: ok(api.get(f'{B}/bulletins/{x["id"]}')) for x in ok(api.get(B + '/bulletins', params={'periode': '2026-12-01'}))['elements']}
        a, b, c = (bulletins[i]['contenu'] for i in (annee, recrue, endette))
        # Mois habituel : (2 000 + 15 333,60 × 20 %) / 12 − 50 = 372,23 ; décembre : 4 468 − 11 × 372,23 = 373,47.
        assert (a['ir_propose'], a['ir_retenu'], a['net_a_payer']) == ('372.23', '373.47', '8154.33') and a['regularisation_ir']['deja_retenu'] == '4094.53', a
        assert (b['ir_propose'], b['ir_retenu'], b['net_a_payer']) == ('422.23', '0.00', '8527.80') and b['regularisation_ir']['trop_retenu'] == '1266.69', b
        # Impôt d'abord : 4 468 − 3 000 = 1 468 ; prêt limité à 9 000 − 472,20 − 1 468 = 7 059,80.
        assert (c['ir_retenu'], c['total_avances'], c['net_a_payer'], c['regularisation_ir']['reste_a_retenir']) == ('1468.00', '7059.80', '0.00', '0.00'), c
        r = api.post(I, json=situation(recrue)); assert r.status_code == 409 and 'déjà régularisé' in r.json()['detail']
        nov = next(x for x in ok(api.get(B + '/bulletins', params={'periode': '2026-11-01'}))['elements'] if x['employe_id'] == recrue)
        ok(api.post(f'{B}/bulletins/{nov["id"]}/annuler', json={'motif': 'Erreur fictive'}))
        etats = {x['employe_id']: x['etat'] for x in ok(api.get(I, params={'periode': '2026-12-01'}))['elements']}
        assert etats == {annee: 'FAIT', recrue: 'A_REFAIRE', endette: 'FAIT'}
    finally:
        api.close()
