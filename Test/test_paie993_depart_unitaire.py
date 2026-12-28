"""993 — départ volontaire et prime de retraite, résultats vérifiés à la main. Sans base de données."""
from datetime import date as d
from decimal import Decimal as D
import pytest
from services.paie_fin_contrat_moteur import calculer, plafond_cnss
from services.paie_ir_regularisation_moteur import calculer as annee
from services.paie_ir_regularisation_service import message_resultat
from services.personnel_fin_contrat_service import Saisie

PLAFOND = plafond_cnss(2026)


def calcul(motif, naissance=None, **k):
    s = {**Saisie(motif=motif, categorie='EMPLOYE', jours_conge='0', salaire_mensuel='9000', salaire_moyen='9000', indemnite_reference='Accord fictif', plafond_cnss=PLAFOND).model_dump(), **k}
    r, erreurs = calculer(s, d(2010, 1, 1), d(2026, 11, 14), True, 2288, naissance)
    return r, erreurs, {x['code']: (x['montant'], x['hors_ir'], x['hors_cnss']) for x in r['lignes']}


def test_993_plafond_cnss():
    assert PLAFOND == D('37273.60') and plafond_cnss(2027) is None                               # 2 080 × 17,92


def test_993_depart_volontaire():
    r, erreurs, x = calcul('DEPART_VOLONTAIRE', indemnite_convenue=D(200000))
    assert not erreurs and x == {'INDEMNITE_DEPART': ('200000.00', '200000.00', '37273.60')} and 'prime_etalee' not in r
    _, _, x = calcul('DEPART_VOLONTAIRE', indemnite_convenue=D(1200000)); assert x['INDEMNITE_DEPART'] == ('1200000.00', '1000000.00', '37273.60')
    _, _, x = calcul('DEPART_VOLONTAIRE', indemnite_convenue=D(20000)); assert x['INDEMNITE_DEPART'] == ('20000.00',) * 3


def test_993_prime_de_retraite():
    r, erreurs, x = calcul('RETRAITE', d(1966, 11, 15), indemnite_convenue=D(100000))
    assert not erreurs and x == {'PRIME_RETRAITE': ('100000.00', '0.00', '37273.60')}
    assert any('étalant' in n for n in r['notes']) and any('moins de 60 ans' in n for n in r['notes'])
    r, _, _ = calcul('RETRAITE', d(1966, 11, 14), indemnite_convenue=D(100000), ir_etale=D(15000), ir_etale_reference='Cabinet fictif')
    assert r['prime_etalee'] == {'prime': '100000.00', 'impot': '15000.00'} and not any('étalant' in n or 'moins de 60' in n for n in r['notes'])
    assert calcul('RETRAITE')[2] == {} and not calcul('RETRAITE')[1]                             # aucune prime prévue


@pytest.mark.parametrize('motif,k,mot', [
    ('DEPART_VOLONTAIRE', {}, 'convenue'), ('DEPART_VOLONTAIRE', {'indemnite_convenue': D(1), 'indemnite_reference': None}, 'référence'),
    ('RETRAITE', {'indemnite_convenue': D(1), 'plafond_cnss': None}, 'CNSS'), ('DEMISSION', {'indemnite_convenue': D(1)}, 'seulement'),
    ('RETRAITE', {'ir_etale': D(1), 'ir_etale_reference': 'x'}, 'étalé'), ('RETRAITE', {'indemnite_convenue': D(10), 'ir_etale': D(1)}, 'origine'),
    ('RETRAITE', {'indemnite_convenue': D(10), 'ir_etale': D(11), 'ir_etale_reference': 'x'}, 'dépasser'),
    ('DEPART_VOLONTAIRE', {'indemnite_convenue': D(10), 'ir_etale': D(1), 'ir_etale_reference': 'x'}, 'retraite'),
    ('DEPART_VOLONTAIRE', {'indemnite_convenue': D(10), 'preavis_mois': 1}, 'préavis')])
def test_993_refus(motif, k, mot):
    assert any(mot in e for e in calcul(motif, **k)[1])


def test_993_prime_etalee_dans_l_annee():
    mois = [{'mois': [n], 'brut_imposable': '9000', 'base_frais': '9000', 'cotisations': '472.20', 'autres': '0', 'personnes': 1, 'ir': '372.23'} for n in range(1, 12)]
    dernier = {**mois[0], 'mois': [12], 'ir': '0'}
    sans = annee([*mois, dernier]); r = annee([*mois, {**dernier, 'brut_imposable': '109000', 'base_frais': '109000'}], {'prime': '100000.00', 'impot': '15000.00'})
    # Salaires seuls : 4 468 ; plus 15 000 ; moins 4 094,53 déjà retenus.
    assert (r['rni'], r['impot_annuel'], r['ir_du_mois']) == (sans['rni'], '19468.00', '15373.47') and 'prime_etalee' not in sans
    assert '15000,00 DH pour la prime' in message_resultat({**r, 'reste_a_retenir': '0.00'})
