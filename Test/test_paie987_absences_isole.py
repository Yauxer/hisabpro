"""987 — congés, absences et mois incomplets reliés à la paie. PostgreSQL nonce, données fictives."""
from pathlib import Path
from uuid import uuid4
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_paie974_validation_unique_isole import application as application132, application131, V
from test_paie968_bulletins_isole import (
    application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, equipe, ok, source, corps, B)
from test_paie893_campagnes_isole import T, salarie
from test_personnel_workflow877_isole import W, grant, proposition, soumettre, approuver
from test_personnel986_fiche_documents_isole import installer as installer134, SENS
from postgres_isole import verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables

R = Path(__file__).resolve().parents[1]
A = '/api/employes/personnel/absences'


def installer(app):
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            cur.execute((R / 'hisabpro-backend/135_personnel_absences_paie.sql').read_text(encoding='utf8'))
    finally:
        raw.close()


@pytest.fixture(scope='module')
def application(application132):
    installer134(application132)
    avant = empreintes_tables(application132['engine'])
    installer(application132); installer(application132)  # rejouable
    apres = empreintes_tables(application132['engine'])
    assert all(apres[t] == h for t, h in avant.items())
    yield application132


@pytest.fixture
def eq(equipe):
    for u in (equipe['uid'], equipe['bid']):
        grant(equipe['a'], u, SENS)
    return equipe


def demande(eid, debut='2026-11-09', fin='2026-11-11', **k):
    return {'employe_id': eid, 'type_absence': 'ABSENCE_NON_JUSTIFIEE', 'remuneree': False, 'date_debut': debut, 'date_fin': fin, 'motif': 'Absence FICTIVE987', **k}


def brut(eq, eid, periode='2026-11-01', prorata=True):
    r = ok(eq['a'].post(T + '/simulations', json={'periode': periode, 'employe_ids': [eid], 'mois_complets_confirmes': True, 'cle_idempotence': str(uuid4()),
                                    'motif': 'Brut FICTIF987', **({'prorata_confirme': True} if prorata else {})}), 201)
    return r['contenu']['employes'][0]


codes = lambda x: {a['code'] for a in x['anomalies']}


def test_987_circuit_droits_et_paie(application, eq):
    eid, _ = salarie(eq, m='A987')
    assert eq['l'].get(A).status_code == 403                       # identité seule : pas de donnée de santé
    a = ok(eq['a'].post(A, json=demande(eid)), 201)
    assert a['jours'] == '3'
    ok(eq['a'].post(A, json=demande(eid, '2026-11-11', '2026-11-12')), 409)      # chevauchement
    ok(eq['a'].post(A, json=demande(eid, '2026-11-15', '2026-11-15')), 400)      # dimanche seul
    assert codes(brut(eq, eid)) == {'ABSENCES_EN_ATTENTE'}
    ok(eq['a'].post(f'{A}/{a["id"]}/approuver', json={'motif': 'Seul'}), 403)    # auteur ≠ décideur
    ok(eq['b'].post(f'{A}/{a["id"]}/approuver', json={'motif': 'Accord'}))
    ok(eq['b'].post(f'{A}/{a["id"]}/refuser', json={'motif': 'Trop tard'}), 409)
    x = brut(eq, eid)
    assert (x['base'], x['brut'], x['presence']['jours_payes']) == ('7961.63', '7961.63', '23') and not x['anomalies']
    assert codes(brut(eq, eid, prorata=False)) == {'ABSENCES_A_DEDUIRE'}
    ok(eq['a'].post(f'{A}/{a["id"]}/annuler', json={'motif': 'Erreur'}))
    x = brut(eq, eid)
    assert (x['base'], x['presence']['jours_payes']) == ('9000.10', '26')
    assert 'presence' not in brut(eq, eid, prorata=False)           # format historique inchangé
    c = ok(eq['a'].post(A, json=demande(eid, type_absence='CONGE_PAYE', remuneree=True)), 201)
    ok(eq['b'].post(f'{A}/{c["id"]}/approuver', json={'motif': 'Accord'}))
    assert brut(eq, eid)['base'] == '9000.10'                       # congé payé : salaire maintenu
    ok(eq['a'].post(A + '/soldes', json={'employe_id': eid, 'date_reference': '2026-01-01', 'solde': '4', 'motif': 'Reprise fictive'}), 201)
    s = next(x for x in ok(eq['a'].get(A + '/soldes', params={'au': '2026-12-01'})) if x['employe_id'] == eid)['conges']
    assert (s['depart'], s['acquis'], s['pris'], s['solde']) == ('4', '16.5', '3', '17.5'), s
    assert ok(eq['a'].get(A, params={'employe_id': eid}))['total'] == 2
    for ordre in ("UPDATE personnel_absences SET jours=1", "DELETE FROM personnel_absences", "UPDATE personnel_conges_departs SET solde=0"):
        with pytest.raises(DBAPIError), application['engine'].begin() as db:
            db.execute(text(ordre))


def test_987_bulletin_etabli_protege_le_mois(application, eq):
    eid, c = source(eq)
    b = ok(eq['a'].post(B + '/bulletins', json=corps(c['id'])), 201)
    ok(eq['a'].post(A, json=demande(eid)), 409)
    ok(eq['a'].post(A, json=demande(eid, type_absence='CONGE_PAYE', remuneree=True)), 201)
    ok(eq['a'].post(f'{B}/bulletins/{b["id"]}/annuler', json={'motif': 'Annulation fictive'}))
    ok(eq['a'].post(A, json=demande(eid, '2026-11-16', '2026-11-17')), 201)


@pytest.mark.parametrize('sortie,payes', [('2026-11-14', '13'), ('2026-11-01', '0'), ('2026-11-30', '26')])
def test_987_sortie_dans_le_mois(application, eq, sortie, payes):
    eid, _ = salarie(eq, m='S' + sortie[-2:])
    rev = ok(eq['a'].get(f'{W}/{eid}'))['revision']
    p = proposition(eq, eid, rev, 'SORTIE', {'date_sortie': sortie, 'reference_justificatif': 'S987', 'motif_sortie': 'Démission fictive'})
    soumettre(eq['a'], p['id'], rev); approuver(eq, p['id'], rev)
    x = brut(eq, eid)
    assert not x['anomalies'] and x['presence']['jours_payes'] == payes, x
    assert 'SORTIE' in codes(brut(eq, eid, prorata=False)) and 'SORTIE' in codes(brut(eq, eid, '2026-12-01'))
