"""989 — photo, organigramme et candidature dans le navigateur. PG nonce, données fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import pytest
from browser_support import chromium_executable
from test_personnel989_candidatures_isole import application, application136, application135, application132, image, config, PDF, W, K, O
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, salarie, client, connexion, observer, ok, grant, activer, CAPS, V)

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.mark.parametrize('largeur', [1440, 390])
def test_989_photo_organigramme_candidature(application, largeur):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.lire_identifiants_sensibles'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE989'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        noms = ['Directrice FICTIVE989', 'Chef Atelier FICTIF989', 'Ouvrier Un FICTIF989', 'Ouvrier Deux FICTIF989', 'Assistante FICTIVE989']
        ids = [salarie(eq, f'S989{i}', n, personnes_charge_ir=0) for i, n in enumerate(noms)]
        for e, r in ((1, 0), (2, 1), (3, 1)):
            ok(api.post(O, json={'employe_id': ids[e], 'responsable_id': ids[r]}))
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}); page.set_default_timeout(30000)
                page.on('dialog', lambda d: d.accept())
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                sans_debordement = lambda: page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.goto(f"{app['web_url']}/personnel-paie/personnel/{ids[0]}")
                page.get_by_label('Photo du salarié', exact=True).set_input_files({'name': 'p.jpg', 'mimeType': 'image/jpeg', 'buffer': image(couleur='teal')})
                expect(page.get_by_role('img', name='Photo de ' + noms[0])).to_be_visible()
                expect(page.get_by_role('button', name='Supprimer la photo', exact=True)).to_be_visible(); assert sans_debordement()
                page.screenshot(path=str(PREUVES / f'fiche989_{largeur}.png'))
                page.get_by_role('link', name='Organigramme', exact=True).click()
                orga = page.get_by_role('region', name='Organigramme')
                page.get_by_role('button', name='Choisir le responsable de ' + noms[4], exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Responsable direct', exact=True).select_option(str(ids[0])); d.get_by_role('button', name='Enregistrer', exact=True).click()
                expect(d).to_have_count(0); assert {s['employe_id']: s['responsable_id'] for s in ok(api.get(O))['salaries']}[ids[4]] == ids[0]
                page.get_by_role('button', name='Choisir le responsable de ' + noms[0], exact=True).click()
                expect(page.get_by_role('dialog').get_by_role('option')).to_have_count(1)            # toute son équipe est exclue
                page.get_by_role('dialog').get_by_role('button', name='Annuler', exact=True).click()
                expect(orga.locator('img')).to_have_count(1); assert sans_debordement()
                orga.screenshot(path=str(PREUVES / f'organigramme989_{largeur}.png'))
                page.get_by_role('link', name='Candidatures', exact=True).click()
                page.get_by_role('button', name='Ajouter une candidature', exact=True).last.click(); d = page.get_by_role('dialog')
                for k, v in {'Nom et prénom': 'Candidate FICTIVE989', 'Poste demandé': 'Comptable', 'Téléphone': '0600000989', 'Adresse': 'Rue fictive', 'Niveau d’études': 'Bac + 3',
                             'Formation (en bref)': 'Licence de gestion', 'Expérience (en bref)': 'Deux ans en cabinet'}.items():
                    d.get_by_label(k, exact=True).fill(v)
                d.get_by_label('Le candidat sait que', exact=False).check()
                page.screenshot(path=str(PREUVES / f'saisie989_{largeur}.png'))
                d.get_by_role('button', name='Enregistrer', exact=True).click()
                expect(page.get_by_role('region', name='Candidature', exact=True)).to_contain_text('Licence de gestion')
                expect(page.get_by_role('button', name='Ajouter un document', exact=True)).to_be_disabled()
                config(api); page.get_by_role('button', name='← Toutes les candidatures', exact=True).click()
                page.get_by_role('button', name='Ouvrir la candidature de Candidate FICTIVE989', exact=True).click()
                page.get_by_role('button', name='Ajouter un document', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Fichier PDF, JPEG ou PNG', exact=True).set_input_files({'name': 'cv.pdf', 'mimeType': 'application/pdf', 'buffer': PDF})
                d.get_by_role('button', name='Ajouter', exact=True).click()
                with page.expect_download() as t:
                    page.get_by_role('button', name='Télécharger CV', exact=False).click()
                assert Path(t.value.path()).read_bytes() == PDF
                page.get_by_role('button', name='Modifier', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Statut', exact=True).select_option('RETENUE'); d.get_by_role('button', name='Enregistrer', exact=True).click()
                expect(page.get_by_role('button', name='Créer le salarié', exact=True)).to_be_visible(); assert sans_debordement()
                page.screenshot(path=str(PREUVES / f'candidature989_{largeur}.png'))
                page.get_by_role('button', name='Créer le salarié', exact=True).click(); d = page.get_by_role('dialog')
                expect(d.get_by_label('Nom complet', exact=True)).to_have_value('Candidate FICTIVE989'); expect(d.get_by_label('Matricule', exact=True)).not_to_have_value('')
                d.get_by_label('Compte utilisateur du salarié', exact=True).select_option('sans'); d.get_by_label('Je confirme l’absence', exact=False).check()
                d.get_by_label('Référence du contrôle de rattachement', exact=True).fill('Contrôle fictif'); d.get_by_role('button', name='Créer le brouillon', exact=True).click()
                page.wait_for_url('**/personnel-paie/personnel/*'); expect(page.get_by_role('heading', name='Candidate FICTIVE989')).to_be_visible()
                assert ok(api.get(K))['elements'][0]['statut'] == 'EMBAUCHEE'
                page.goto(app['web_url'] + '/personnel-paie/candidatures')
                page.get_by_role('button', name='Ouvrir la candidature de Candidate FICTIVE989', exact=True).click()
                page.get_by_role('button', name='Supprimer la candidature', exact=True).click()
                expect(page.get_by_text('Aucune candidature', exact=True)).to_be_visible()
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        assert ok(api.get(W))['total'] == 6
    finally:
        api.close()
