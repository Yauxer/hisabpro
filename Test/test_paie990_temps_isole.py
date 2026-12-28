"""990 — salaire à l'heure, à la journée et temps partiel reliés à la paie. PostgreSQL nonce, données fictives."""
from pathlib import Path
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_paie988_pointage_isole import (application as application136, application135, application132, application131, V,
    application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, equipe, eq, ok, B, brut, codes, demande, A, P, HUIT, feuille, reglage, lire)
from test_personnel_workflow877_isole import W, creation, proposition, soumettre, approuver
from postgres_isole import verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables

R = Path(__file__).resolve().parents[1]


def installer(app):
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            cur.execute((R / 'hisabpro-backend/138_paie_temps_partiel_horaire.sql').read_text(encoding='utf8'))
    finally:
        raw.close()


def salarie(eq, m, montant='20.00', periodicite='horaire', entree='2025-12-15'):
    e = ok(eq['a'].post(W, json=creation(m, nom='Salarié FICTIF990 ' + m, date_embauche=entree)), 201); eid = e['employe_id']
    soumettre(eq['a'], e['demande']['id'], 0); approuver(eq, e['demande']['id'], 0)
    c = proposition(eq, eid, 1, 'CONTRAT', {'type_contrat': 'CDI', 'date_effet': '2026-01-01', 'date_debut': '2026-01-01', 'reference_justificatif': 'CONTRAT-' + m})
    soumettre(eq['a'], c['id'], 1); approuver(eq, c['id'], 1); cid = ok(eq['a'].get(f'{W}/{eid}?au=2026-11-01'))['contrat']['id']
    r = proposition(eq, eid, 2, 'REMUNERATION', {'contrat_version_id': cid, 'montant': montant, 'date_effet': '2026-01-01', 'periodicite': periodicite, 'reference_justificatif': 'REM-' + m})
    soumettre(eq['a'], r['id'], 2); approuver(eq, r['id'], 2)
    return eid


def pointer(eq, corps):
    f = ok(eq['a'].post(P, json=corps), 201)
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Accord', 'revision': f['revision']}))
    return f


@pytest.fixture(scope='module')
def application(application136):
    avant = empreintes_tables(application136['engine'])
    installer(application136); installer(application136)  # rejouable
    apres = empreintes_tables(application136['engine'])
    assert all(apres[t] == h for t, h in avant.items())
    yield application136


def test_990_salaire_a_l_heure(application, eq):
    eid = salarie(eq, 'H990')
    assert codes(brut(eq, eid)) == {'POINTAGE_REQUIS'} and codes(brut(eq, eid, prorata=False)) == {'BASE_NON_MENSUELLE'}
    jours = [{'date': f'2026-11-{j:02}', 'plages': HUIT} for j in (2, 3, 4, 5, 7)] + [{'date': '2026-11-06', 'ferie': True, 'plages': []}]
    corps = {**feuille(eid, jours=[]), 'jours': jours}
    f = ok(eq['a'].post(P, json=corps), 201); assert codes(brut(eq, eid)) == {'POINTAGE_EN_ATTENTE'}
    v = lire(eq, eid); assert (v['periodicite'], v['temps_paye']) == ('horaire', {'travail': '40', 'feries': '7.33', 'conges': '0', 'notes': []})
    ok(eq['b'].post(f'{P}/{f["id"]}/approuver', json={'motif': 'Accord', 'revision': 1}))
    x = brut(eq, eid)                                                                               # 800 + 146,60 + 3,33 × 5
    assert (x['presence']['base_payee'], x['elements'][0]['montant'], x['brut']) == ('946.60', '16.65', '963.25'), x
    c = ok(eq['a'].post(A, json=demande(eid, '2026-11-09', '2026-11-14', type_absence='CONGE_PAYE', remuneree=True)), 201)
    assert codes(brut(eq, eid)) == {'ABSENCES_EN_ATTENTE'}
    ok(eq['b'].post(f'{A}/{c["id"]}/approuver', json={'motif': 'Accord'}))
    x = brut(eq, eid); assert x['presence']['quantites'] == {'travail': '40', 'feries': '7.33', 'conges': '44'} and x['brut'] == '1843.25'


