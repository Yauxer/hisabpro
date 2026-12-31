"""Lot 1000 : contrôle du salaire minimum légal. Fonctions pures, sans base de données.

Textes officiels lus (ministère de la Justice, adala.justice.gov.ma) :
- décret n° 2.25.983 du 29 décembre 2025 (BO n° 7469, p. 10038) : 17,92 DH l'heure hors agriculture au 1er janvier 2026,
  97,44 DH la journée dans l'agriculture au 1er avril 2026 ;
- décret n° 2.24.1122 du 3 janvier 2025 (BO n° 7367, p. 62) : 17,10 DH au 1er janvier 2025 et 93 DH au 1er avril 2025 ;
- Code du travail (version du 26/10/2011), art. 356 à 361 : minimum par heure hors agriculture, par journée dans l'agriculture ;
  les accessoires en espèces ou en nature comptent hors agriculture, les avantages en nature ne comptent pas dans l'agriculture.

Conventions HisabPro, à faire confirmer par le cabinet :
- un mois = heures de l'année / 12 (2 288 / 12 = 190,67 h), comme pour les heures supplémentaires ;
- dans l'agriculture, un mois = 52 semaines / 12 × jours de travail par semaine (26 jours pour six jours) ; une journée plus
  courte que celle de la société compte en proportion ;
- heures supplémentaires, prime d'ancienneté et indemnités de fin de contrat laissées de côté ; les primes du mois sont comptées,
  mais signalées, car un remboursement de frais n'est pas un salaire.
"""
from datetime import date
from decimal import Decimal as D

from services.paie_temps_moteur import argent, heures_journee, jours_travail

# (date de départ, montant, décret), du plus ancien au plus récent ; ajouter une ligne à chaque nouveau décret.
SMIG = ((date(2025, 1, 1), D('17.10'), '2.24.1122'), (date(2026, 1, 1), D('17.92'), '2.25.983'))     # l'heure, hors agriculture
SMAG = ((date(2025, 4, 1), D('93.00'), '2.24.1122'), (date(2026, 4, 1), D('97.44'), '2.25.983'))     # la journée, agriculture
UNITES = {'mensuelle': 'par mois', 'horaire': "l'heure", 'journaliere': 'la journée'}
PARTICULIERS = ('stage', 'anapec')


def fr(v):
    return f'{argent(v):,.2f}'.replace(',', ' ').replace('.', ',')


def montant_au(bareme, jour):
    """(date de départ, montant, décret) en vigueur ce jour, ou None avant le premier montant connu."""
    return next((x for x in reversed(bareme) if x[0] <= jour), None)


def minimum_contrat(montant, periodicite, reglage, journee_societe=None):
    """Minimum légal pour l'unité du contrat : le mois, la journée ou l'heure."""
    journee = heures_journee(reglage)
    if reglage['agricole']:
        pleine = max(journee, D(journee_societe or journee))
        unites = {'mensuelle': D(52 * len(jours_travail(reglage))) / 12 * journee / pleine, 'journaliere': journee / pleine, 'horaire': 1 / pleine}
    else:
        unites = {'mensuelle': D(reglage['heures_annuelles']) / 12, 'journaliere': journee, 'horaire': D(1)}
    return argent(montant * unites[periodicite])


def controler(periode, presence, primes, reglage, journee_societe=None, type_contrat=''):
    """None si le salaire du contrat atteint le minimum ; sinon {etat, minimum, manque, message}."""
    bareme, unite = (SMAG, 'la journée') if reglage['agricole'] else (SMIG, "l'heure")
    connu = montant_au(bareme, periode)
    if connu is None:
        return {'etat': 'INCONNU', 'minimum': None, 'manque': None, 'message': 'Salaire minimum légal non contrôlé : HisabPro ne connaît pas le montant applicable à ce mois.'}
    depart, montant, decret = connu
    periodicite = presence.get('periodicite', 'mensuelle')
    contrat, paye = D(presence['taux'] if periodicite != 'mensuelle' else presence['base_mensuelle']), D(presence['base_payee'])
    minimum = minimum_contrat(montant, periodicite, reglage, journee_societe)
    if contrat >= minimum or paye <= 0:
        return None
    # Même temps payé, au taux minimum : le mois incomplet et les quantités pointées suivent la proportion du contrat.
    manque = argent(minimum * paye / contrat) - paye - D(primes)
    detail = f"{fr(contrat)} DH {UNITES[periodicite]} au contrat, au lieu de {fr(minimum)} DH au moins ({fr(montant)} DH {unite}, décret n° {decret})"
    if manque > 0:
        etat, message = 'SOUS_MINIMUM', f"Salaire sous le minimum légal : {detail}. Il manque {fr(manque)} DH sur ce mois (Code du travail, art. 356 à 361)."
    else:
        etat, message = 'AVEC_PRIMES', (f"Minimum légal atteint seulement avec les primes du mois : {detail}. Vérifiez que ces primes sont bien du salaire : "
                                        "un remboursement de frais ne compte pas (Code du travail, art. 357).")
    if type_contrat.strip().lower() in PARTICULIERS:
        message += ' Un stage ou un contrat ANAPEC peut suivre d\'autres règles : vérifiez.'
    if periode.year > bareme[-1][0].year:
        message += f' Montant en vigueur depuis le {depart:%d/%m/%Y} : vérifiez qu\'un décret plus récent ne l\'a pas changé.'
    return {'etat': etat, 'minimum': format(minimum, '.2f'), 'manque': format(max(manque, D(0)), '.2f'), 'message': message}
