"""987 — jours payés et droits à congé, calculs vérifiés à la main. Sans base de données."""
from datetime import date as d
from decimal import Decimal as D
import pytest
from pydantic import ValidationError
from services.paie_mois_service import frais_professionnels
from services.paie_presence_moteur import droits_conge, jours_absence, presence
from services.personnel_absences_service import Absence

NOV = (d(2026, 11, 1), d(2026, 11, 30))   # 25 jours hors dimanche


def absence(debut, fin, **k):
    return {'id': 1, 'date_debut': debut, 'date_fin': fin, 'demi_journee': False, 'jour_repos': 7, 'jours_feries': [], **k}


@pytest.mark.parametrize('entree,sortie,absences,payes,base', [
    (d(2020, 1, 1), None, [], '26', '9000.10'),
    (d(2026, 11, 1), None, [], '26', '9000.10'),
    (d(2026, 11, 2), None, [], '26', '9000.10'),                       # seul un dimanche manque
    (d(2026, 11, 16), None, [], '14', '4846.21'),                      # 12 jours manquants
    (d(2020, 1, 1), d(2026, 11, 14), [], '13', '4500.05'),             # 13 jours manquants, le 14 est travaillé
    (d(2026, 11, 26), None, [], '4', '1384.63'),                       # 21 manquants : 4 jours travaillés
    (d(2020, 1, 1), None, [absence(d(2026, 11, 9), d(2026, 11, 11))], '23', '7961.63'),
    (d(2020, 1, 1), None, [absence(d(2026, 11, 9), d(2026, 11, 9), demi_journee=True)], '25.5', '8827.02'),
    (d(2020, 1, 1), None, [absence(d(2026, 10, 1), d(2026, 12, 31))], '0', '0.00'),
])
def test_987_jours_payes(entree, sortie, absences, payes, base):
    r = presence(*NOV, entree, sortie, absences, '9000.10')
    assert (r['jours_payes'], r['base_payee']) == (payes, base), r


def test_987_repos_et_jours_feries_exclus():
    a = absence(d(2026, 11, 16), d(2026, 11, 22), jours_feries=[d(2026, 11, 18)])
    assert jours_absence(a) == 5 and jours_absence(a, d(2026, 11, 20), d(2026, 11, 30)) == 2


def test_987_droits_conge():
    r = droits_conge(d(2025, 1, 15), '0', d(2025, 7, 14), d(2025, 1, 15))
    assert r['total'] == D('7.5')                                       # cinq mois révolus
    assert droits_conge(d(2025, 1, 15), '0', d(2025, 7, 15))['total'] == 9
    assert droits_conge(d(2025, 1, 1), '2', d(2025, 3, 1), None, d(2010, 1, 1))['total'] == 6       # 2 jours par mois avant 18 ans
    r = droits_conge(d(2025, 1, 1), '0', d(2026, 1, 1), d(2015, 6, 1))
    assert (r['acquis'], r['anciennete']) == (18, 3)                    # dix ans au 01/06/2025 : 2 × 1,5
    assert droits_conge(d(2025, 1, 1), '0', d(2026, 1, 1), d(1970, 6, 1))['anciennete'] == 12


def test_987_taux_de_frais_sur_mois_complet():
    assert frais_professionnels('4000', '4000')[1] == 35
    assert frais_professionnels('4000', '4000', '5000')[1] == 25


@pytest.mark.parametrize('modif', [{'remuneree': False}, {'date_fin': '2026-11-01'}, {'demi_journee': True}, {'jours_feries': ['2026-12-01']},
                                   {'type_absence': 'ABSENCE_NON_JUSTIFIEE'}, {'type_absence': 'INCONNU'}])
def test_987_saisie_incoherente_refusee(modif):
    base = {'employe_id': 1, 'type_absence': 'CONGE_PAYE', 'remuneree': True, 'date_debut': '2026-11-09', 'date_fin': '2026-11-10', 'motif': 'x'}
    Absence(**base)
    with pytest.raises(ValidationError):
        Absence(**{**base, **modif})
