"""Lot 992 : régularisation annuelle de l'IR salarial. Fonctions pures, sans base de données.

Textes lus : CGI 2026, art. 59-I-A (35 % jusqu'à 78 000 DH de revenu brut annuel imposable, sinon 25 % dans la limite
de 35 000 DH), 71 (impôt établi l'année d'acquisition, sous réserve de régularisation), 73-I (barème annuel),
74 (600 DH par personne à charge, 3 600 DH au plus ; un changement compte à partir du mois suivant), 86-2°, 167
(base arrondie à la dizaine de dirhams supérieure) et 241 bis (restitution par l'administration).
Note circulaire DGI n° 717 (avril 2011, copie) : le revenu gagné sur une partie de l'année est réputé acquis pour
l'année entière ; aucun prorata du barème. Avec plusieurs employeurs, la retenue n'est qu'un acompte.

Conventions HisabPro :
- l'impôt du bulletin ne devient jamais négatif : le trop retenu restant est affiché, pas remboursé ;
- les mois sans contrat prennent le nombre de personnes à charge du mois connu le plus proche.
"""
from decimal import Decimal as D, ROUND_CEILING, ROUND_HALF_UP

from services.paie_ir_annuel_moteur import ventiler

MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')
SEUIL, PLAFOND = D(78000), D(35000)


def argent(v):
    return D(v).quantize(D('0.01'), rounding=ROUND_HALF_UP)


def texte(v):
    return format(argent(v), '.2f')


def frais_habituels(base, frais):
    """Vrai si les frais du mois suivent la règle générale (25 % ou 35 %, plafond mensuel)."""
    base, frais = D(base), D(frais)
    return any(abs(frais - min(base * t / 100, PLAFOND / 12)) < D('0.02') for t in (25, 35))


def mois_manquants(premier, dernier, connus):
    return [m for m in range(premier, dernier + 1) if m not in connus]


def reduction_famille(personnes):
    """`personnes` : {mois: nombre}. Un douzième par mois, au nombre connu le plus proche."""
    total = D(0)
    for m in range(1, 13):
        proche = min(personnes, key=lambda k: (abs(k - m), k))
        total += min(D(personnes[proche]) * 600, D(3600)) / 12
    return total


def calculer(mois, etalee=None):
    """`mois` : lignes {mois: [numéros], brut_imposable, base_frais, cotisations, autres, personnes, ir (0 pour le mois à calculer)}.
    `etalee` : prime de retraite {prime, impot} sortie du revenu du dernier mois, avec son impôt calculé à part (lot 993)."""
    if etalee:
        prime = D(etalee['prime'])
        mois = [*mois[:-1], {**mois[-1], 'brut_imposable': D(mois[-1]['brut_imposable']) - prime, 'base_frais': D(mois[-1]['base_frais']) - prime}]
    somme = lambda k: sum((D(x[k]) for x in mois), D(0))
    brut = somme('brut_imposable')
    taux = 35 if brut <= SEUIL else 25
    frais = argent(min(somme('base_frais') * taux / 100, PLAFOND))
    rni = max(D(0), brut - somme('cotisations') - frais - somme('autres'))
    base = (rni / 10).to_integral_value(rounding=ROUND_CEILING) * 10
    _, avant = ventiler(base)
    famille = min(avant, reduction_famille({m: x['personnes'] for x in mois for m in x['mois']}))
    impot, retenu = argent(avant - famille) + D(etalee['impot'] if etalee else 0), argent(somme('ir'))
    return {'brut_imposable': texte(brut), 'cotisations': texte(somme('cotisations')), 'taux_frais': taux, 'frais_professionnels': texte(frais),
            'autres_deductions': texte(somme('autres')), 'rni': texte(rni), 'base_arrondie': texte(base), 'impot_avant_reduction': texte(avant), 'reduction_famille': texte(famille),
            'impot_annuel': texte(impot), 'deja_retenu': texte(retenu), 'ir_du_mois': texte(max(D(0), impot - retenu)), 'trop_retenu': texte(max(D(0), retenu - impot)),
            **({'prime_etalee': dict(etalee)} if etalee else {})}
