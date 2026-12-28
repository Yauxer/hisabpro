"""986 — fiche salarié complète, liste filtrée et documents RH. PostgreSQL nonce, données fictives."""
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
import pytest
from pypdf import PdfReader
from sqlalchemy import text
from test_personnel879_donnees_isole import application as application108
from test_personnel_workflow877_isole import (
    application as application107, application875, application873, application093, application092, application091, application090,
    application089, application087, migration, equipe, creation, decision, soumettre, approuver, proposition, ok, grant, comptabilite, W)
from postgres_isole import verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables

R = Path(__file__).resolve().parents[1]
SENS = 'personnel.lire_identifiants_sensibles'
FICHE = {'civilite': 'MME', 'cin': 'FICTIF986', 'date_naissance': '1990-03-01', 'lieu_naissance': 'Ville Fictive', 'nationalite': 'Marocaine',
         'adresse': '1 rue Fictive', 'ville': 'Ville Test', 'service': 'Atelier', 'categorie': 'Employé', 'qualification': 'Échelon 2'}
SIGN = {'signataire': 'Gérant Fictif', 'qualite': 'Gérant', 'lieu': 'Ville Test', 'date_document': date.today().isoformat()}


def installer(app):
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            cur.execute((R / 'hisabpro-backend/134_personnel_fiche_complete.sql').read_text(encoding='utf8'))
    finally:
        raw.close()


@pytest.fixture(scope='module')
def application(application108):
    yield application108


def droits(eq):
    for u in (eq['uid'], eq['bid']):
        grant(eq['a'], u, SENS)


def deposer(eq, eid, rev, nature, contenu):
    p = proposition(eq, eid, rev, nature, contenu); soumettre(eq['a'], p['id'], rev); approuver(eq, p['id'], rev)


def salarie(eq, m, type_contrat='CDI', date_fin=None, **fiche):
    e = ok(eq['a'].post(W, json=creation(m, nom='Salariée Fictive ' + m, date_embauche='2020-01-15', numero_cnss='CNSS-F986', **fiche)), 201)
    soumettre(eq['a'], e['demande']['id'], 0); approuver(eq, e['demande']['id'], 0); eid = e['employe_id']
    deposer(eq, eid, 1, 'CONTRAT', {'type_contrat': type_contrat, 'date_effet': '2020-01-15', 'date_debut': '2020-01-15', 'date_fin': date_fin, 'reference_justificatif': 'C986'})
    cid = ok(eq['a'].get(f'{W}/{eid}'))['contrat']['id']
    deposer(eq, eid, 2, 'REMUNERATION', {'contrat_version_id': cid, 'montant': '6000.50', 'date_effet': '2020-01-15', 'periodicite': 'mensuelle', 'reference_justificatif': 'R986'})
    return eid


def pdf(r):
    assert r.status_code == 200, r.text
    assert r.headers['content-type'] == 'application/pdf' and r.headers['cache-control'] == 'no-store'
    return ' '.join(' '.join(p.extract_text() for p in PdfReader(BytesIO(r.content)).pages).split())


# Doit rester le premier test : la migration n'est pas encore installée.
def test_986_sans_migration_l_existant_fonctionne_et_la_fiche_est_refusee(application, equipe):
    eq = equipe; droits(eq)
    assert ok(eq['a'].get(W))['services'] == []
    e = ok(eq['a'].post(W, json=creation('AVANT986')), 201)
    assert ok(eq['a'].get(f'{W}/{e["employe_id"]}'))['fiche']['cin'] is None
    assert eq['a'].post(W, json=creation('AVANT986B', **FICHE)).status_code == 503
    avant = empreintes_tables(application['engine'])
    installer(application); installer(application)  # rejouable
    apres = empreintes_tables(application['engine'])
    assert all(apres[t] == h for t, h in avant.items())


