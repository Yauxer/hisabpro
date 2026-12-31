"""1000 — salaire minimum légal : montants des décrets et calculs vérifiés à la main."""
from datetime import date
from decimal import Decimal as D
import pytest
from services.paie_fin_contrat_moteur import SMIG_HORAIRE
from services.paie_smig_moteur import SMAG, SMIG, controler, montant_au
from services.paie_temps_moteur import DEFAUT, base_au_temps, heures_journee, reglage_salarie

NOV = date(2026, 11, 1)
AGRICOLE = {**DEFAUT, 'agricole': True}


def mois(base, paye=None):
    return {'base_mensuelle': base, 'base_payee': paye or base, 'jours_payes': '26'}


def temps(mode, taux, q, reglage=DEFAUT):
    return base_au_temps(mode, taux, {'travail': D(q), 'feries': D(0), 'conges': D(0)}, reglage)


def resume(r):
    return r and (r['etat'], r['minimum'], r['manque'])


@pytest.mark.parametrize('bareme,jour,attendu', [
    (SMIG, date(2024, 12, 31), None), (SMIG, date(2025, 1, 1), '17.10'), (SMIG, date(2025, 12, 31), '17.10'), (SMIG, date(2026, 1, 1), '17.92'), (SMIG, date(2027, 1, 1), '17.92'),
    (SMAG, date(2025, 3, 31), None), (SMAG, date(2025, 4, 1), '93.00'), (SMAG, date(2026, 3, 31), '93.00'), (SMAG, date(2026, 4, 1), '97.44')])
def test_1000_montants_des_decrets(bareme, jour, attendu):
    r = montant_au(bareme, jour)
    assert (r and str(r[1])) == attendu


@pytest.mark.parametrize('periode,presence,primes,attendu', [
    (NOV, mois('3000.00'), '0', ('SOUS_MINIMUM', '3416.75', '416.75')),                    # 17,92 × 2 288 / 12
    (NOV, mois('3416.75'), '0', None), (NOV, mois('3416.74'), '0', ('SOUS_MINIMUM', '3416.75', '0.01')),
    (NOV, mois('3000.00', '1500.00'), '0', ('SOUS_MINIMUM', '3416.75', '208.38')),         # 13/26 : 1 708,38 − 1 500
    (NOV, mois('9000.00', '346.15'), '0', None),                                           # un seul jour payé, au bon taux
    (NOV, mois('3000.00', '0.00'), '0', None),
    (NOV, mois('3000.00'), '100.00', ('SOUS_MINIMUM', '3416.75', '316.75')),
    (NOV, mois('3000.00'), '416.75', ('AVEC_PRIMES', '3416.75', '0.00')),
    (date(2025, 6, 1), mois('3260.40'), '0', None), (date(2025, 6, 1), mois('3260.39'), '0', ('SOUS_MINIMUM', '3260.40', '0.01')),   # 17,10 × 190,6667
    (date(2024, 12, 1), mois('9000.00'), '0', ('INCONNU', None, None)),
    (NOV, temps('horaire', '17.92', 98), '0', None), (NOV, temps('horaire', '17.91', 98), '0', ('SOUS_MINIMUM', '17.92', '0.98')),
    (NOV, temps('journaliere', '131.41', 10), '0', None), (NOV, temps('journaliere', '130.00', 10), '0', ('SOUS_MINIMUM', '131.41', '14.10'))])   # 44 / 6 × 17,92
def test_1000_hors_agriculture(periode, presence, primes, attendu):
    assert resume(controler(periode, presence, primes, DEFAUT)) == attendu


def test_1000_temps_partiel():
    r = reglage_salarie(DEFAUT, {'heures_semaine': D(24), 'jours': [1, 3, 5]})
    assert controler(NOV, mois('1863.68'), '0', r) is None                                  # 1 248 h / 12 = 104 h × 17,92
    assert resume(controler(NOV, mois('1800.00'), '0', r)) == ('SOUS_MINIMUM', '1863.68', '63.68')


@pytest.mark.parametrize('periode,presence,attendu', [
    (NOV, mois('2533.44'), None), (NOV, mois('2500.00'), ('SOUS_MINIMUM', '2533.44', '33.44')),      # 26 × 97,44
    (date(2026, 3, 1), mois('2418.00'), None), (date(2026, 4, 1), mois('2418.00'), ('SOUS_MINIMUM', '2533.44', '115.44')),   # 26 × 93
    (NOV, temps('journaliere', '97.00', 20), ('SOUS_MINIMUM', '97.44', '8.80')),
    (NOV, temps('horaire', '13.29', 44), None), (NOV, temps('horaire', '13.00', 44), ('SOUS_MINIMUM', '13.29', '12.76'))])   # 97,44 / 7,3333
def test_1000_agriculture(periode, presence, attendu):
    assert resume(controler(periode, presence, '0', AGRICOLE, heures_journee(AGRICOLE))) == attendu


def test_1000_agriculture_temps_partiel():
    journee = heures_journee(AGRICOLE)
    courtes = reglage_salarie(AGRICOLE, {'heures_semaine': D(24), 'jours': [1, 2, 3, 4, 5, 6]})        # 4 h par jour : 24/44 d'une journée
    assert resume(controler(NOV, mois('1000.00'), '0', courtes, journee)) == ('SOUS_MINIMUM', '1381.88', '381.88')
    entieres = reglage_salarie(AGRICOLE, {'heures_semaine': D(24), 'jours': [1, 3, 5]})                # 8 h : une journée entière, 13 par mois
    assert resume(controler(NOV, mois('1000.00'), '0', entieres, journee)) == ('SOUS_MINIMUM', '1266.72', '266.72')


def test_1000_messages():
    m = controler(NOV, mois('3000.00'), '0', DEFAUT, type_contrat='CDI')['message']
    assert m == ("Salaire sous le minimum légal : 3 000,00 DH par mois au contrat, au lieu de 3 416,75 DH au moins (17,92 DH l'heure, décret n° 2.25.983). "
                 "Il manque 416,75 DH sur ce mois (Code du travail, art. 356 à 361).")
    assert 'ANAPEC' in controler(NOV, mois('3000.00'), '0', DEFAUT, type_contrat='ANAPEC')['message']
    assert 'remboursement de frais' in controler(NOV, mois('3000.00'), '500', DEFAUT)['message']
    m = controler(date(2027, 1, 1), mois('3000.00'), '0', DEFAUT)['message']
    assert 'depuis le 01/01/2026' in m and 'décret plus récent' in m
    assert SMIG_HORAIRE == {2026: D('17.92')}
