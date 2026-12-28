"""991 — indemnités de fin de contrat, de la fiche au reçu, dans le navigateur. PG nonce, données fictives."""
from io import BytesIO
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader
import pytest
from sqlalchemy import text
from browser_support import chromium_executable
from test_paie990_temps_isole import application as application138, application136, application135, application132, salarie
from test_paie991_fin_contrat_isole import application, sortir, F
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, client, connexion, observer, ok, grant, activer, CAPS, V, S, B, dec)
from test_personnel_workflow877_isole import W, proposition, soumettre, approuver

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.mark.parametrize('largeur', [1440, 390])
def test_991_licenciement_de_la_fiche_au_recu(application, largeur):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.valider_regles_paie', 'personnel.lire_identifiants_sensibles'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE991'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        eid = salarie(eq, 'E991', '9000.00', 'mensuelle')
        rev = ok(api.get(f'{W}/{eid}'))['revision']
        x = proposition(eq, eid, rev, 'DOSSIER', {'nom': 'Salarié FICTIF990 E991', 'poste': 'Vendeur', 'civilite': 'M', 'cin': 'ZZ991', 'categorie': 'Employé'})
        soumettre(api, x['id'], rev); approuver(eq, x['id'], rev); sortir(eq, eid)
        with app['engine'].begin() as db:
            db.execute(text('UPDATE employes SET personnes_charge_ir=0 WHERE id=:i'), {'i': eid})
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}, accept_downloads=True); page.set_default_timeout(30000)
                page.on('dialog', lambda d: d.accept())
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                page.goto(app['web_url'] + f'/personnel-paie/personnel/{eid}')
                carte = page.get_by_role('region', name='Indemnités de fin de contrat'); expect(carte).to_contain_text('11 mois de présence')
                expect(page.get_by_role('button', name='Préparer : Reçu pour solde de tout compte', exact=True)).to_be_disabled()
                carte.get_by_role('button', name='Préparer les indemnités', exact=True).click(); d = page.get_by_role('dialog')
                expect(d.get_by_label('Catégorie du salarié', exact=True)).to_have_value('EMPLOYE')
                d.get_by_label('Motif de la fin du contrat', exact=True).select_option('LICENCIEMENT')
                d.get_by_label('Jours de congé non pris', exact=True).fill('10')
                d.get_by_label('Préavis', exact=True).select_option('ENTIER')
                expect(d.get_by_test_id('total-fin-contrat')).to_contain_text('393,01')
                d.get_by_label('Accord ou décision', exact=True).select_option('CONCILIATION')
                d.get_by_label('Référence de l’accord ou de la décision', exact=True).fill('PV fictif 991')
                expect(d.get_by_role('table')).to_contain_text('531,47')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                d.screenshot(path=str(PREUVES / f'saisie991_{largeur}.png'))
                d.get_by_role('button', name='Enregistrer les indemnités', exact=True).click()
                carte.get_by_role('button', name='Approuver les indemnités', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Motif de la décision', exact=True).fill('Accord'); d.get_by_role('button', name='Approuver', exact=True).click()
                expect(carte).to_contain_text('seront ajoutés au bulletin'); expect(carte).to_contain_text('Approuvé')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                carte.screenshot(path=str(PREUVES / f'fiche991_{largeur}.png'))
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
                expect(resultat).to_contain_text('Bulletins établis : 1', timeout=60000); expect(resultat).to_contain_text('À régulariser')
                page.goto(app['web_url'] + f'/personnel-paie/personnel/{eid}')
                expect(carte).to_contain_text('annulez d’abord le bulletin'); expect(carte.get_by_role('button')).to_have_count(0)
                page.get_by_role('button', name='Préparer : Reçu pour solde de tout compte', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Signataire', exact=True).fill('Gérant FICTIF'); d.get_by_label('Qualité du signataire', exact=True).fill('Gérant'); d.get_by_label('Fait à', exact=True).fill('Rabat')
                with page.expect_download() as t:
                    d.get_by_role('button', name='Télécharger le PDF', exact=True).click()
                fichier = PREUVES / f'recu991_{largeur}.pdf'; t.value.save_as(str(fichier))
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        b = ok(api.get(f'{B}/bulletins/{ok(api.get(B + "/bulletins", params={"annee": 2026}))["elements"][0]["id"]}'))['contenu']
        # 4 500 + 3 461,54 + 2 400 + 4 531,47 ; soumis sans l'indemnité de licenciement : 10 361,54.
        assert b['brut'] == '14893.01' and b['brut_imposable'] == '10361.54', b
        # CNSS 4,48 % de 6 000 = 268,80 ; AMO 2,26 % de 10 361,54 = 234,17.
        assert b['cotisations_salariales'] == '502.97', b
        # 25 % : revenu annuel estimé 9 000 × 12 + 5 861,54 = 113 861,54 ; frais 2 590,39 ; revenu net 7 268,18.
        assert b['rni'] == '7268.18', b
        pdf = PdfReader(BytesIO(fichier.read_bytes())); contenu = ' '.join(' '.join(x.extract_text() for x in pdf.pages).split())
        assert len(pdf.pages) == 1
        for m in ('POUR SOLDE DE TOUT COMPTE', 'Indemnité de licenciement', 'SOIXANTE (60) JOURS', 'lu et approuvé', 'deux exemplaires', 'Total net versé'):
            assert m in contenu, (m, contenu)
        r = api.post(F, json={'employe_id': eid, 'revision': 1, 'saisie': {'motif': 'DEMISSION', 'categorie': 'EMPLOYE', 'jours_conge': '1', 'salaire_mensuel': '1', 'salaire_moyen': '1'}})
        assert r.status_code == 409 and 'déjà établie' in r.json()['detail']
    finally:
        api.close()
