"""986 — attestation de salaire : net repris du dernier bulletin validé, avant retenue d'avance. PG nonce, données fictives."""
from decimal import Decimal
import pytest
from test_paie968_bulletins_isole import (
    application as application131, application124, application123, application122, application121, application120, application119, application118,
    application117, application116, application115, application114, application113, application112, application111, application110, application109,
    application108, application107, application875, application873, application093, application092, application091, application090, application089,
    application087, migration, cles_coffre885, equipe, ok, source, corps, B)
from test_personnel_workflow877_isole import W, proposition, soumettre, approuver, grant
from test_personnel986_fiche_documents_isole import installer, pdf, SIGN, SENS
from services.personnel_documents_service import mad


@pytest.fixture(scope='module')
def application(application131):
    installer(application131)
    yield application131


def test_986_net_du_dernier_bulletin(application, equipe):
    eq = equipe; a = eq['a']; eid, c = source(eq)
    for u in (eq['uid'], eq['bid']):
        grant(a, u, SENS)
    d = ok(a.get(f'{W}/{eid}')); rev = d['revision']
    p = proposition(eq, eid, rev, 'DOSSIER', {'nom': d['nom'], 'poste': 'Poste fictif', 'civilite': 'M', 'cin': 'NET986'})
    soumettre(a, p['id'], rev); approuver(eq, p['id'], rev)
    b = ok(a.post(B + '/bulletins', json=corps(c['id'])), 201)['contenu']
    net = Decimal(b['brut']) - Decimal(b['cotisations_salariales']) - Decimal('497.02')
    D = f'{W}/{eid}/documents'
    assert ok(a.get(D))['net_disponible'] == 'novembre 2026'
    t = pdf(a.post(D + '/attestation_salaire', json={**SIGN, 'date_document': '2026-12-27', 'inclure_net': True}))
    assert mad(net) in t and 'novembre 2026' in t and '9 000,10 MAD' in t
