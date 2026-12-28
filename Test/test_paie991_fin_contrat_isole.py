"""991 — indemnités de fin de contrat, de la sortie au brut. PostgreSQL nonce, données fictives."""
from pathlib import Path
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_paie990_temps_isole import (application as application138, application136, application135, application132, application131, V,
    application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, equipe, eq, ok, brut, codes, salarie)
from test_personnel_workflow877_isole import W, proposition, soumettre, approuver
from postgres_isole import verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables

R = Path(__file__).resolve().parents[1]
F = '/api/employes/personnel/fins-contrat'


def installer(app):
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            cur.execute((R / 'hisabpro-backend/139_personnel_fins_contrat.sql').read_text(encoding='utf8'))
    finally:
        raw.close()


def sortir(eq, eid, le='2026-11-14'):
    rev = ok(eq['a'].get(f'{W}/{eid}'))['revision']
    p = proposition(eq, eid, rev, 'SORTIE', {'date_sortie': le, 'reference_justificatif': 'S991'})
    soumettre(eq['a'], p['id'], rev); approuver(eq, p['id'], rev)


def saisie(**k):
    return {'motif': 'LICENCIEMENT', 'categorie': 'EMPLOYE', 'jours_conge': '10', 'salaire_mensuel': '9000.00', 'salaire_moyen': '9000.00', 'preavis_jours': 8, **k}


def enregistrer(eq, eid, revision=0, attendu=201, **k):
    return ok(eq['a'].post(F, json={'employe_id': eid, 'revision': revision, 'saisie': saisie(**k)}), attendu)


def decider(eq, f, action='approuver', attendu=200, qui='b'):
    return ok(eq[qui].post(f'{F}/{f["id"]}/{action}', json={'motif': 'Accord', 'revision': f['revision']}), attendu)


@pytest.fixture(scope='module')
def application(application138):
    avant = empreintes_tables(application138['engine'])
    installer(application138); installer(application138)  # rejouable
    apres = empreintes_tables(application138['engine'])
    assert all(apres[t] == h for t, h in avant.items())
    yield application138


def test_991_du_dossier_au_brut(application, eq):
    eid = salarie(eq, 'F991', '9000.00', 'mensuelle')
    assert 'date de sortie' in eq['a'].get(f'{F}/{eid}').json()['detail']
    sortir(eq, eid)
    v = ok(eq['a'].get(f'{F}/{eid}'))
    assert v['fin'] is None and v['faits']['cdi'] and v['faits']['anciennete'] == {'annees': 0, 'mois': 11} and v['faits']['preavis_legal']['EMPLOYE'] == {'mois': 0, 'jours': 8}
    assert v['proposition'] == {'categorie': None, 'jours_conge': None, 'salaire_mensuel': '9000.00', 'salaire_moyen': '9000.00', 'plafond_cnss': '37273.60'}, v
    assert brut(eq, eid)['brut'] == '4500.00'                                                      # rien de préparé : 13/26 seulement
    c = ok(eq['a'].post(f'{F}/{eid}/calcul', json=saisie())); assert c['total'] == '10393.01' and c['erreurs'] == []
    enregistrer(eq, eid, attendu=400, licenciement_convenu='10')
    f = enregistrer(eq, eid); assert codes(brut(eq, eid)) == {'FIN_CONTRAT_A_DECIDER'}
    enregistrer(eq, eid, attendu=409)                                                              # révision périmée
    f = enregistrer(eq, eid, 1); assert f['revision'] == 2
    decider(eq, {**f, 'revision': 1}, attendu=409); decider(eq, f, qui='l', attendu=403)
    decider(eq, f); decider(eq, f, attendu=409); enregistrer(eq, eid, 2, attendu=409)
    x = brut(eq, eid)
    assert (x['presence']['base_payee'], x['brut'], [e['code'] for e in x['elements']]) == ('4500.00', '14893.01', ['CONGES_NON_PRIS', 'PREAVIS', 'LICENCIEMENT']), x
    with pytest.raises(DBAPIError):
        with application['engine'].begin() as db:
            db.execute(text("UPDATE personnel_fins_contrat SET resultat='{}' WHERE id=:i"), {'i': f['id']})
    with pytest.raises(DBAPIError):
        with application['engine'].begin() as db:
            db.execute(text('DELETE FROM personnel_fins_contrat WHERE id=:i'), {'i': f['id']})
    decider(eq, f, 'annuler', qui='a'); assert brut(eq, eid)['brut'] == '4500.00'
    assert enregistrer(eq, eid)['id'] != f['id']


def test_991_salaire_a_l_heure_et_conges_suivis(application, eq):
    eid = salarie(eq, 'G991', '40.00', 'horaire')
    ok(eq['a'].post('/api/employes/personnel/absences/soldes', json={'employe_id': eid, 'date_reference': '2026-01-01', 'solde': '2', 'motif': 'Départ'}), 201)
    sortir(eq, eid)
    p = ok(eq['a'].get(f'{F}/{eid}'))['proposition']
    # 10 mois × 1,5 + 2 + 1,5 pour novembre commencé ; 40 × 2 288 / 12.
    assert (p['jours_conge'], p['salaire_mensuel']) == ('18.5', '7626.67'), p


def test_991_autre_societe_et_lecture_seule(application, eq):
    eid = salarie(eq, 'I991', '9000.00', 'mensuelle'); sortir(eq, eid)
    assert eq['l'].get(f'{F}/{eid}').status_code == 403
    assert eq['l'].post(F, json={'employe_id': eid, 'revision': 0, 'saisie': saisie()}).status_code == 403
    assert eq['a'].get(f'{F}/999999').status_code == 404
