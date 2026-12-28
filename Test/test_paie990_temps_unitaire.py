"""990 — salaire à l'heure, à la journée et temps partiel, résultats vérifiés à la main. Sans base de données."""
from datetime import date as d, time as t
from decimal import Decimal as D
import pytest
from pydantic import ValidationError
from services.paie_temps_moteur import DEFAUT, base_au_temps, elements, heures_journee, jours_travail, proposer, quantites, reglage_salarie
from services.personnel_pointage_service import Duree, Feuille

NOV = (d(2026, 11, 1), d(2026, 11, 30))   # le 1er est un dimanche
HUIT = (('08:00', '12:00'), ('14:00', '18:00'))
PARTIEL = reglage_salarie(DEFAUT, {'heures_semaine': D(24), 'jours': [1, 3, 5]})


def jour(j, *plages, ferie=False, mois=11):
    return {'date': d(2026, mois, j), 'ferie': ferie, 'plages': [(t.fromisoformat(a), t.fromisoformat(b)) for a, b in plages]}


def semaine(jours): return [jour(j, *HUIT) for j in jours]
def conge(a, b, demi=False, feries=()): return {'date_debut': d(2026, 11, a), 'date_fin': d(2026, 11, b), 'demi_journee': demi, 'jours_feries': list(feries)}


def payer(mode, jours, reglage=DEFAUT, **k):
    q, notes = quantites(*NOV, mode, jours, reglage, **k)
    return tuple(str(q[x]) for x in ('travail', 'feries', 'conges')), notes


def test_990_duree_du_salarie():
    assert reglage_salarie(DEFAUT, None) == DEFAUT and jours_travail(DEFAUT) == [1, 2, 3, 4, 5, 6]
    assert (PARTIEL['heures_annuelles'], heures_journee(PARTIEL)) == (D(1248), 8)   # 2 288 × 24 / 44
    assert DEFAUT['heures_semaine'] == 44 and 'jours_travail' not in DEFAUT
    assert reglage_salarie(DEFAUT, {'heures_semaine': None, 'jours': None}) == DEFAUT


@pytest.mark.parametrize('jours,attendu', [
    (semaine([2, 4, 6]), None),                                                                  # 24 h
    (semaine([2, 4, 6]) + [jour(7, ('08:00', '12:00'))], '4.00'),                                 # au-delà de sa durée
    (semaine([2, 4]) + [jour(6, ferie=True), jour(7, ('08:00', '12:00'))], '4.00'),              # vendredi férié : 16 h attendues
    (semaine([2, 4, 6]) + [jour(5, ferie=True)], None),                                          # férié un jour non travaillé : rien ne change
])
def test_990_heures_supplementaires_du_temps_partiel(jours, attendu):
    r = {k: str(v) for k, v in proposer(*NOV, [], jours, PARTIEL).items() if v}
    assert r == ({'hs_jour': attendu} if attendu else {})


def test_990_a_l_heure():
    jours = semaine([2, 3, 4, 5, 7]) + [jour(6, ferie=True)]
    assert payer('horaire', jours) == (('40.00', '7.33', '0.00'), [])
    q, _ = quantites(*NOV, 'horaire', jours, DEFAUT)
    b = base_au_temps('horaire', '20.00', q, DEFAUT)
    assert (b['base_payee'], b['base_mensuelle']) == ('946.60', '3813.33')                         # 800 + 146,60 ; 20 × 2 288 / 12
    assert [x['libelle'] for x in b['lignes']] == ['Heures travaillées : 40 h × 20,00 DH', 'Jours fériés payés : 7,33 h × 20,00 DH']
    # Les 3,33 h supplémentaires sont déjà dans les 40 h : seule la majoration de 25 % s'ajoute.
    e = elements('20.00', b['base_payee'], {'hs_jour': '3.33', 'heures_ferie': '2'}, DEFAUT, 5, 'horaire')
    assert [(x['libelle'], x['montant']) for x in e] == [('Majoration heures supplémentaires +25 % : 3,33 h', '16.65'),
                                                         ('Indemnité jour férié travaillé : 2 h', '40.00'), ("Prime d'ancienneté 5 %", '50.16')]


def test_990_a_la_journee():
    jours = semaine([2, 3, 4, 5]) + [jour(6, ferie=True), jour(7, ('08:00', '11:00'))]
    assert payer('journaliere', jours)[0] == ('4.50', '1.00', '0.00')                              # 3 h ≤ 3 h 40 : demi-journée
    q, _ = quantites(*NOV, 'journaliere', jours, DEFAUT)
    b = base_au_temps('journaliere', '150', q, DEFAUT)
    assert (b['base_payee'], b['base_mensuelle'], b['lignes'][0]['libelle']) == ('825.00', '3900.00', 'Jours travaillés : 4,5 jours × 150,00 DH')
    # Heure = 150 / 7,3333 = 20,4545 ; l'heure supplémentaire est payée en plus de la journée, à 125 %.
    assert elements('150', '825', {'hs_jour': '4'}, DEFAUT, 0, 'journaliere')[0]['montant'] == '102.27'


