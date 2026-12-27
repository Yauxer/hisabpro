"""986 — fiche complète et documents RH dans le navigateur, une seule personne gère. Données fictives."""
from io import BytesIO
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader
import pytest
from browser_support import chromium_executable
from test_paie974_validation_unique_isole import application as application132, application131, V
from test_paie968_bulletins_isole import (
    application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885)
from test_paie919_rattachement_isole import ok, grant, activer, CAPS
from test_ras_lecture_conservation import client
from test_personnel_workflow877_isole import W
from test_e2e_administration_isole import connexion, observer
from test_personnel986_fiche_documents_isole import installer

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


@pytest.fixture(scope='module')
def application(application132):
    installer(application132)
    yield application132


@pytest.mark.parametrize('largeur', [1440, 390])
def test_986_seul_cree_approuve_et_imprime(application, largeur):
    api, email, secret = client(application)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, 'personnel.lire_identifiants_sensibles'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE986'}))
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}, accept_downloads=True); page.set_default_timeout(15000)
                erreurs, serveur = observer(page, application['api_url']); connexion(page, application['web_url'], email, secret)
                page.goto(application['web_url'] + '/personnel-paie/personnel')
                page.get_by_role('button', name='Créer un salarié', exact=True).click(); d = page.get_by_role('dialog')
                expect(d.get_by_label('Matricule', exact=True)).to_have_value(__import__('re').compile(r'^SAL-\d{4}-0001$'))
                d.get_by_label('Nom complet', exact=True).fill('Salariée Interface986'); d.get_by_label('Poste', exact=True).fill('Caissière')
                d.get_by_text('Coordonnées et informations personnelles (facultatif)', exact=True).click()
                d.get_by_label('Civilité', exact=True).select_option('MME')
                for k, v in {'CIN': 'FICTIF986', 'Date de naissance': '1990-03-01', 'Adresse': '1 rue Fictive', 'Service / département': 'Magasin',
                             'Date d’entrée connue': '2020-01-15'}.items():
                    d.get_by_label(k, exact=True).fill(v)
                d.get_by_label('Compte utilisateur du salarié', exact=True).select_option('sans')
                d.get_by_label('Je confirme l’absence de compte utilisateur pour ce salarié.', exact=True).check()
                d.get_by_label('Référence du contrôle de rattachement', exact=True).fill('REF986'); d.get_by_label('Motif de création ou de reprise', exact=True).fill('Création fictive')
                d.get_by_role('button', name='Créer le brouillon', exact=True).click()
                expect(page.get_by_role('heading', name='Salariée Interface986', exact=True)).to_be_visible()

                def decider():
                    i = ok(api.get(W + '/demandes'))['elements'][0]['id']
                    page.get_by_role('button', name=f'Consulter la demande {i}', exact=True).click(); d = page.get_by_role('dialog')
                    d.get_by_role('button', name='Préparer la soumission', exact=True).click(); d.get_by_label('Motif de soumission', exact=True).fill('Soumission')
                    d.get_by_role('button', name='Soumettre', exact=True).click(); expect(d).to_have_count(0)
                    # Régression : seul, l'auteur approuve depuis l'écran.
                    page.get_by_role('button', name=f'Consulter la demande {i}', exact=True).click(); d = page.get_by_role('dialog')
                    expect(d.get_by_text('La décision doit être prise', exact=False)).to_have_count(0)
                    d.get_by_role('button', name='Approuver', exact=True).click(); d.get_by_label('Motif de la décision', exact=True).fill('Vérifié')
                    d.get_by_role('button', name='Confirmer l’approbation', exact=True).click(); expect(d).to_have_count(0)
                decider()
                docs = page.get_by_role('region', name='Documents à imprimer')
                expect(docs.get_by_text('À compléter dans le dossier : contrat approuvé.', exact=True).first).to_be_visible()
                page.get_by_role('button', name='Proposer une modification', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Nature de la proposition', exact=True).select_option('CONTRAT')
                for k, v in {'Type de contrat': 'CDI', 'Début du contrat': '2020-01-15', 'Date d’effet': '2020-01-15', 'Référence du justificatif': 'C986', 'Motif de la proposition': 'Contrat'}.items():
                    d.get_by_label(k, exact=True).fill(v)
                d.get_by_role('button', name='Enregistrer la proposition', exact=True).click(); expect(d).to_have_count(0); decider()
                docs.get_by_role('button', name='Préparer : Attestation de travail', exact=True).click(); d = page.get_by_role('dialog')
                for k, v in {'Signataire': 'Gérant Fictif', 'Qualité du signataire': 'Gérant', 'Fait à': 'Ville Test'}.items():
                    d.get_by_label(k, exact=True).fill(v)
                page.screenshot(path=str(PREUVES / f'personnel986_{largeur}_document.png'))
                with page.expect_download() as dl:
                    d.get_by_role('button', name='Télécharger le PDF', exact=True).click()
                contenu = Path(dl.value.path()).read_bytes()
                assert 'Interface986' in PdfReader(BytesIO(contenu)).pages[0].extract_text(); expect(d).to_have_count(0)
                page.screenshot(path=str(PREUVES / f'personnel986_{largeur}_fiche.png'))
                page.get_by_role('link', name='← Tous les salariés', exact=True).click()
                expect(page.get_by_role('group', name='Effectif')).to_contain_text('Salariés actifs1')
                page.get_by_label('Service', exact=True).select_option('Magasin'); expect(page.get_by_role('link', name='Consulter Salariée Interface986')).to_be_visible()
                page.screenshot(path=str(PREUVES / f'personnel986_{largeur}_liste.png'))
                with page.expect_download() as dl:
                    page.get_by_role('button', name='Exporter en Excel', exact=True).click()
                assert dl.value.suggested_filename.endswith('.xlsx')
                page.get_by_label('Contrat', exact=True).select_option('CDD'); expect(page.get_by_text('Aucun salarié ne correspond à cette recherche.', exact=True)).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
    finally:
        api.close()
