"""987 — absences dans le navigateur, puis paie d'un mois incomplet. PG nonce, données fictives."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import pytest
from sqlalchemy import text
from browser_support import chromium_executable
from test_paie987_absences_isole import application, application132, A
from test_e2e_paie976_paie_un_clic_isole import (
    application131, application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, salarie, client, connexion, observer, ok, grant, activer, CAPS, V, S, B, dec)
from test_personnel986_fiche_documents_isole import SENS
from test_personnel_workflow877_isole import W, creation, soumettre, approuver, proposition

PREUVES = Path(__file__).resolve().parents[1] / '.codex-tests'


def entre_le_16(eq):
    e = ok(eq['a'].post(W, json=creation('N987', nom='Nouveau FICTIF987', date_embauche='2026-11-16', personnes_charge_ir=0)), 201); eid = e['employe_id']
    soumettre(eq['a'], e['demande']['id'], 0); approuver(eq, e['demande']['id'], 0)
    c = proposition(eq, eid, 1, 'CONTRAT', {'type_contrat': 'CDI', 'date_effet': '2026-11-16', 'date_debut': '2026-11-16', 'reference_justificatif': 'C987'})
    soumettre(eq['a'], c['id'], 1); approuver(eq, c['id'], 1); cid = ok(eq['a'].get(f'{W}/{eid}?au=2026-11-16'))['contrat']['id']
    r = proposition(eq, eid, 2, 'REMUNERATION', {'contrat_version_id': cid, 'montant': '9000.10', 'date_effet': '2026-11-16', 'periodicite': 'mensuelle', 'reference_justificatif': 'R987'})
    soumettre(eq['a'], r['id'], 2); approuver(eq, r['id'], 2)
    return eid


@pytest.mark.parametrize('largeur', [1440, 390])
def test_987_absence_puis_paie(application, largeur):
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, SENS, 'personnel.valider_regles_paie'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE987'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        absent = salarie(eq, 'P987', 'Absent FICTIF987', personnes_charge_ir=0); nouveau = entre_le_16(eq)
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': largeur, 'height': 1000}); page.set_default_timeout(30000)
                dialogues = []; page.on('dialog', lambda d: (dialogues.append(d.message), d.accept()))
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                page.goto(app['web_url'] + '/personnel-paie/personnel')
                page.get_by_role('link', name='Congés & absences', exact=True).click()
                page.get_by_role('button', name='Ajouter une absence', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Salarié', exact=True).select_option(str(absent))
                d.get_by_label('Type d’absence', exact=True).select_option('MALADIE')
                expect(d.get_by_label('Payée par l’employeur', exact=True)).not_to_be_checked()
                d.get_by_label('Premier jour d’absence', exact=True).fill('2026-11-09'); d.get_by_label('Dernier jour d’absence', exact=True).fill('2026-11-11')
                d.get_by_label('Motif', exact=True).fill('Certificat fictif'); d.get_by_role('button', name='Enregistrer l’absence', exact=True).click()
                ligne = page.get_by_role('table', name='Liste des absences').locator('tbody tr')
                expect(ligne).to_contain_text('À décider')
                page.get_by_role('button', name='Approuver l’absence de Absent FICTIF987 du 09/11/2026', exact=True).click(); d = page.get_by_role('dialog')
                d.get_by_label('Motif de la décision', exact=True).fill('Accord'); d.get_by_role('button', name='Approuver', exact=True).click()
                expect(ligne).to_contain_text('Approuvée')
                page.get_by_role('button', name='Solde de départ de Absent FICTIF987', exact=True).click(); d = page.get_by_role('dialog')
                expect(d.get_by_label('Date de départ', exact=True)).to_have_value('2025-12-15')
                d.get_by_label('Motif', exact=True).fill('Entrée'); d.get_by_role('button', name='Enregistrer le solde', exact=True).click()
                expect(page.get_by_role('table', name='Soldes de congés par salarié')).to_contain_text('au 15/12/2025')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                page.screenshot(path=str(PREUVES / f'absences987_{largeur}.png'), full_page=True)
                page.goto(app['web_url'] + '/personnel-paie/charges-sociales')
                page.get_by_role('button', name='Charger le modèle CNSS (à vérifier)', exact=True).click()
                expect(page.locator('[data-notification="succes"]')).to_contain_text('6 cotisation(s) proposée(s)')
                expect(page.get_by_role('button', name='Ajouter la taxe de formation professionnelle', exact=True)).to_have_count(0)
                with app['engine'].connect() as db:
                    ids = db.scalars(text("SELECT id FROM paie_branche_sociale_versions WHERE societe_id=:s AND statut='PROPOSEE'"), {'s': me['societe_id']}).all()
                for i in ids:
                    ok(api.post(f'{S}/versions/{i}/approuver', json=dec(verification_reglementaire_confirmee=True)))
                page.goto(app['web_url'] + '/personnel-paie/paie-du-mois'); page.get_by_label('Mois de paie', exact=True).fill('2026-11')
                page.get_by_role('button', name='Calculer la paie du mois', exact=True).click()
                resultat = page.get_by_role('region', name='Résultat du calcul du mois')
                expect(resultat).to_contain_text('Bulletins établis : 2', timeout=60000)
                expect(resultat.locator('tbody tr').filter(has_text='Absent FICTIF987')).to_contain_text('23/26')
                expect(resultat.locator('tbody tr').filter(has_text='Nouveau FICTIF987')).to_contain_text('14/26')
                assert '1/26 du salaire de base' in dialogues[-1]
                page.screenshot(path=str(PREUVES / f'paie987_{largeur}.png'), full_page=True)
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        bulletins = {x['employe_id']: ok(api.get(f'{B}/bulletins/{x["id"]}'))['contenu'] for x in ok(api.get(B + '/bulletins', params={'annee': 2026}))['elements']}
        n, a = bulletins[nouveau], bulletins[absent]
        assert n['gains'][0] == {'libelle': 'Salaire de base (14/26 jours)', 'montant': '4846.21'} and a['gains'][0]['montant'] == '7961.63'
        # CNSS sur 4 846,21 : 25,20 + 191,91 ; AMO 109,52. Taxe de formation : 1,6 % = 77,54.
        assert n['cotisations_salariales'] == '326.63', n
        assert next(x for x in n['cotisations'] if x['code'] == 'TAXE_FORMATION_PRO')['patronal'] == '77.54'
    finally:
        api.close()


def test_987_taxe_ajoutee_ensuite_et_mois_entierement_absent(application):
    """Société déjà paramétrée : la taxe manquante s'ajoute seule ; un mois sans jour payé et une sortie restent calculables."""
    from test_paie897_social_isole import contenu
    from test_paie909_bases_isole import preuve
    app = application; api, email, secret = client(app)
    try:
        me = ok(api.get('/api/auth/me')); activer(api)
        for cap in {*CAPS, SENS, 'personnel.valider_regles_paie'}:
            grant(api, me['id'], cap)
        ok(api.post(V, json={'active': True, 'motif': 'Petite entreprise FICTIVE987'}))
        eq = {'a': api, 'b': api, 'sid': me['societe_id']}
        absent = salarie(eq, 'P987B', 'Absent tout le mois FICTIF987', personnes_charge_ir=0)
        sorti = salarie(eq, 'P987C', 'Sorti FICTIF987', personnes_charge_ir=0)
        rev = ok(api.get(f'{W}/{sorti}'))['revision']
        x = proposition(eq, sorti, rev, 'SORTIE', {'date_sortie': '2026-11-14', 'reference_justificatif': 'S987', 'motif_sortie': 'Fin fictive'})
        soumettre(api, x['id'], rev); approuver(eq, x['id'], rev)
        a = ok(api.post(A, json={'employe_id': absent, 'type_absence': 'CONGE_SANS_SOLDE', 'remuneree': False, 'date_debut': '2026-11-01', 'date_fin': '2026-11-30', 'motif': 'Fictif'}), 201)
        ok(api.post(f'{A}/{a["id"]}/approuver', json={'motif': 'Accord'}))
        e = ok(api.post(S, json={'code': 'CNSS_EXISTANTE', 'regime': 'CNSS', 'contenu': contenu(deductibilite_ir=preuve('DEDUCTIBLE')), 'motif': 'Existant fictif'}), 201)
        ok(api.post(f'{S}/versions/{e["id"]}/approuver', json=dec(verification_reglementaire_confirmee=True)))
        with sync_playwright() as p:
            nav = p.chromium.launch(executable_path=chromium_executable(), headless=True)
            try:
                page = nav.new_page(viewport={'width': 1440, 'height': 1000}); page.set_default_timeout(30000); page.on('dialog', lambda d: d.accept())
                erreurs, serveur = observer(page, app['api_url']); connexion(page, app['web_url'], email, secret)
                page.goto(app['web_url'] + '/personnel-paie/charges-sociales')
                bouton = page.get_by_role('button', name='Ajouter la taxe de formation professionnelle', exact=True); bouton.click()
                expect(page.get_by_role('region', name='Branche CNSS TAXE_FORMATION_PRO', exact=True)).to_be_visible(); expect(bouton).to_have_count(0)
                assert not erreurs and not serveur, (erreurs, serveur)
            finally:
                nav.close()
        calculer = lambda: {x['employe_id']: x for x in ok(api.post(B + '/calculer-mois', json={'periode': '2026-11-01', 'hypotheses_confirmees': True}))['salaries']}
        assert 'Branche TAXE_FORMATION_PRO : version approuvée absente' in calculer()[sorti]['raison']
        with app['engine'].connect() as db:
            i = db.scalar(text("SELECT v.id FROM paie_branche_sociale_versions v JOIN paie_branches_sociales b ON b.id=v.branche_id WHERE v.societe_id=:s AND b.code='TAXE_FORMATION_PRO'"), {'s': me['societe_id']})
        ok(api.post(f'{S}/versions/{i}/approuver', json=dec(verification_reglementaire_confirmee=True)))
        r = calculer()
        assert (r[absent]['statut'], r[absent]['jours_payes'], r[absent]['net_a_payer']) == ('etabli', '0', '0.00'), r[absent]
        assert (r[sorti]['statut'], r[sorti]['jours_payes']) == ('etabli', '13') and 'art. 251' in r[sorti]['avertissement'], r[sorti]
        ok(api.post(f'{A}/{a["id"]}/annuler', json={'motif': 'Trop tard'}), 409)
    finally:
        api.close()