def test_986_fiche_appliquee_apres_approbation_et_masquee(application, equipe):
    eq = equipe; a, l = eq['a'], eq['l']
    assert a.post(W, json=creation('F986', **FICHE)).status_code == 403  # sans habilitation sensible
    droits(eq)
    e = ok(a.post(W, json=creation('F986', **FICHE)), 201); eid = e['employe_id']; i = e['demande']['id']
    assert ok(a.get(f'{W}/{eid}'))['fiche']['cin'] is None
    soumettre(a, i, 0); approuver(eq, i, 0)
    assert ok(a.get(f'{W}/{eid}'))['fiche'] == FICHE
    vu = ok(l.get(f'{W}/{eid}'))
    assert vu['fiche_masquee'] and vu['fiche']['service'] == 'Atelier' and vu['fiche']['cin'] is None
    grant(a, eq['lid'], 'personnel.audit_lire')
    for chemin in [W, f'{W}/{eid}', f'{W}/demandes', f'{W}/demandes/{i}', f'{W}/{eid}/historique', f'{W}?recherche=FICTIF986']:
        r = l.get(chemin); assert r.status_code == 200 and 'FICTIF986' not in r.text and '1 rue Fictive' not in r.text, chemin
    # Une modification partielle ne vide pas les autres champs.
    deposer(eq, eid, 1, 'DOSSIER', {'nom': 'Salariée Fictive F986', 'poste': 'Poste fictif', 'service': 'Bureau'})
    assert ok(a.get(f'{W}/{eid}'))['fiche'] == {**FICHE, 'service': 'Bureau'}


@pytest.mark.parametrize('champ', [{'civilite': 'X'}, {'cin': 'X' * 21}, {'date_naissance': '2999-01-01'}, {'date_naissance': 'hier'}])
def test_986_valeurs_incorrectes_refusees(equipe, champ):
    droits(equipe)
    assert equipe['a'].post(W, json=creation('BAD986', **champ)).status_code == 422


def test_986_liste_filtres_effectif_et_matricule(application, equipe):
    eq = equipe; a = eq['a']; droits(eq)
    e1 = salarie(eq, f'SAL-{date.today().year}-0007', **FICHE)
    salarie(eq, 'CDD986', 'CDD', **{**FICHE, 'cin': 'AUTRE986', 'service': 'Magasin'})
    r = ok(a.get(W)); assert r['services'] == ['Atelier', 'Magasin']
    assert r['synthese'] == {'total': 2, 'actifs': 2, 'a_valider': 0, 'sorties_mois': 0, 'masse_mensuelle': '12001.00'}
    ids = lambda **p: [x['employe_id'] for x in ok(a.get(W, params=p))['elements']]
    assert ids(service='Atelier') == ids(contrat='cdi') == ids(recherche='fictif986') == [e1]
    assert ids(service='Atelier', contrat='CDD') == []
    assert ok(eq['l'].get(W))['synthese']['masse_mensuelle'] is None
    assert ok(a.get(W + '/options'))['matricule_suggere'] == f'SAL-{date.today().year}-0008'


