"""1000 — salaire sous le minimum légal signalé dans la paie du mois, sans bloquer. PG nonce, données fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import pytest
from sqlalchemy import text
from browser_support import chromium_executable
from test_paie988_pointage_isole import application as application136, application135, application132, P, reglage
from test_paie990_temps_isole import application, salarie
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, client, connexion, observer, ok, grant, activer, CAPS, V, S, B, dec)

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.mark.parametrize('largeur,agricole', [(1440, False), (390, True)])
def test_1000_salaire_minimum(application, largeur, agricole):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.valider_regles_paie', 'personnel.lire_identifiants_sensibles'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE1000'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}; t = str(largeur)
        # Hors agriculture : 3 416,75 DH par mois. Agriculture : 26 × 97,44 = 2 533,44 DH.
        juste, bas = ('2533.44', '2500.00') if agricole else ('3416.75', '3000.00')
        conforme = salarie(eq, 'C' + t, juste, 'mensuelle'); sous = salarie(eq, 'S' + t, bas, 'mensuelle')
        if agricole:
            ok(api.post(P + '/reglages', json=reglage(anciennete=False, agricole=True)), 201)
        with app['engine'].begin() as db:
            db.execute(text('UPDATE employes SET personnes_charge_ir=0 WHERE societe_id=:s'), {'s': me['societe_id']})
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
                page.goto(app['web_url'] + '/personnel-paie/paie-du-mois'); page.get_by_label('Mois de paie', exact=True).fill('2026-11')
                resultat = page.get_by_role('region', name='Résultat du calcul du mois')
                attendu = 'Il manque 33,44 DH' if agricole else 'Il manque 416,75 DH'
                for etat in ('Bulletin établi', 'Déjà établi'):              # l'alerte reste visible quand on relance le calcul
                    page.get_by_role('button', name='Calculer la paie du mois', exact=True).click()
                    ligne = resultat.locator('tbody tr').filter(has_text='S' + t); expect(ligne).to_contain_text(etat, timeout=60000)
                    expect(ligne).to_contain_text(attendu); expect(ligne).to_contain_text('97,44 DH la journée' if agricole else "17,92 DH l'heure")
                    expect(resultat).to_contain_text('sous le minimum légal : 1')
                    expect(resultat.locator('tbody tr').filter(has_text='C' + t)).not_to_contain_text('minimum légal')
                assert 'sous le minimum légal (SMIG' in dialogues[-1]
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.screenshot(path=str(PREUVES / f'smig1000_{largeur}.png'), full_page=True)
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        r = ok(api.post(B + '/calculer-mois', json={'periode': '2026-11-01', 'hypotheses_confirmees': True}))
        x = {e['employe_id']: e for e in r['salaries']}
        assert (r['deja_etablis'], r['bloques'], r['sous_minimum'], x[conforme]['salaire_minimum']) == (2, 0, 1, None)
        assert (x[sous]['salaire_minimum']['etat'], x[sous]['salaire_minimum']['manque']) == ('SOUS_MINIMUM', '33.44' if agricole else '416.75')
        # Le bulletin suit le contrat : HisabPro signale, il ne change pas le salaire.
        assert ok(api.get(f"{B}/bulletins/{x[sous]['bulletin_id']}"))['contenu']['brut'] == bas
    finally:
        api.close()
