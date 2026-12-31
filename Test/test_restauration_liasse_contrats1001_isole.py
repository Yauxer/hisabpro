"""1001 — locations et emprunts saisis dans la liasse : sauvegarde native puis restauration sur base vierge isolée.

Société A : 2025 finalisée par le vrai circuit, 2026 encore ouverte. Société B : « Néant ». La sauvegarde passe par
ops/postgres_sauvegarde.py, avec et sans les droits d'accès, puis une seconde API sert la base restaurée. Données fictives.
"""
from contextlib import contextmanager
from io import BytesIO
import os
from pathlib import Path
import re
import subprocess
import sys

import httpx
from openpyxl import load_workbook
from pypdf import PdfReader
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from e2e_isole_support import BACK, ROOT, arreter_processus_cree, attendre_http, port_loopback_libre
from postgres_isole import cluster_isole, verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables, restaurer_isole, sauvegarder, schema, verifier_schema
from test_e2e_facturation_isole import application as application_base
from test_e2e_liasse996_isole import ok
from test_e2e_liasse999_isole import application, societe
from test_liasse_contrats999 import BAIL, PRET
from test_restauration_runtime_acl_089 import catalogue_acl

L = '/api/etats/liasse/'
TABLE = 'liasse_contrats_saisies'
# Accents, apostrophe, guillemets, arabe, case vide : tout doit revenir au caractère près.
BAIL_2026 = {**BAIL, 'nature': "Dépôt d'Aïn « Fictif »", 'proprietaire': 'مالك وهمي', 'montant_annuel': '24000.55', 'loyer_exercice': None, 'contrat': 'leasing', 'periode': '2e'}


def ecriture(api, jour, reference, debit, credit, montant):
    e = ok(api.post('/api/ecritures', json={'date': jour, 'journal': 'OD', 'reference': reference, 'libelle': 'Opération fictive',
                                            'lignes': [{'compte': debit, 'debit': montant}, {'compte': credit, 'credit': montant}]}), 201)
    ok(api.post(f"/api/ecritures/{e['id']}/valider"))


def finaliser_2025(api):
    """Clôture, IS, ETIC puis finalisation d'un dossier sans exploitation (même circuit que test_e2e_archive_liasse_isole)."""
    ok(api.post('/api/cloture/cloturer?exercice=2025')); ok(api.post('/api/fiscalite/is/2025/liquidation/confirmer'))
    textes = {'A1': 'Dossier fictif sans exploitation.', 'C5': 'Aucun événement postérieur dans ce scénario fictif.'}
    for s in ok(api.get('/api/etats/etic/2025'))['sections']:
        if s['mode'] != 'manuel':
            contenu = {'confirme': True, 'texte': 'Données fictives vérifiées.'}
            if s['code'] in ('B6', 'B7'):
                contenu.update(autres_analyses_neant=True, ventilations={l['compte']: {'plus_un_an': 0, 'moins_un_an': l['montant'], 'echues': 0} for l in s['automatique'].get('lignes', [])})
        elif s['code'] == 'C1':
            contenu = {'lignes': [{'associe': 'Associé unique fictif', 'identifiant': 'Adresse fictive', 'titres': 100, 'nominal': 100, 'capital': 10000, 'pourcentage': 100}]}
        else:
            contenu = {'texte': textes[s['code']]} if s['code'] in textes else {'neant': True}
        ok(api.put(f"/api/etats/etic/2025/{s['code']}", json={'contenu': contenu}))
    return ok(api.post(L + '2025/finaliser'))['empreinte_sha256']


def pdf(api, annee, archive):
    r = api.get(f'{L}{annee}/pdf', params={'archive': archive}); assert r.status_code == 200, r.text
    t = ' '.join(' '.join(p.extract_text() or '' for p in PdfReader(BytesIO(r.content)).pages).split())
    t, n = re.subn(r'Édité le \d\d/\d\d/\d{4} \d\d:\d\d', '', t); assert n      # seule mention qui dépend de l'heure d'impression
    return t


def excel(api, annee, archive):
    r = api.get(f'{L}{annee}/xlsx', params={'archive': archive}); assert r.status_code == 200, r.text
    return {f.title: [list(l) for l in f.values] for f in load_workbook(BytesIO(r.content), data_only=True)}


def sorties(api):
    """Tout ce que l'utilisateur voit de ces saisies : formulaire, reprise N-1, tableaux, contrôles, PDF et Excel."""
    r = {f'contrats {a}': ok(api.get(f'{L}{a}/contrats')) for a in (2025, 2026, 2027)}
    for a in (2025, 2026):
        d = ok(api.get(f'{L}{a}'))
        r[f'liasse {a}'] = {'tableaux': d['etats']['tableaux'], 'controles': d['controles'], 'archive': d.get('archive')}
        r[f'pdf {a}'], r[f'excel {a}'] = pdf(api, a, a == 2025), excel(api, a, a == 2025)
    return r


