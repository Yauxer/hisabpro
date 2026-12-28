"""991 — indemnités de fin de contrat, résultats vérifiés à la main. Sans base de données."""
from datetime import date as d
from decimal import Decimal as D
import pytest
from pydantic import ValidationError
from services.paie_fin_contrat_moteur import anciennete, calculer, heures_licenciement, jours_conge, preavis_legal
from services.personnel_fin_contrat_service import Saisie

SORTIE = d(2026, 11, 14)


def saisie(**k):
    return {**Saisie(motif='LICENCIEMENT', categorie='EMPLOYE', jours_conge='10', salaire_mensuel='9000', salaire_moyen='9000').model_dump(), **k}


def calcul(entree=d(2025, 12, 15), cdi=True, heures=2288, **k):
    r, erreurs = calculer(saisie(**k), entree, SORTIE, cdi, heures)
    return r, erreurs, {x['code']: (x['montant'], x['hors_ir'], x['hors_cnss']) for x in r['lignes']}


def test_991_anciennete_dernier_jour_compris():
    assert anciennete(d(2025, 11, 15), SORTIE) == (1, False, 12)
    assert anciennete(d(2025, 11, 14), SORTIE) == (1, True, 12)
    assert anciennete(d(2025, 11, 16), SORTIE) == (0, True, 11)


@pytest.mark.parametrize('entree,cadre,employe', [(d(2026, 1, 1), (1, 0), (0, 8)), (d(2025, 11, 15), (2, 0), (1, 0)), (d(2021, 11, 15), (2, 0), (1, 0)), (d(2021, 11, 14), (3, 0), (2, 0))])
def test_991_preavis_du_decret(entree, cadre, employe):
    assert (preavis_legal('CADRE', entree, SORTIE), preavis_legal('EMPLOYE', entree, SORTIE)) == (cadre, employe)


@pytest.mark.parametrize('entree,heures', [(d(2026, 5, 16), 0), (d(2026, 5, 15), 96), (d(2021, 11, 15), 480), (d(2021, 11, 14), 624), (d(2016, 11, 15), 1200), (d(2011, 11, 15), 2160), (d(2010, 3, 15), 2640)])
def test_991_heures_par_tranche_art_53(entree, heures):
    assert sum(x['heures'] for x in heures_licenciement(entree, SORTIE)) == heures


def test_991_conges_mois_commence_et_conditions():
    entree = d(2025, 12, 15)
    assert jours_conge('10', d(2026, 1, 1), entree, SORTIE) == D('11.5')                        # novembre commencé
    assert jours_conge('10', d(2026, 1, 1), entree, SORTIE, d(2010, 1, 1)) == D('12')           # moins de 18 ans
    assert jours_conge('3', d(2026, 9, 1), d(2026, 9, 1), SORTIE) == D('3')                     # moins de six mois : mois complets seulement
    assert jours_conge('3', d(2026, 10, 20), d(2026, 10, 20), SORTIE) == 0 and jours_conge(None, None, entree, SORTIE) is None
    assert jours_conge('-4', d(2026, 1, 1), entree, SORTIE) == 0


def test_991_licenciement_avec_preavis():
    r, erreurs, x = calcul(preavis_jours=8)
    # 9 000 / 26 × 10 ; 9 000 / 30 × 8 ; 9 000 × 12 / 2 288 × 96.
    assert not erreurs and x == {'CONGES_NON_PRIS': ('3461.54', '0.00', '0.00'), 'PREAVIS': ('2400.00', '0.00', '0.00'), 'LICENCIEMENT': ('4531.47', '4531.47', '0.00')}
    assert (r['total'], r['hors_ir'], r['hors_cnss']) == ('10393.01', '4531.47', '0.00') and any('CNSS' in n for n in r['notes'])
    _, _, x = calcul(delegue=True); assert x['LICENCIEMENT'][0] == '9062.94'
    _, _, x = calcul(heures=1144); assert x['LICENCIEMENT'][0] == '9062.94'                      # mi-temps payé 9 000 : heure deux fois plus chère


def test_991_conciliation_exonere_de_cnss_et_plafond_commun():
    r, erreurs, x = calcul(accord='CONCILIATION', reference_accord='PV fictif', licenciement_convenu=D(700000), dommages=D(500000))
    assert not erreurs and x['LICENCIEMENT'] == ('700000.00',) * 3 and x['DOMMAGES'] == ('500000.00', '300000.00', '300000.00')
    assert r['hors_ir'] == '1000000.00' and any('1 000 000' in n for n in r['notes'])


def test_991_refus():
    assert 'minimum légal' in calcul(licenciement_convenu=D(100))[1][0]
    assert 'référence' in calcul(accord='DECISION')[1][0]
    assert 'dommages' in calcul(dommages=D(100))[1][0].lower()
    assert 'raison' in calcul(motif='DEMISSION', preavis_mois=1)[1][0].lower() and not calcul(motif='DEMISSION', preavis_mois=1, preavis_reference='Dispense écrite')[1]
    assert calcul(motif='DEMISSION', licenciement_convenu=D(5000))[1]


@pytest.mark.parametrize('motif', ['DEMISSION', 'FAUTE_GRAVE', 'FIN_CDD', 'FIN_ESSAI', 'RETRAITE', 'DECES', 'AUTRE'])
def test_991_autres_motifs_seulement_les_conges(motif):
    _, erreurs, x = calcul(motif=motif)
    assert not erreurs and list(x) == ['CONGES_NON_PRIS']


def test_991_cdd_rompu_et_moins_de_six_mois_signales():
    r, _, x = calcul(cdi=False); assert 'LICENCIEMENT' not in x and any('article 33' in n for n in r['notes'])
    r, _, x = calcul(entree=d(2026, 8, 1)); assert 'LICENCIEMENT' not in x and any('six mois' in n for n in r['notes'])


def test_991_saisie_stricte():
    for k in ({'jours_conge': '-1'}, {'salaire_mensuel': '-1'}, {'motif': 'X'}, {'preavis_mois': 13}, {'inconnu': 1}):
        with pytest.raises(ValidationError):
            Saisie(**{'motif': 'DEMISSION', 'categorie': 'CADRE', 'jours_conge': '1', 'salaire_mensuel': '1', 'salaire_moyen': '1', **k})