def test_986_attestations_et_contrat(application, equipe):
    eq = equipe; a = eq['a']; droits(eq); eid = salarie(eq, 'DOC986', **FICHE); avant = comptabilite(application, eq['sid'])
    D = f'{W}/{eid}/documents'
    o = ok(a.get(D)); blocs = {x['type']: x['blocage'] for x in o['documents']}
    assert [k for k, v in blocs.items() if v] == ['certificat_travail', 'solde_tout_compte'] and o['net_disponible'] is None
    t = pdf(a.post(D + '/attestation_travail', json=SIGN))
    for attendu in ['ATTESTATION DE TRAVAIL', 'Madame Salariée Fictive DOC986', 'née le 1er mars 1990 à Ville Fictive', 'FICTIF986', 'CNSS-F986',
                    'employée', '15 janvier 2020', 'à durée indéterminée', 'occupe toujours ce poste', 'Gérant Fictif']:
        assert attendu in t, (attendu, t)
    assert '6 000,50' not in t
    t = pdf(a.post(D + '/attestation_salaire', json=SIGN)); assert '6 000,50 MAD' in t and 'six mille' in t.lower() and 'net' not in t.lower()
    assert a.post(D + '/attestation_salaire', json={**SIGN, 'inclure_net': True}).status_code == 409
    t = pdf(a.post(D + '/attestation_anciennete', json={**SIGN, 'date_document': '2026-03-14'})); assert '6 ans et 1 mois' in t
    p = {'periode_debut': '2026-01-01', 'periode_fin': '2026-01-31'}
    assert 'du 1er janvier 2026 au 31 janvier 2026' in pdf(a.post(D + '/attestation_presence', json={**SIGN, **p}))
    assert a.post(D + '/attestation_presence', json=SIGN).status_code == 422
    assert a.post(D + '/attestation_presence', json={**SIGN, **p, 'periode_debut': '2019-01-01'}).status_code == 422
    # Contrat : les passages laissés à l'employeur bloquent, puis le texte modifié est imprimé.
    r = a.post(D + '/contrat', json={**SIGN, 'articles': o['articles']}); assert r.status_code == 422 and 'essai' in r.text
    libres = [{**x, 'texte': x['texte'].split('[À')[0] + 'précision fictive.'} if '[À' in x['texte'] else x for x in o['articles']]
    t = pdf(a.post(D + '/contrat', json={**SIGN, 'articles': [*libres, {'titre': 'Clause <b>', 'texte': 'Texte & <i>libre'}]}))
    assert 'CONTRAT DE TRAVAIL' in t and '44 heures' in t and 'Texte & <i>libre' in t and '[À' not in t and '1 rue Fictive' in t
    assert a.post(D + '/certificat_travail', json=SIGN).status_code == 409
    assert a.post(D + '/inconnu', json=SIGN).status_code == 422
    assert eq['l'].get(D).status_code == 403 and eq['l'].post(D + '/attestation_travail', json=SIGN).status_code == 403
    assert comptabilite(application, eq['sid']) == avant
    h = ok(a.get(f'{W}/{eid}/historique')); assert any(e['nature'] == 'DOCUMENT_GENERE' for e in h['elements'])


def test_986_donnee_absente_signalee_jamais_inventee(equipe):
    eq = equipe; droits(eq); eid = salarie(eq, 'VIDE986'); D = f'{W}/{eid}/documents'
    b = {x['type']: x['blocage'] for x in ok(eq['a'].get(D))['documents']}
    assert 'civilité' in b['attestation_travail'] and 'CIN' in b['attestation_travail'] and 'adresse' in b['contrat']
    r = eq['a'].post(D + '/attestation_travail', json=SIGN); assert r.status_code == 409 and 'CIN' in r.text


def test_986_certificat_apres_sortie_mentions_article_72(equipe):
    eq = equipe; a = eq['a']; droits(eq); eid = salarie(eq, 'SORT986', **{**FICHE, 'civilite': 'M'}); D = f'{W}/{eid}/documents'
    sortie = date.today() - timedelta(days=1)
    deposer(eq, eid, 3, 'SORTIE', {'date_sortie': sortie.isoformat(), 'reference_justificatif': 'S986', 'motif_sortie': 'Démission fictive'})
    assert ok(a.get(f'{W}/{eid}'))['motif_sortie'] == 'Démission fictive' and 'Démission fictive' not in eq['l'].get(f'{W}/{eid}').text
    assert 'Démission fictive' not in eq['l'].get(f'{W}/demandes').text
    assert a.post(D + '/attestation_travail', json=SIGN).status_code == 409
    t = pdf(a.post(D + '/certificat_travail', json=SIGN))
    assert 'CERTIFICAT DE TRAVAIL' in t and '15 janvier 2020' in t and 'Monsieur' in t and 'a été employé au sein' in t
    assert all(x not in t for x in ['CNSS-F986', 'Démission', 'libre de tout engagement', '6 000'])
    postes = [{'poste': 'Aide', 'du': '2020-01-15', 'au': '2022-01-01'}, {'poste': 'Chef', 'du': '2022-01-02', 'au': sortie.isoformat()}]
    t = pdf(a.post(D + '/certificat_travail', json={**SIGN, 'postes': postes, 'libre_engagement': True}))
    assert 'Aide, du 15 janvier 2020' in t and 'Chef' in t and 'libre de tout engagement' in t
    assert a.post(D + '/certificat_travail', json={**SIGN, 'postes': [{**postes[0], 'du': '2019-01-01'}]}).status_code == 422