@contextmanager
def api_sur(cible, secret):
    """Seconde API, sur la base restaurée, avec le même secret de session."""
    port = port_loopback_libre(); journal = Path(cible['directory']) / 'api_restauree.log'; depots = Path(cible['directory']) / 'uploads'; depots.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('PG')}
    env.update(DATABASE_URL=cible['url'], APP_ENV='test', HISABPRO_CREATE_TABLES='false', SECRET_KEY=secret, ALGORITHM='HS256', PYTHON_DOTENV_DISABLED='1',
               PYTHONUTF8='1', HISABPRO_UPLOAD_DIR=str(depots), CORS_ORIGINS='http://127.0.0.1:9')
    with journal.open('w', encoding='utf-8') as sortie:
        p = subprocess.Popen([sys.executable, '-X', 'utf8', '-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', str(port), '--log-level', 'warning'],
                             cwd=BACK, env=env, stdout=sortie, stderr=subprocess.STDOUT)
        try:
            attendre_http(f'http://127.0.0.1:{port}/api/health', p, journal)
            yield f'http://127.0.0.1:{port}'
        finally:
            arreter_processus_cree(p)


@pytest.fixture(scope='module')
def source(application):
    """Saisies faites par l'API, et leur état avant sauvegarde."""
    with httpx.Client(base_url=application['api_url'], timeout=60) as a, httpx.Client(base_url=application['api_url'], timeout=60) as b:
        societe(a); societe(b)
        ok(a.patch('/api/societe/moi', json={'identifiant_fiscal': '99000001', 'ice': '009900000000001', 'exercice_debut': 2025, 'capital_social': 10000, 'forme_juridique': 'SARL', 'adresse': 'Adresse fictive'}))
        ecriture(a, '2025-01-01', 'CAP1001', '5141', '1111', 10000)
        ok(a.put(L + '2025/contrats/LOCATIONS', json={'lignes': [{**BAIL, 'loyer_exercice': '0'}]})); ok(a.put(L + '2025/contrats/INTERETS', json={'lignes': [PRET]}))
        empreinte = finaliser_2025(a)
        ecriture(a, '2026-07-01', 'LOY1001', '61312', '5141', 1200)
        ok(a.put(L + '2026/contrats/LOCATIONS', json={'lignes': [BAIL]})); ok(a.put(L + '2026/contrats/LOCATIONS', json={'lignes': [BAIL_2026, BAIL]}))   # remplacée : seule la dernière reste
        ok(a.put(L + '2026/contrats/INTERETS', json={'lignes': [{**PRET, 'ant_principal': '50000', 'ant_interets': '4500', 'ex_principal': '10000', 'ex_interets': '900'}]}))
        for code in ('LOCATIONS', 'INTERETS'): ok(b.put(f'{L}2026/contrats/{code}', json={'neant': True}))
        yield {'app': application, 'empreinte': empreinte, 'jetons': (a.headers['Authorization'], b.headers['Authorization']),
               'a': sorties(a), 'b': ok(b.get(L + '2026/contrats')), 'b2025': ok(b.get(L + '2025/contrats'))}


def test_1001_les_donnees_de_depart_sont_bien_presentes(source):
    """Sans ce contrôle, deux bases vides paraîtraient identiques. Montants vérifiés à la main."""
    s = source['a']; saisies = lambda annee: s[f'contrats {annee}']['saisies']
    assert s['contrats 2025']['verrouillee'] and not s['contrats 2026']['verrouillee']
    l = saisies(2026)['LOCATIONS']['contenu']['lignes']
    assert len(l) == 2 and (l[0]['nature'], l[0]['proprietaire'], l[0]['montant_annuel'], l[0]['loyer_exercice']) == ("Dépôt d'Aïn « Fictif »", 'مالك وهمي', '24000.55', None)
    p = saisies(2027)['INTERETS']['precedent'][0]; assert (p['ant_principal'], p['ant_interets'], p['ex_principal']) == ('60000.00', '5400.00', None)     # 50 000 + 10 000 ; 4 500 + 900
    total = next(x for x in s['excel 2026']['Locations'] if x[0] == 'Total'); assert (total[7], total[8]) == (36000.55, None)                              # 24 000,55 + 12 000 ; loyer inconnu
    assert 'Bailleur fictif' in s['pdf 2025'] and source['empreinte'] in s['pdf 2025'] and 'Associé fictif' in s['pdf 2026']
    assert all(x['contenu'] == {'neant': True, 'lignes': []} for x in source['b']['saisies'].values()) and source['b2025']['saisies']['INTERETS']['contenu']['neant'] is False


