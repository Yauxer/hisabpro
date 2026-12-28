"""992 — régularisation annuelle de l'IR, résultats vérifiés à la main. Sans base de données."""
from datetime import date as d
import pytest
from pydantic import ValidationError
from services.paie_ir_regularisation_moteur import calculer, frais_habituels, mois_manquants, reduction_famille
from services.paie_ir_regularisation_service import Reprise, concerne, message_resultat


def mois(n, ir='372.23', brut='9000', cot='472.20', personnes=1, base=None):
    return {'mois': [n], 'brut_imposable': brut, 'base_frais': base or brut, 'cotisations': cot, 'autres': '0', 'frais': None, 'personnes': personnes, 'ir': ir}


def test_992_salaire_constant():
    r = calculer([mois(n, '0' if n == 12 else '372.23') for n in range(1, 13)])
    # 108 000 − 5 666,40 − 27 000 = 75 333,60, arrondi 75 340 ; 2 000 + 15 340 × 20 % = 5 068 ; − 600.
    assert (r['taux_frais'], r['rni'], r['base_arrondie'], r['impot_avant_reduction'], r['impot_annuel']) == (25, '75333.60', '75340.00', '5068.00', '4468.00'), r
    assert (r['deja_retenu'], r['ir_du_mois'], r['trop_retenu']) == ('4094.53', '373.47', '0.00')


def test_992_annee_incomplete_sans_prorata():
    r = calculer([mois(n, '0' if n == 12 else '422.23', personnes=0) for n in range(9, 13)])
    # 36 000 DH : frais 35 % ; revenu net 21 511,20, sous 40 000 DH.
    assert (r['taux_frais'], r['rni'], r['impot_annuel'], r['ir_du_mois'], r['trop_retenu']) == (35, '21511.20', '0.00', '0.00', '1266.69'), r


def test_992_prime_de_fin_d_annee_et_plafond_des_frais():
    r = calculer([mois(n, '0') for n in range(1, 12)] + [mois(12, '0', '99000', '2506.20')])
    # 198 000 × 25 % = 49 500, limité à 35 000 ; net 155 299,60 → 155 300 ; 12 000 + 55 300 × 34 % = 30 802 ; − 600.
    assert (r['frais_professionnels'], r['rni'], r['impot_annuel']) == ('35000.00', '155299.60', '30202.00'), r


def test_992_seuil_des_78000():
    exact = calculer([mois(n, '0', '6500', '0', 0) for n in range(1, 13)]); assert (exact['taux_frais'], exact['frais_professionnels']) == (35, '27300.00')
    dessus = calculer([mois(n, '0', '6500.01', '0', 0) for n in range(1, 13)]); assert dessus['taux_frais'] == 25


def test_992_famille_change_en_cours_d_annee():
    assert reduction_famille({m: 1 if m < 7 else 2 for m in range(1, 13)}) == 900
    assert reduction_famille({9: 2, 12: 3}) == 10 * 100 + 2 * 150                               # janvier à octobre : 2 ; novembre et décembre : 3
    assert reduction_famille({1: 9}) == 3600


def test_992_avantages_hors_frais():
    r = calculer([mois(n, '0', '6000', '0', 0, base='5000') for n in range(1, 13)]); assert (r['taux_frais'], r['frais_professionnels']) == (35, '21000.00')


def test_992_frais_particuliers_reperes():
    assert frais_habituels('9000', '2250') and frais_habituels('6000', '2100.00') and frais_habituels('20000', '2916.66')
    assert not frais_habituels('6000', '2700')


def test_992_mois_manquants_et_dernier_mois():
    assert mois_manquants(3, 11, {3, 4, 6, 7, 8, 9, 10, 11}) == [5]
    e = {'date_sortie_approuvee': d(2026, 11, 14)}
    assert concerne(e, d(2026, 11, 1)) and not concerne(e, d(2026, 10, 1)) and concerne({'date_sortie_approuvee': None}, d(2026, 12, 1)) and not concerne({'date_sortie_approuvee': None}, d(2026, 11, 1))


def test_992_message_trop_retenu_et_reste():
    r = {'impot_annuel': '0.00', 'deja_retenu': '10.00', 'trop_retenu': '10.00', 'reste_a_retenir': '0.00'}
    assert '241 bis' in message_resultat(r) and 'il reste 5,00' in message_resultat({**r, 'trop_retenu': '0.00', 'reste_a_retenir': '5.00'})


@pytest.mark.parametrize('faux', [{'du': 5, 'au': 4}, {'au': 12}, {'base_frais': '80000'}, {'ir_retenu': '79000'}, {'reference': ''}, {'inconnu': 1}])
def test_992_reprise_stricte(faux):
    bon = {'du': 1, 'au': 8, 'brut_imposable': '72000', 'base_frais': '72000', 'cotisations': '3777.60', 'ir_retenu': '2977.84', 'personnes_charge': 1, 'reference': 'Bulletins fictifs'}
    Reprise(**bon)
    with pytest.raises(ValidationError):
        Reprise(**{**bon, **faux})