def test_990_jours_feries():
    ferie = jour(6, ferie=True)
    q, notes = payer('horaire', [ferie, *semaine([9])])
    assert q[1] == '0.00' and 'art. 219' in notes[0] and '06/11/2026' in notes[0]                  # rien dans les 13 jours d'avant
    assert payer('horaire', [ferie], precedents=[jour(24, *HUIT, mois=10)])[0][1] == '7.33'       # 13 jours avant
    assert payer('horaire', [ferie], precedents=[jour(23, *HUIT, mois=10)])[0][1] == '0.00'
    assert payer('horaire', [ferie], occupe_avant=True)[0][1] == '7.33'
    assert payer('horaire', [jour(20, ferie=True)], occupe_avant=True)[0][1] == '0.00'
    assert payer('horaire', semaine([2]) + [jour(6, *HUIT, ferie=True)])[0] == ('16.00', '0.00', '0.00')   # travaillé : heures + indemnité à part
    assert payer('horaire', semaine([2]) + [jour(6, ('08:00', '12:00'), ferie=True)])[0][:2] == ('12.00', '3.33')
    assert payer('horaire', semaine([7]) + [jour(8, ferie=True)])[0][1] == '0.00'                  # dimanche, jour de repos
    assert payer('horaire', semaine([2, 4]) + [jour(5, ferie=True)], PARTIEL)[0][1] == '0.00'      # jeudi non travaillé
    assert payer('horaire', semaine([2]) + [ferie], sortie=d(2026, 11, 5))[0][1] == '0.00'


def test_990_conges_et_saisie_a_la_main():
    assert payer('horaire', semaine([2]), absences_payees=[conge(9, 15)])[0] == ('8.00', '0.00', '44.00')   # une semaine, dimanche exclu
    assert payer('horaire', [], PARTIEL, absences_payees=[conge(9, 15)])[0][2] == '24.00'
    assert payer('journaliere', [], absences_payees=[conge(9, 9, demi=True)])[0][2] == '0.50'
    onze = d(2026, 11, 11)                                                                        # férié connu par le congé seul
    assert payer('journaliere', [], absences_payees=[conge(9, 14, feries=[onze])], feries_absences=[onze])[0] == ('0.00', '1.00', '5.00')
    q, notes = payer('journaliere', semaine([9]), absences_payees=[conge(9, 9)])
    assert q == ('1.00', '0.00', '0.00') and 'une seule fois' in notes[0]
    assert payer('horaire', [jour(6, ferie=True)], saisie=D('120.5'))[0] == ('120.50', '7.33', '0.00')
    assert payer('horaire', [jour(6, ferie=True)], saisie=D(120), heures_ferie=D(8))[0][:2] == ('120.00', '0.00')
    assert payer('horaire', [], saisie=D(0))[0] == ('0.00', '0.00', '0.00')


def test_990_mensuel_inchange():
    assert elements('9000.10', '9000.10', {'hs_jour': '10'}, DEFAUT, 0) == elements('9000.10', '9000.10', {'hs_jour': '10'}, DEFAUT, 0, 'mensuelle')
    # Temps partiel au mois : 3 000 × 12 / 1 248 = 28,8462 ; × 1,25 × 4.
    assert elements('3000', '3000', {'hs_jour': '4'}, PARTIEL, 0)[0]['montant'] == '144.23'


@pytest.mark.parametrize('k', [{'jours': None}, {'heures_semaine': None}, {'jours': [1, 1]}, {'jours': [0]}, {'jours': []}, {'jours': [1], 'heures_semaine': '25'}, {'a_partir_de': '2026-11-02'}])
def test_990_duree_refusee(k):
    with pytest.raises(ValidationError):
        Duree.model_validate({'employe_id': 1, 'a_partir_de': '2026-11-01', 'heures_semaine': '24', 'jours': [5, 1, 3], 'motif': 'Essai', **k})


def test_990_saisies_acceptees():
    assert Duree(employe_id=1, a_partir_de='2026-11-01', heures_semaine='24', jours=[5, 1, 3], motif='Essai').jours == [1, 3, 5]
    assert Duree(employe_id=1, a_partir_de='2026-11-01', motif='Retour').jours is None
    base = {'employe_id': 1, 'periode': '2026-11-01', 'quantite_travail': '120'}
    assert Feuille.model_validate({**base, 'mode_heures': 'MANUEL', 'note': 'Relevé'}).quantite_travail == 120
    for k in ({'mode_heures': 'MANUEL'}, {'mode_heures': 'POINTAGE', 'note': 'Relevé'}):
        with pytest.raises(ValidationError):
            Feuille.model_validate({**base, **k})