@pytest.mark.parametrize('droits', [True, False])
def test_1001_sauvegarde_puis_restauration(source, droits):
    app = source['app']; c, moteur = app['cluster'], app['engine']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    tables, structure = empreintes_tables(moteur), schema(moteur); assert tables[TABLE]['nombre'] == 6 and tables['liasses_fiscales_archives']['nombre'] == 1
    archive = sauvegarder(c['url'], c['directory'] / f'liasse1001_{droits}.dump', c['bin'], inclure_droits=droits)
    with cluster_isole() as cible:
        assert verifier_cible_isolee(cible['url'], cible['directory'], cible['nonce']) and cible['nonce'] != c['nonce']
        restaure = create_engine(cible['url']); runtime = create_engine(make_url(cible['url']).set(username='hisabpro'))
        try:
            with restaure.begin() as db: db.execute(text('CREATE ROLE hisabpro LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS'))
            restaurer_isole(cible['url'], archive, cible['bin'], cible['directory'], cible['nonce'], inclure_droits=droits)
            verifier_schema(schema(restaure), structure); assert empreintes_tables(restaure) == tables

            def peut():
                with restaure.connect() as db: return tuple(db.scalar(text(f"SELECT has_table_privilege('hisabpro','{TABLE}','{d}')")) for d in ('SELECT', 'UPDATE', 'DELETE'))
            if droits: assert catalogue_acl(restaure) == catalogue_acl(moteur)
            else: assert peut() == (False, False, False)      # commande par défaut : les droits ne sont pas dans la sauvegarde
            # Rejouer la migration 141 après la restauration : rend les droits, sans toucher aux saisies, même verrouillées.
            brute = restaure.raw_connection()
            try:
                brute.autocommit = True
                with brute.cursor() as cur: cur.execute((ROOT / 'hisabpro-backend/141_liasse_locations_emprunts.sql').read_text(encoding='utf8'))
            finally: brute.close()
            assert peut() == (True, True, False) and empreintes_tables(restaure) == tables
            with runtime.connect() as db: assert db.scalar(text(f'SELECT count(*) FROM {TABLE}')) == 6
            # Contrôle inverse : un seul montant changé doit être vu par la comparaison.
            with restaure.connect() as db:
                sid = db.scalar(text('SELECT societe_id FROM liasses_fiscales_archives'))
            with restaure.connect() as db:
                t = db.begin()
                db.execute(text(f"UPDATE {TABLE} SET contenu=jsonb_set(contenu,'{{lignes,0,montant_annuel}}','\"24000.56\"') WHERE societe_id=:s AND exercice=2026 AND code='LOCATIONS'"), {'s': sid})
                lignes = lambda x: x.execute(text(f'SELECT md5(string_agg(t::text,\'|\' ORDER BY id)) FROM {TABLE} t')).scalar()
                with moteur.connect() as origine: assert lignes(db) != lignes(origine)
                t.rollback()
            # Le verrou de la liasse finalisée fonctionne toujours, dans la base elle-même.
            for q in (f"UPDATE {TABLE} SET contenu='{{}}' WHERE societe_id=:s AND exercice=2025", f"UPDATE {TABLE} SET exercice=2025 WHERE societe_id=:s AND exercice=2026 AND code='INTERETS'"):
                with pytest.raises(DBAPIError, match='verrouillée'), restaure.begin() as db: db.execute(text(q), {'s': sid})
            assert empreintes_tables(restaure) == tables

            with api_sur(cible, 'secret-prive-synthetique-e2e-' + c['nonce']) as url, httpx.Client(base_url=url, timeout=60) as a, httpx.Client(base_url=url, timeout=60) as b:
                a.headers['Authorization'], b.headers['Authorization'] = source['jetons']
                apres = sorties(a)
                assert [k for k in source['a'] if source['a'][k] != apres[k]] == []
                assert ok(b.get(L + '2026/contrats')) == source['b'] and ok(b.get(L + '2025/contrats')) == source['b2025']
                # Le travail continue : l'exercice ouvert se modifie, le finalisé reste fermé, un nouveau tableau reçoit un nouveau numéro.
                assert a.put(L + '2025/contrats/INTERETS', json={'neant': True}).status_code == 409
                ok(a.put(L + '2026/contrats/LOCATIONS', json={'lignes': [BAIL]})); ok(a.put(L + '2027/contrats/LOCATIONS', json={'neant': True}))
                assert len(ok(a.get(L + '2026/contrats'))['saisies']['LOCATIONS']['contenu']['lignes']) == 1
            with restaure.connect() as db: assert db.scalar(text(f'SELECT count(*) FROM {TABLE}')) == 7
            assert empreintes_tables(moteur) == tables          # la base d'origine n'a pas bougé
        finally:
            runtime.dispose(); restaure.dispose()
    assert not cible['directory'].exists()