def test_990_salaire_a_la_journee_et_saisie_a_la_main(application, eq):
    eid = salarie(eq, 'J990', '150.00', 'journaliere')
    manuel = {**feuille(eid, jours=[]), 'mode_heures': 'MANUEL', 'note': 'Relevé fictif'}
    ok(eq['a'].post(P, json=manuel), 400); ok(eq['a'].post(P, json={**manuel, 'quantite_travail': '32'}), 400)
    f = pointer(eq, {**manuel, 'quantite_travail': '22.5', 'hs_jour': '4'})
    x = brut(eq, eid)                                                                               # 3 375 + 4 × 20,4545 × 1,25
    assert (x['presence']['lignes'], x['elements'][0]['montant'], x['brut']) == ([{'libelle': 'Jours travaillés : 22,5 jours × 150,00 DH', 'montant': '3375.00'}], '102.27', '3477.27')
    with pytest.raises(DBAPIError), application['engine'].begin() as db:
        db.execute(text('UPDATE personnel_pointages SET quantite_travail=1 WHERE id=:i'), {'i': f['id']})
    zero = salarie(eq, 'Z990'); pointer(eq, feuille(zero, jours=[])); assert codes(brut(eq, zero)) == {'TEMPS_NUL'}
    mois = salarie(eq, 'S990', '9000.10', 'mensuelle')
    ok(eq['a'].post(P, json={**manuel, 'employe_id': mois, 'quantite_travail': '10'}), 400)


def test_990_temps_partiel(application, eq):
    eid = salarie(eq, 'P990', '3000.00', 'mensuelle')
    duree = {'employe_id': eid, 'a_partir_de': '2026-11-01', 'heures_semaine': '24', 'jours': [1, 3, 5], 'motif': 'Temps partiel fictif'}
    ok(eq['l'].post(P + '/durees', json=duree), 403)
    ok(eq['b'].post(P + '/durees', json=duree), 201)
    jours = [{'date': f'2026-11-{j:02}', 'plages': HUIT} for j in (2, 4, 6)] + [{'date': '2026-11-07', 'plages': [['08:00', '12:00']]}]
    f = pointer(eq, {**feuille(eid, jours=[]), 'jours': jours}); assert f['hs_jour'] == '4'
    assert brut(eq, eid)['brut'] == '3144.23'                                                       # 3 000 + 4 × 28,8462 × 1,25
    v = lire(eq, eid); assert v['reglage']['heures_semaine'] == '24' and v['temps_paye'] is None
    assert [j['repos'] for j in v['jours'][1:8]] == [False, True, False, True, False, True, True]
    ligne = next(e for e in ok(eq['a'].get(P, params={'periode': '2026-11-01'}))['elements'] if e['employe_id'] == eid)
    assert (ligne['duree']['heures_semaine'], ligne['duree']['jours']) == ('24', [1, 3, 5])
    avant = next(e for e in ok(eq['a'].get(P, params={'periode': '2026-10-01'}))['elements'] if e['employe_id'] == eid); assert avant['duree'] is None
    ok(eq['b'].post(P + '/durees', json={**duree, 'heures_semaine': None, 'jours': None, 'motif': 'Retour au temps complet'}), 201)
    assert lire(eq, eid)['reglage']['heures_semaine'] == '44'
    for ordre in ('UPDATE personnel_durees_travail SET heures_semaine=10', 'DELETE FROM personnel_durees_travail', 'TRUNCATE personnel_durees_travail'):
        with pytest.raises(DBAPIError), application['engine'].begin() as db:
            db.execute(text(ordre))
