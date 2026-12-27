"""989 — photo, organigramme et candidatures. PostgreSQL nonce, données fictives."""
from io import BytesIO
from pathlib import Path
import base64
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_paie988_pointage_isole import (application as application136, application135, application132, application131,
    application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, equipe, eq, ok, salarie, grant)
from test_personnel881_profil_isole import role_client
from test_personnel885_coffre_isole import config
from postgres_isole import verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables

R = Path(__file__).resolve().parents[1]
W = '/api/employes/personnel'
O, K = W + '/organigramme', W + '/candidatures'
PDF = b'%PDF-1.4\nCV-FICTIF989-CONFIDENTIEL\n%%EOF'
BINAIRE = {'Content-Type': 'application/octet-stream'}


def installer(app):
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            cur.execute((R / 'hisabpro-backend/137_personnel_candidatures_organigramme.sql').read_text(encoding='utf8'))
    finally:
        raw.close()


@pytest.fixture(scope='module')
def application(application136):
    avant = empreintes_tables(application136['engine'])
    installer(application136); installer(application136)  # rejouable
    apres = empreintes_tables(application136['engine'])
    assert all(apres[t] == h for t, h in avant.items())
    yield application136


def image(taille=(800, 600), mode='RGB', format='JPEG', couleur='red', **k):
    b = BytesIO(); Image.new(mode, taille, couleur).save(b, format, **k); return b.getvalue()


def fiche(**k):
    return {'nom': 'Candidat FICTIF989', 'poste': 'Comptable', 'email': 'candidat989@example.com', 'telephone': '0600000989', 'adresse': 'Rue fictive 989', 'niveau_etudes': 'Bac + 3',
            'formation': 'Gestion', 'experience': 'Deux ans', 'date_candidature': '2026-01-10', 'conserver_jusqu_au': '2099-01-10', 'information_confirmee': True, **k}


def test_989_photo_reduite_et_sans_metadonnees(application, eq):
    a = eq['a']; eid, _ = salarie(eq, m='PH989'); U = f'{W}/{eid}/photo'
    exif = Image.Exif(); exif[0x0110] = 'APPAREIL-FICTIF989'; exif[0x0112] = 6
    env = lambda c, code=200: ok(a.post(U, content=c, headers=BINAIRE), code)
    photo = env(image(exif=exif))['photo']; brut = base64.b64decode(photo.split(',')[1])
    with Image.open(BytesIO(brut)) as i:
        assert (i.format, i.size) == ('JPEG', (240, 240)) and not dict(i.getexif())
    assert b'APPAREIL' not in brut and len(brut) < 30000
    assert ok(a.get(f'{W}/{eid}'))['photo'] == photo
    assert next(x for x in ok(a.get(W, params={'limite': 100}))['elements'] if x['employe_id'] == eid)['photo'] == photo
    transparente = base64.b64decode(env(image(mode='RGBA', format='PNG', couleur=(0, 0, 0, 0)))['photo'].split(',')[1])
    with Image.open(BytesIO(transparente)) as i:
        assert min(i.getpixel((5, 5))) > 250                                                       # fond blanc, pas noir
    for mauvais in (b'', b'pas une image', PDF, image()[:300], image(format='GIF'), image((20, 20))):
        assert a.post(U, content=mauvais, headers=BINAIRE).status_code in {400, 413}
    env(b'x' * (10 * 1024 * 1024 + 1), 413)
    assert ok(a.get(f'{W}/{eid}'))['photo']                                                         # un refus ne touche pas la photo
    assert ok(eq['l'].get(f'{W}/{eid}'))['photo']; assert eq['l'].post(U, content=image(), headers=BINAIRE).status_code == 403
    assert ok(a.post(U + '/supprimer'))['photo'] is None and ok(a.get(f'{W}/{eid}'))['photo'] is None
    ok(a.post(f'{W}/{eid + 99999}/photo', content=image(), headers=BINAIRE), 404)


