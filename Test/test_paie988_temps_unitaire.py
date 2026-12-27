"""988 — heures supplémentaires et ancienneté, résultats vérifiés à la main. Sans base de données."""
from datetime import date as d, time as t, timedelta
from decimal import Decimal as D
import pytest
from pydantic import ValidationError
from services.paie_temps_moteur import DEFAUT, anciennete, elements, heures_jour, periodes, proposer
from services.personnel_pointage_service import Feuille, Reglage

NOV = (d(2026, 11, 1), d(2026, 11, 30))   # le 1er est un dimanche ; semaines complètes : 2-8, 9-15, 16-22, 23-29


def jour(j, *plages, ferie=False, mois=11):
    return {'date': d(2026, mois, j), 'ferie': ferie, 'plages': [(t.fromisoformat(a), t.fromisoformat(b)) for a, b in plages]}


HUIT = (('08:00', '12:00'), ('14:00', '18:00'))
def semaine(jours, **k): return [jour(j, *HUIT, **k) for j in jours]
def heures(jours, precedents=(), reglage=DEFAUT, **k):
    return {c: str(v) for c, v in proposer(*NOV, list(precedents), jours, reglage, **k).items() if v}


@pytest.mark.parametrize('jours,attendu', [
    (semaine(range(2, 7)), {}),                                                                # 40 h
    (semaine(range(2, 8)), {'hs_jour': '4.00'}),                                                # 48 h : 4 h au-delà de 44
    (semaine(range(2, 7)) + [jour(7, ('16:00', '00:00'))], {'hs_jour': '1.00', 'hs_nuit': '3.00'}),  # 44e heure à 20 h, nuit dès 21 h
    (semaine(range(2, 8)) + [jour(8, ('08:00', '10:00'))], {'hs_jour': '4.00', 'hs_repos_jour': '2.00'}),
    (semaine(range(2, 8)) + [jour(8, ('04:00', '07:00'))], {'hs_jour': '4.00', 'hs_repos_jour': '1.00', 'hs_repos_nuit': '2.00'}),
    ([jour(8, *HUIT)], {}),                                                                     # dimanche seul : 8 h dans la semaine
    # Vendredi 6 férié : seuil 44 - 44/6 = 36 h 40 ; 40 h faites les autres jours, 8 h le jour férié.
    (semaine([2, 3, 4, 5, 7]) + [jour(6, ferie=True)], {'hs_jour': '3.33'}),
    (semaine([2, 3, 4, 5, 7]) + [jour(6, *HUIT, ferie=True)], {'hs_jour': '3.33', 'heures_ferie': '8.00'}),
    (semaine([30]), {}),                                                                         # semaine finie en décembre
])
def test_988_heures_proposees(jours, attendu):
    assert heures(jours) == attendu


def test_988_semaine_a_cheval_conge_sortie_et_agricole():
    octobre = semaine(range(26, 32), mois=10)                                                     # 26-31 octobre, dimanche 1er novembre
    assert heures([], octobre) == {'hs_jour': '4.00'}
    assert heures([], semaine(range(19, 25), mois=10)) == {}                                      # semaine payée en octobre
    assert heures(semaine(range(2, 7)), reduits={d(2026, 11, 7): D(1)}) == {'hs_jour': '3.33'}  # congé payé le samedi
    fin = semaine([30]) + semaine(range(23, 29))
    assert heures(fin) == {'hs_jour': '4.00'}
    longue = [jour(30, ('06:00', '20:00'))]
    assert heures(longue, sortie=d(2026, 11, 30)) == {'hs_jour': '6.67'}                          # seuil réduit à une journée : 7 h 20
    nuit = semaine(range(2, 7)) + [jour(7, ('16:00', '00:00'))]
    assert heures(nuit, reglage={**DEFAUT, 'agricole': True}) == {'hs_nuit': '4.00'}              # nuit dès 20 h
    assert heures(semaine(range(2, 7)), reglage={**DEFAUT, 'heures_semaine': D(39)}) == {'hs_jour': '1.00'}


def test_988_horaires_de_nuit_et_chevauchement():
    assert heures_jour(jour(2, ('22:00', '06:00'))) == 8
    assert periodes([jour(2, ('22:00', '06:00'))])[0][1].date() == d(2026, 11, 3)
    with pytest.raises(ValueError, match='chevauchent'):
        periodes([jour(2, ('22:00', '06:00')), jour(3, ('05:00', '09:00'))])


@pytest.mark.parametrize('entree,au,attendu', [
    (d(2024, 12, 1), d(2026, 11, 30), (1, 0)), (d(2024, 11, 30), d(2026, 11, 30), (2, 5)), (d(2021, 12, 1), d(2026, 11, 30), (4, 5)),
    (d(2021, 11, 15), d(2026, 11, 30), (5, 10)), (d(2014, 11, 1), d(2026, 11, 30), (12, 15)), (d(2006, 11, 1), d(2026, 11, 30), (20, 20)),
    (d(2001, 11, 1), d(2026, 11, 30), (25, 25)), (d(2024, 2, 29), d(2026, 2, 28), (2, 5)), (None, d(2026, 11, 30), (0, 0)), (d(2027, 1, 1), d(2026, 11, 30), (0, 0))])
def test_988_paliers_anciennete(entree, au, attendu):
    assert anciennete(entree, au) == attendu


def test_988_montants():
    # Salaire horaire : 9 000,10 × 12 / 2 288 = 47,2033…
    r = elements('9000.10', '9000.10', {'hs_jour': D(10), 'hs_nuit': D(2), 'heures_ferie': D(8)}, DEFAUT, 5)
    assert [(x['code'], x['montant']) for x in r] == [('HS_JOUR', '590.04'), ('HS_NUIT', '141.61'), ('HEURES_FERIE', '377.63'), ('PRIME_ANCIENNETE', '505.47')]
    assert r[0]['libelle'] == 'Heures supplémentaires +25 % : 10 h' and r[0]['salaire_horaire'] == '47.20'
    assert elements('9000.10', '4846.21', None, DEFAUT, 10)[0]['montant'] == '484.62'             # mois incomplet : base payée
    assert elements('9000.10', '0.00', None, DEFAUT, 5) == [] and elements('9000.10', '9000.10', None, DEFAUT, 0) == []


def test_988_saisies_refusees():
    base = {'employe_id': 1, 'periode': '2026-11-01'}
    for faux in ({'periode': '2026-11-02'}, {'jours': [{'date': '2026-12-01', 'plages': [['08:00', '12:00']]}]}, {'hs_jour': '2'},
                 {'mode_heures': 'MANUEL', 'hs_jour': '2'}, {'mode_heures': 'MANUEL', 'hs_jour': '-1', 'note': 'x'},
                 {'jours': [{'date': '2026-11-02', 'plages': [['08:00', '08:00']]}]}, {'jours': [{'date': '2026-11-02'}, {'date': '2026-11-02'}]}):
        with pytest.raises(ValidationError):
            Feuille(**{**base, **faux})
    assert Feuille(**base, jours=[{'date': '2026-11-02'}]).jours == []                            # jour vide non conservé
    societe = {'a_partir_de': '2026-11-01', 'anciennete': True, 'heures_semaine': '44', 'heures_annuelles': '2288', 'jour_repos': 7, 'agricole': False, 'motif': 'm'}
    Reglage(**societe)
    for faux in ({'jour_repos': None}, {'a_partir_de': '2026-11-15'}, {'heure_debut': '08:00'}, {'employe_id': 3}, {'date_anciennete': '2020-01-01'}):
        with pytest.raises(ValidationError):
            Reglage(**{**societe, **faux})
