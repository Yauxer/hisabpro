"""988 — pointage, heures supplémentaires et ancienneté reliés à la paie. PostgreSQL nonce, données fictives."""
from pathlib import Path
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_paie987_absences_isole import (application as application135, application132, application131, V,
    application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, equipe, eq, ok, source, corps, B, T, salarie, brut, codes, demande, A, grant)
from test_paie891_variables_isole import rubrique, envoyer, submit, choix
from postgres_isole import verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables

R = Path(__file__).resolve().parents[1]
P = '/api/employes/personnel/pointage'
HUIT = [['08:00', '12:00'], ['14:00', '18:00']]


def installer(app):
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            cur.execute((R / 'hisabpro-backend/136_personnel_pointage_paie.sql').read_text(encoding='utf8'))
    finally:
        raw.close()


@pytest.fixture(scope='module')
def application(application135):
    avant = empreintes_tables(application135['engine'])
    installer(application135); installer(application135)  # rejouable
    apres = empreintes_tables(application135['engine'])
    assert all(apres[t] == h for t, h in avant.items())
    yield application135


def feuille(eid, jours=range(2, 8), **k):
    return {'employe_id': eid, 'periode': '2026-11-01', 'revision': 0, 'jours': [{'date': f'2026-11-{j:02}', 'plages': HUIT} for j in jours], **k}


def reglage(**k):
    return {'a_partir_de': '2026-11-01', 'anciennete': True, 'heures_semaine': '44', 'heures_annuelles': '2288', 'jour_repos': 7, 'agricole': False, 'motif': 'Choix FICTIF988', **k}


def lire(eq, eid, periode='2026-11-01'):
    return ok(eq['a'].get(f'{P}/{eid}', params={'periode': periode}))