def test_989_organigramme_sans_boucle(application, eq):
    a = eq['a']; x, y, z = (salarie(eq, m=m)[0] for m in ('OA989', 'OB989', 'OC989'))
    lier = lambda e, r, code=200: ok(a.post(O, json={'employe_id': e, 'responsable_id': r}), code)
    lier(y, x); lier(z, y); lier(z, y)
    for e, r in ((x, z), (x, y), (y, z)):
        lier(e, r, 409)
    assert a.post(O, json={'employe_id': x, 'responsable_id': x}).status_code == 409
    lier(x, 999999, 409)
    d = {s['employe_id']: s['responsable_id'] for s in ok(a.get(O))['salaries']}; assert (d[x], d[y], d[z]) == (None, x, y)
    lier(y, None); lier(x, z)                                                                       # la boucle n'existe plus
    assert eq['l'].post(O, json={'employe_id': x, 'responsable_id': None}).status_code == 403
    with application['engine'].begin() as db:                                                      # responsable sorti : signalé, jamais remplacé
        db.execute(text("ALTER TABLE personnel_dossiers DISABLE TRIGGER USER")); db.execute(text("UPDATE personnel_dossiers SET date_sortie_approuvee='2026-01-31' WHERE employe_id=:e"), {'e': z})
        db.execute(text("ALTER TABLE personnel_dossiers ENABLE TRIGGER USER"))
    s = {v['employe_id']: v for v in ok(a.get(O))['salaries']}
    assert z not in s and s[x]['responsable_id'] is None and s[x]['responsable_parti']
    lier(x, z, 409); lier(x, y); assert a.post(f'{W}/{z}/photo', content=image(), headers=BINAIRE).status_code == 409


def test_989_candidature_cv_chiffre_et_suppression_reelle(application, eq):
    a = eq['a']; assert a.post(K, json=fiche(information_confirmee=False)).status_code == 422
    for faux in (fiche(conserver_jusqu_au='2025-12-31'), fiche(date_candidature='2098-01-01'), fiche(religion='x'), fiche(statut='EMBAUCHEE')):
        assert a.post(K, json=faux).status_code == 422
    c = ok(a.post(K, json=fiche()), 201); u = f"{K}/{c['id']}"
    piece = lambda contenu=PDF, code=201, cat='cv': ok(a.post(u + '/pieces', params={'categorie': cat}, content=contenu, headers=BINAIRE), code)
    assert not ok(a.get(u))['depot_possible']; piece(code=409)
    config(a); assert ok(a.get(u))['depot_possible']
    p = piece(); piece(b'<html>', 400); piece(b'%PDF-' + b'x' * (4 * 1024 * 1024), 413); piece(cat='passeport', code=422)
    with application['engine'].connect() as db:
        stocke = db.scalar(text('SELECT contenu_chiffre FROM personnel_candidatures_pieces WHERE id=:i'), {'i': p['id']})
    assert 'CV-FICTIF989' not in stocke and base64.b64encode(PDF).decode()[:20] not in stocke
    r = a.get(f"{u}/pieces/{p['id']}"); assert r.content == PDF and r.headers['cache-control'] == 'no-store' and 'candidature-' in r.headers['content-disposition']
    autre = ok(a.post(K, json=fiche(nom='Autre FICTIF989')), 201); ok(a.get(f"{K}/{autre['id']}/pieces/{p['id']}"), 404)
    ok(a.post(u, json=fiche(revision=1, statut='ENTRETIEN'))); ok(a.post(u, json=fiche(revision=1)), 409)
    ids = lambda **q: [x['id'] for x in ok(a.get(K, params=q))['elements']]
    assert ids(statut='ENTRETIEN') == [c['id']] and ids(recherche='autre fict') == [autre['id']] and ids(recherche='%') == []
    vieux = ok(a.post(K, json=fiche(nom='Ancien FICTIF989', date_candidature='2020-01-01', conserver_jusqu_au='2022-01-01')), 201)
    assert vieux['a_supprimer'] and ok(a.get(K))['a_supprimer'] == 1
    assert eq['l'].get(K).status_code == 403 and eq['l'].get(u).status_code == 403                 # lecture d'identité insuffisante
    ok(a.post(u + '/supprimer', json={}), 422); ok(a.post(u + '/supprimer', json={'confirmation': 'SUPPRIMER_CANDIDATURE'})); ok(a.get(u), 404)
    with application['engine'].connect() as db:
        assert db.scalar(text('SELECT count(*) FROM personnel_candidatures_pieces WHERE candidature_id=:i'), {'i': c['id']}) == 0
        assert list(db.scalars(text('SELECT action FROM personnel_candidatures_journal WHERE candidature_id=:i ORDER BY id'), {'i': c['id']})) == ['CREEE', 'PIECE_DEPOSEE', 'PIECE_CONSULTEE', 'MODIFIEE', 'SUPPRIMEE']
    for sql in ('DELETE FROM personnel_candidatures_journal', 'TRUNCATE personnel_candidatures_journal'):
        with pytest.raises(DBAPIError), application['engine'].begin() as db:
            db.execute(text(sql))


