"""992 — situation annuelle de l'IR : migration, accès et historique. PostgreSQL nonce, données fictives."""
from pathlib import Path
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_paie991_fin_contrat_isole import (application as application139, application138, application136, application135, application132, application131, V,
    application124, application123, application122, application121, application120, application119, application118, application117,
    application116, application115, application114, application113, application112, application111, application110, application109, application108,
    application107, application875, application873, application093, application092, application091, application090, application089, application087,
    migration, cles_coffre885, equipe, eq, ok, salarie, sortir)
from postgres_isole import verifier_cible_isolee
from recette_restauration_consolidee_084 import empreintes_tables

R = Path(__file__).resolve().parents[1]
I = '/api/employes/personnel/paie/regularisation-ir'
REPRISE = {'du': 1, 'au': 8, 'brut_imposable': '72000.00', 'base_frais': '72000.00', 'cotisations': '3777.60', 'ir_retenu': '2977.84', 'personnes_charge': 1, 'reference': 'Bulletins fictifs'}


def installer(app):
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    raw = app['engine'].raw_connection()
    try:
        raw.autocommit = True
        with raw.cursor() as cur:
            cur.execute((R / 'hisabpro-backend/140_paie_regularisation_ir.sql').read_text(encoding='utf8'))
    finally:
        raw.close()


def situation(eid, **k):
    return {'employe_id': eid, 'annee': 2026, 'seul_employeur': None, 'reprise': None, 'motif': 'Saisie fictive', **k}


def ligne(eq, eid, periode='2026-12-01'):
    return next((x for x in ok(eq['a'].get(I, params={'periode': periode}))['elements'] if x['employe_id'] == eid), None)


@pytest.fixture(scope='module')
def application(application139):
    avant = empreintes_tables(application139['engine'])
    installer(application139); installer(application139)  # rejouable
    apres = empreintes_tables(application139['engine'])
    assert all(apres[t] == h for t, h in avant.items())
    yield application139


def test_992_etats_successifs(application, eq):
    eid = salarie(eq, 'R992', '9000.00', 'mensuelle')
    assert ligne(eq, eid, '2026-11-01') is None                                                  # ni décembre, ni sortie
    x = ligne(eq, eid); assert x['etat'] == 'A_COMPLETER' and 'janvier' in x['message'] and 'novembre' in x['message']
    ok(eq['a'].post(I, json=situation(eid, reprise=REPRISE)), 201)
    x = ligne(eq, eid); assert x['etat'] == 'A_COMPLETER' and 'janvier' not in x['message'] and 'septembre' in x['message'] and (x['brut_connu'], x['ir_connu']) == ('72000.00', '2977.84')
    ok(eq['a'].post(I, json=situation(eid, reprise={**REPRISE, 'au': 11})), 201)
    assert ligne(eq, eid)['etat'] == 'PRET'                                                      # année entière : aucune confirmation demandée
    with application['engine'].connect() as db:
        assert db.scalar(text('SELECT count(*) FROM paie_ir_situations WHERE employe_id=:e'), {'e': eid}) == 2
    for q in ("UPDATE paie_ir_situations SET motif='x'", 'DELETE FROM paie_ir_situations'):
        with pytest.raises(DBAPIError):
            with application['engine'].begin() as db:
                db.execute(text(q))


def test_992_sortie_en_cours_d_annee(application, eq):
    eid = salarie(eq, 'S992', '9000.00', 'mensuelle'); sortir(eq, eid)
    ok(eq['a'].post(I, json=situation(eid, reprise={**REPRISE, 'au': 10})), 201)
    assert ligne(eq, eid) is None and ligne(eq, eid, '2026-11-01')['etat'] == 'A_CONFIRMER'
    ok(eq['a'].post(I, json=situation(eid, seul_employeur=False, reprise={**REPRISE, 'au': 10})), 201)
    assert ligne(eq, eid, '2026-11-01')['etat'] == 'AUTRE_EMPLOYEUR'
    ok(eq['a'].post(I, json=situation(eid, seul_employeur=True, reprise={**REPRISE, 'au': 10})), 201)
    assert ligne(eq, eid, '2026-11-01')['etat'] == 'PRET'


def test_992_refus(application, eq):
    eid = salarie(eq, 'T992', '9000.00', 'mensuelle')
    assert eq['l'].post(I, json=situation(eid)).status_code == 403
    ok(eq['a'].post(I, json=situation(999999)), 404); ok(eq['a'].post(I, json=situation(eid, annee=2025)), 422)
