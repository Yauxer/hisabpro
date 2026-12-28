"""997 — clôture 2025, affectation 2026 et rapprochements de la liasse, sur base PostgreSQL isolée."""
import uuid

import httpx

from test_e2e_facturation_isole import application
from test_e2e_liasse996_isole import ok


def controles(api, annee):
    d = ok(api.get(f'/api/etats/liasse/{annee}'))
    return d, {c['code']: c for c in d['controles']['items']}


def test_997_affectation_reelle_et_ecriture_directe(application):
    s = uuid.uuid4().hex[:8]
    with httpx.Client(base_url=application['api_url'], timeout=60) as api:
        api.headers['Authorization'] = 'Bearer ' + ok(api.post('/api/auth/register', json={'nom': 'Affectation fictive', 'email': f'aff-{s}@example.com',
            'password': 'Affectation997!', 'raison_sociale': 'Affectation fictive ' + s}))['access_token']
        ok(api.patch('/api/societe/moi', json={'exercice_debut': 2025, 'capital_social': 10000, 'forme_juridique': 'SARL'}))

        def ecrire(date, ref, *lignes):
            e = ok(api.post('/api/ecritures', json={'date': date, 'journal': 'OD', 'reference': ref, 'libelle': 'Écriture fictive ' + ref,
                'lignes': [{'compte': c, 'debit': d, 'credit': k} for c, d, k in lignes]}), 201)
            ok(api.post(f"/api/ecritures/{e['id']}/valider"))
        ecrire('2025-01-01', 'CAP', ('5141', 10000, 0), ('1111', 0, 10000))
        ecrire('2025-06-01', 'VTE', ('5141', 5000, 0), ('71241', 0, 5000))
        ok(api.post('/api/cloture/cloturer', params={'exercice': 2025}))
        origine, c = controles(api, 2025)
        assert c['AFFECTATION_RESULTAT']['ok'] and 'non applicable' in c['AFFECTATION_RESULTAT']['details'] and c['TABLEAUX_BILAN']['ok']
        net = origine['etats']['cpc']['resultat_net']; assert net > 1000
        # résultat reporté par les à-nouveaux, pas encore affecté
        _, c = controles(api, 2026)
        assert c['AFFECTATION_RESULTAT']['ok'] and c['TABLEAUX_OUVERTURE']['ok'], c
        reserve = round(net * 0.05 + 0.005, 2)
        ok(api.post('/api/cloture/affecter-resultat', params={'exercice_origine': 2025}, json={'date_decision': '2026-06-30', 'date_affectation': '2026-06-30',
            'reference_decision': 'PV-FICTIF-997', 'organe_decision': 'Associé unique fictif', 'reserve_legale': reserve, 'autres_reserves': 0,
            'report_a_nouveau': round(net - reserve - 500, 2), 'dividendes': 500}))
        _, c = controles(api, 2026)
        assert c['AFFECTATION_RESULTAT']['ok'], c['AFFECTATION_RESULTAT']
        # C2 déclarée « Néant » alors que l'affectation existe
        ok(api.put('/api/etats/etic/2026/C2', json={'contenu': {'neant': True}}))
        assert 'C2' in controles(api, 2026)[1]['AFFECTATION_RESULTAT']['details']
        # prélèvement direct sur le report à nouveau, hors décision d'affectation : signalé, jamais bloquant
        ecrire('2026-07-01', 'DIRECT', ('1161', 200, 0), ('5141', 0, 200))
        d, c = controles(api, 2026)
        assert not c['AFFECTATION_RESULTAT']['ok'] and 'écart -200.00' in c['AFFECTATION_RESULTAT']['details'] and not c['AFFECTATION_RESULTAT']['bloquant']
        r = api.get('/api/etats/liasse/2026/xlsx'); assert r.status_code == 200 and r.content[:2] == b'PK'