def test_989_embauche_atomique_et_societes_separees(application, eq):
    a = eq['a']; c = ok(a.post(K, json=fiche(nom='Retenu FICTIF989')), 201); u = f"{K}/{c['id']}"
    corps = {'revision': 1, 'matricule': 'EMB989', 'nom': 'Retenu FICTIF989', 'poste': 'Comptable', 'email': 'candidat989@example.com', 'adresse': 'Rue fictive 989',
             'beneficiaire_sans_compte_confirme': True, 'reference_beneficiaire': 'Contrôle fictif', 'motif': 'Embauche fictive'}
    ok(a.post(u + '/embaucher', json=corps), 409)                                                   # pas encore retenue
    ok(a.post(u, json=fiche(nom='Retenu FICTIF989', statut='RETENUE', revision=1)))
    salarie(eq, m='PRIS989'); ok(a.post(u + '/embaucher', json={**corps, 'revision': 2, 'matricule': 'PRIS989'}), 409)
    assert ok(a.get(u))['statut'] == 'RETENUE'                                                      # rien à moitié fait
    r = ok(a.post(u + '/embaucher', json={**corps, 'revision': 2}), 201)
    v = ok(a.get(u)); assert (v['statut'], v['employe_id']) == ('EMBAUCHEE', r['employe_id'])
    d = ok(a.get(f"{W}/demandes/{r['demande']['id']}"))['contenu']; assert (d['email'], d['adresse']) == ('candidat989@example.com', 'Rue fictive 989')
    ok(a.post(u + '/embaucher', json={**corps, 'revision': 3, 'matricule': 'EMB989B'}), 409); ok(a.post(u, json=fiche(revision=3)), 409)
    ok(a.post(u + '/supprimer', json={'confirmation': 'SUPPRIMER_CANDIDATURE'})); assert ok(a.get(f"{W}/{r['employe_id']}"))['nom'] == 'Retenu FICTIF989'


def test_989_profil_personnel_limite_a_ses_chemins(application, eq):
    perso, u, _, _ = role_client(application, eq['a'], 'personnel')
    try:
        assert perso.get(K).status_code == 403
        for cap in ('personnel.lire_identite', 'personnel.lire_identifiants_sensibles', 'personnel.proposer'):
            grant(eq['a'], u['id'], cap)
        c = ok(perso.post(K, json=fiche(nom='Profil FICTIF989')), 201); ok(perso.get(f"{K}/{c['id']}")); ok(perso.get(O))
        ok(perso.post(f"{K}/{c['id']}/supprimer", json={'confirmation': 'SUPPRIMER_CANDIDATURE'}))
        assert perso.get('/api/factures').status_code == 403
    finally:
        perso.close()
