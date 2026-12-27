"""Lot 988 : heures pointées, heures supplémentaires et prime d'ancienneté. Fonctions pures, sans base de données.

Textes lus : Code du travail (loi 65-99, version consolidée du 26/10/2011, adala.justice.gov.ma) :
art. 184 (2288 heures par an ou 44 heures par semaine), 197, 200 (semaine avec férié, congé ou entrée),
201 (majorations), 202, 205 (repos de minuit à minuit), 224 (jour férié travaillé), 350 à 353 (ancienneté).
Décret n° 2-04-570 du 29 décembre 2004, art. 2 : 80 heures supplémentaires par an et par salarié,
100 après consultation des représentants des salariés.

Conventions HisabPro, affichées avant le calcul :
- salaire horaire = salaire de base mensuel × 12 / durée annuelle du travail ;
- une semaine va du lundi au dimanche ; ses heures supplémentaires sont payées avec le mois de son dimanche ;
- prime d'ancienneté = taux × (salaire de base payé + heures supplémentaires et jours fériés), au taux
  du palier atteint au plus tard le dernier jour du mois. Les primes des rubriques ne sont pas ajoutées à la base.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal as D, ROUND_HALF_UP

from services.paie_presence_moteur import ajouter_mois, nombre

PALIERS = ((25, 25), (20, 20), (12, 15), (5, 10), (2, 5))
# code : (libellé, majoration, part du salaire horaire payée)
HEURES = {'hs_jour': ('Heures supplémentaires +25 %', D('1.25')), 'hs_nuit': ('Heures supplémentaires +50 % (nuit)', D('1.5')),
          'hs_repos_jour': ('Heures supplémentaires +50 % (jour de repos)', D('1.5')),
          'hs_repos_nuit': ('Heures supplémentaires +100 % (nuit, jour de repos)', D(2)),
          'heures_ferie': ('Indemnité jour férié travaillé', D(1))}
SUPPLEMENTAIRES = tuple(HEURES)[:4]
DEFAUT = {'heures_semaine': D(44), 'heures_annuelles': D(2288), 'jour_repos': 7, 'agricole': False, 'heure_debut': None, 'heure_fin': None}
LIMITE_ANNUELLE, LIMITE_MAXIMALE = D(80), D(100)
CENT = D('0.01')


def argent(v):
    return D(v).quantize(CENT, rounding=ROUND_HALF_UP)


def periodes(jours):
    """Périodes de travail datées et triées ; une fin avant le début passe minuit. Refuse les chevauchements."""
    r = []
    for j in jours:
        for debut, fin in j['plages']:
            a = datetime.combine(j['date'], debut)
            b = datetime.combine(j['date'], fin)
            r.append((a, b if b > a else b + timedelta(1)))
    r.sort()
    for (_, fin), (debut, _) in zip(r, r[1:]):
        if debut < fin:
            raise ValueError(f'Horaires qui se chevauchent le {debut:%d/%m/%Y}.')
    return r


def heures_jour(j):
    return sum((D((b - a).seconds) for a, b in periodes([j])), D(0)) / 3600


def semaine(d):
    return d - timedelta(d.weekday())


def proposer(debut, fin, precedents, jours, reglage, reduits=None, entree=None, sortie=None):
    """Heures à payer avec le mois, d'après les horaires pointés de ce mois et du mois précédent.

    `reduits` : {date: part de journée} non travaillée au titre de l'art. 200 (congé payé, accident du travail).
    """
    feries = {j['date'] for j in [*precedents, *jours] if j['ferie']}
    seuil = int(reglage['heures_semaine'] * 60)
    totaux = dict.fromkeys(HEURES, 0)
    semaines = {}
    nuit = (time(20), time(5)) if reglage['agricole'] else (time(21), time(6))
    for a, b in periodes([*precedents, *jours]):
        while a < b:
            if a.date() in feries:
                totaux['heures_ferie'] += debut <= a.date() <= fin
            else:
                code = ('hs_repos_' if a.isoweekday() == reglage['jour_repos'] else 'hs_') + ('nuit' if a.time() >= nuit[0] or a.time() < nuit[1] else 'jour')
                semaines.setdefault(semaine(a.date()), []).append(code)
            a += timedelta(minutes=1)
    for lundi, minutes in semaines.items():
        dimanche = lundi + timedelta(6)
        derniere = sortie is not None and lundi <= sortie <= dimanche   # le contrat finit : pas de mois suivant
        if not debut <= (sortie if derniere else dimanche) <= fin:
            continue
        retire = D(0)
        for d in (lundi + timedelta(i) for i in range(7)):
            if d.isoweekday() == reglage['jour_repos']:
                continue
            if d in feries or entree and d < entree or sortie and d > sortie:
                retire += 1
            else:
                retire += (reduits or {}).get(d, D(0))
        limite = max(0, int(seuil - D(seuil) * retire / 6))
        for code in minutes[limite:]:
            totaux[code] += 1
    return {k: (D(v) / 60).quantize(CENT, rounding=ROUND_HALF_UP) for k, v in totaux.items()}


def anciennete(entree, au):
    """(années entières, taux en %) à la date demandée."""
    if entree is None or entree > au:
        return 0, 0
    annees = au.year - entree.year
    if ajouter_mois(entree, 12 * annees) > au:
        annees -= 1
    return annees, next((t for a, t in PALIERS if annees >= a), 0)


def elements(base_mensuelle, base_payee, heures, reglage, taux):
    """Lignes de gain du mois : heures supplémentaires, jours fériés travaillés, puis ancienneté."""
    lignes = []
    horaire = D(base_mensuelle) * 12 / D(reglage['heures_annuelles'])
    for code, (libelle, coefficient) in HEURES.items():
        h = D((heures or {}).get(code) or 0)
        if h > 0:
            lignes.append({'code': code.upper(), 'libelle': f"{libelle} : {nombre(h).replace('.', ',')} h", 'heures': nombre(h),
                           'salaire_horaire': format(argent(horaire), '.2f'), 'montant': format(argent(horaire * coefficient * h), '.2f')})
    if taux:
        assiette = D(base_payee) + sum((D(x['montant']) for x in lignes), D(0))
        montant = argent(assiette * taux / 100)
        if montant > 0:
            lignes.append({'code': 'PRIME_ANCIENNETE', 'libelle': f"Prime d'ancienneté {taux} %", 'taux': taux, 'assiette': format(assiette, '.2f'), 'montant': format(montant, '.2f')})
    return lignes