def test_988_circuit_et_heures_dans_le_brut(application, eq):
    eid, _ = salarie(eq, m='P988')
    f = ok(eq['a'].post(P, json=feuille(eid)), 201)
    assert (f['revision'], f['hs_jour'], f['statut']) == (1, '4', 'BROUILLON')
    ok(eq['a'].post(P, json=feuille(eid)), 409)                                                    # révision périmée
    f = ok(eq['a'].post(P, json=feuille(eid, revision=1, jours=range(2, 7))), 201); assert f['hs_jour'] == '0'
    f = ok(eq['a'].post(P, json=feuille(eid, revision=2)), 201); assert f['hs_jour'] == '4'
    assert codes(brut(eq, eid)) == {'POINTAGE_EN_ATTENTE'}
    ok(eq['a'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Seul', 'revision': 3}), 403)       # préparateur ≠ approbateur
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Ancien', 'revision': 2}), 409)
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Accord', 'revision': 3}))
    ok(eq['a'].post(P, json=feuille(eid, revision=3)), 409)                                        # approuvé : figé
    x = brut(eq, eid)                                                                              # 4 h × 47,2033 × 1,25 = 236,02
    assert (x['presence']['base_payee'], x['elements'][0]['montant'], x['base'], x['brut']) == ('9000.10', '236.02', '9236.12', '9236.12'), x
    assert codes(brut(eq, eid, prorata=False)) == {'ELEMENTS_A_AJOUTER'}
    v = lire(eq, eid); assert (v['heures'], v['jours_pointes'], v['calcul']['hs_jour']) == ('48', 6, '4') and v['jours_sans_pointage'] == 19
    ligne = next(e for e in ok(eq['a'].get(P, params={'periode': '2026-11-01'}))['elements'] if e['employe_id'] == eid)
    assert (ligne['supplementaires'], ligne['cumul_annuel'], ligne['alerte']) == ('4', '4', None)
    ok(eq['a'].get(P, params={'periode': '2026-11-02'}), 400); ok(eq['a'].get(f'{P}/{eid + 9999}', params={'periode': '2026-11-01'}), 404)
    ok(eq['l'].post(P, json=feuille(eid)), 403)
    for ordre in ('UPDATE personnel_pointages SET hs_jour=99', 'DELETE FROM personnel_pointages', 'TRUNCATE personnel_pointages'):
        with pytest.raises(DBAPIError), application['engine'].begin() as db:
            db.execute(text(ordre))
    ok(eq['a'].post(f'{P}/{f["id"]}/annuler', json={'motif': 'Erreur', 'revision': 3}))
    x = brut(eq, eid); assert x['base'] == '9000.10' and 'elements' not in x
    n = ok(eq['a'].post(P, json=feuille(eid, jours=[], mode_heures='MANUEL', hs_nuit='85', note='Relevé fictif')), 201); assert n['id'] != f['id']
    ok(eq['b'].post(f'{P}/{n["id"]}/approuver', json={'motif': 'Accord', 'revision': 1}))
    ligne = next(e for e in ok(eq['a'].get(P, params={'periode': '2026-11-01'}))['elements'] if e['employe_id'] == eid)
    assert '80 heures' in ligne['alerte'] and '100 heures' not in ligne['alerte']


def test_988_conge_et_recalcul_a_l_approbation(application, eq):
    eid, _ = salarie(eq, m='C988')
    f = ok(eq['a'].post(P, json=feuille(eid, jours=range(2, 7))), 201); assert f['hs_jour'] == '0'
    c = ok(eq['a'].post(A, json=demande(eid, '2026-11-07', '2026-11-07', type_absence='CONGE_PAYE', remuneree=True)), 201)
    ok(eq['b'].post(f'{A}/{c["id"]}/approuver', json={'motif': 'Accord'}))
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Accord', 'revision': 1}), 409)     # le congé change le calcul
    f = ok(eq['a'].post(P, json=feuille(eid, jours=range(2, 7), revision=1)), 201); assert f['hs_jour'] == '3.33'
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Accord', 'revision': 2}))
    ok(eq['a'].post(P, json={**feuille(eid, jours=[]), 'periode': '2026-12-01', 'jours': [
        {'date': '2026-12-01', 'plages': [['22:00', '06:00']]}, {'date': '2026-12-02', 'plages': [['05:00', '09:00']]}]}), 400)


def test_988_prime_anciennete(application, eq):
    ancien, _ = salarie(eq, m='A988', entree='2021-11-20'); recent, _ = salarie(eq, m='N988')
    assert 'elements' not in brut(eq, ancien)                                                      # aucun choix : rien d'ajouté
    a = lambda: next(e for e in ok(eq['a'].get(P, params={'periode': '2026-11-01'}))['elements'] if e['employe_id'] == ancien)['anciennete']
    assert (a()['annees'], a()['taux_legal'], a()['regle'], a()['taux']) == (5, 10, None, 0)
    ok(eq['b'].post(P + '/reglages', json=reglage(jour_repos=None)), 422)
    ok(eq['b'].post(P + '/reglages', json=reglage()), 201)
    x = brut(eq, ancien); assert (x['elements'][0]['libelle'], x['elements'][0]['montant'], x['brut']) == ("Prime d'ancienneté 10 %", '900.01', '9900.11')
    assert 'elements' not in brut(eq, recent) and codes(brut(eq, ancien, prorata=False)) == {'ELEMENTS_A_AJOUTER'}
    assert 'elements' not in brut(eq, ancien, '2026-10-01')                                        # réglage à partir de novembre
    cas = {'a_partir_de': '2026-11-01', 'employe_id': ancien, 'anciennete': True, 'date_anciennete': '2014-01-01', 'motif': 'Service antérieur fictif'}
    ok(eq['b'].post(P + '/reglages', json=cas), 201); assert brut(eq, ancien)['elements'][0]['montant'] == '1350.02'
    ok(eq['b'].post(P + '/reglages', json={**cas, 'anciennete': False, 'date_anciennete': None}), 201); assert 'elements' not in brut(eq, ancien)
    ok(eq['b'].post(P + '/reglages', json={**cas, 'date_anciennete': None}), 201)
    rid = rubrique(eq, 'PRIME_ANCIENNETE'); v = envoyer(eq, ancien, rid); submit(eq, v['id'])
    ok(eq['b'].post(f'/api/employes/personnel/elements/variables/{v["id"]}/approuver', json=choix()))
    assert 'ELEMENT_EN_DOUBLE' in codes(brut(eq, ancien))
    with pytest.raises(DBAPIError), application['engine'].begin() as db:
        db.execute(text('UPDATE paie_reglages_temps SET anciennete=false'))


def test_988_mois_deja_paye_protege(application, eq):
    eid, c = source(eq)
    f = ok(eq['a'].post(P, json=feuille(eid)), 201)
    b = ok(eq['a'].post(B + '/bulletins', json=corps(c['id'])), 201)
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Tard', 'revision': 1}), 409)
    ok(eq['a'].post(P, json=feuille(eid, revision=1)), 409)
    ok(eq['b'].post(P + '/reglages', json=reglage()), 409)
    ok(eq['b'].post(P + '/reglages', json=reglage(a_partir_de='2026-12-01')), 201)
    ok(eq['a'].post(f'{B}/bulletins/{b["id"]}/annuler', json={'motif': 'Annulation fictive'}))
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Accord', 'revision': 1}))


def test_990_sans_la_migration_138(application, eq):
    """Les salaires au mois ne changent pas ; à l'heure, la paie dit clairement ce qui manque."""
    from test_paie893_campagnes_isole import salarie as salarie893
    heure, _ = salarie893(eq, m='V990', periodicite='horaire')
    ok(eq['a'].post(P, json=feuille(heure)), 503); assert codes(brut(eq, heure)) == {'BASE_NON_MENSUELLE'}
    assert ok(eq['a'].get(P, params={'periode': '2026-11-01'}))['durees_disponibles'] is False
    ok(eq['b'].post(P + '/durees', json={'employe_id': heure, 'a_partir_de': '2026-11-01', 'motif': 'Essai'}), 503)
