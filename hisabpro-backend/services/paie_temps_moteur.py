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

Lot 990, salariés à l'heure, à la journée ou à temps partiel (art. 197, 201, 217, 219, 224, 249 et 276) :
- chaque salarié peut avoir sa durée par semaine et ses jours de travail ; ses heures supplémentaires commencent
  au-delà de sa propre durée (art. 197 : « durée normale de travail du salarié ») ;
- une journée = durée de la semaine / nombre de jours de travail de la semaine ;
- à l'heure, toutes les heures pointées du mois sont payées au taux normal ; les heures supplémentaires n'ajoutent
  que leur majoration, avec le mois où leur semaine se termine ;
- à la journée, un jour pointé vaut une journée, ou une demie s'il ne dépasse pas la moitié de la durée d'une journée ;
- un jour férié non travaillé est payé si le salarié a été occupé dans les treize jours qui précèdent.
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


def jours_travail(reglage):
    """Jours de travail de la semaine (1 = lundi) : ceux du salarié, sinon tous sauf le repos."""
    return reglage.get('jours_travail') or [j for j in range(1, 8) if j != reglage['jour_repos']]


def heures_journee(reglage):
    return D(reglage['heures_semaine']) / len(jours_travail(reglage))


def reglage_salarie(societe, duree):
    """Réglage de la société, avec la durée propre au salarié ; les heures par an suivent la même proportion."""
    r = dict(societe)
    if duree and duree['heures_semaine'] is not None:
        r['heures_annuelles'] = D(r['heures_annuelles']) * D(duree['heures_semaine']) / D(r['heures_semaine'])
        r['heures_semaine'] = D(duree['heures_semaine'])
        r['jours_travail'] = sorted(duree['jours'])
    return r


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
    travailles = jours_travail(reglage)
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
            if d.isoweekday() not in travailles:
                continue
            if d in feries or entree and d < entree or sortie and d > sortie:
                retire += 1
            else:
                retire += (reduits or {}).get(d, D(0))
        limite = max(0, int(seuil - D(seuil) * retire / len(travailles)))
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


def quantites(debut, fin, periodicite, jours, reglage, absences_payees=(), feries_absences=(), precedents=(), entree=None, sortie=None, saisie=None,
              heures_ferie=0, occupe_avant=False):
    """Heures ou jours à payer au taux du contrat, et remarques à montrer. `saisie` remplace le total des jours pointés."""
    travailles, journee = jours_travail(reglage), heures_journee(reglage)
    def part(j):   # part de journée travaillée
        h = heures_jour(j)
        if periodicite == 'horaire':
            return h / journee
        return D(0) if h == 0 else D('0.5') if h <= journee / 2 else D(1)
    dans = lambda d: debut <= d <= fin and not (entree and d < entree) and not (sortie and d > sortie)
    faits = {j['date']: part(j) for j in jours}
    conges = {}
    for a in absences_payees:
        for i in range((a['date_fin'] - a['date_debut']).days + 1):
            d = a['date_debut'] + timedelta(i)
            if d.isoweekday() in travailles and d not in (a['jours_feries'] or ()):
                conges[d] = D('0.5') if a['demi_journee'] else D(1)
    occupes = {j['date'] for j in [*precedents, *jours] if j['plages']} | set(conges)
    feries = {j['date'] for j in jours if j['ferie']} | set(feries_absences)
    notes, total_feries, total_conges = [], D(0), D(0)
    for d in sorted(x for x in feries if dans(x) and x.isoweekday() in travailles):
        avant = saisie is not None or occupe_avant and (d - debut).days < 13 or any((d - timedelta(k)) in occupes for k in range(1, 14))
        if avant:
            total_feries += max(D(0), 1 - faits.get(d, D(0)))
        elif not faits.get(d):
            notes.append(f"Le jour férié du {d:%d/%m/%Y} n'est pas payé : aucun travail noté dans les 13 jours qui précèdent (Code du travail, art. 219).")
    if saisie is not None:
        total_feries = max(D(0), total_feries - D(heures_ferie) / journee)
    for d in sorted(x for x in conges if dans(x) and x not in feries):
        reste = max(D(0), 1 - faits.get(d, D(0)))
        if conges[d] > reste:
            notes.append(f'Du travail est noté pendant un congé ou une absence payée le {d:%d/%m/%Y} : la journée est payée une seule fois.')
        total_conges += min(conges[d], reste)
    unite = journee if periodicite == 'horaire' else D(1)
    travail = D(saisie) if saisie is not None else sum((v for d, v in faits.items() if dans(d)), D(0)) * unite
    q = {'travail': travail, 'feries': total_feries * unite, 'conges': total_conges * unite}
    return {k: v.quantize(CENT, rounding=ROUND_HALF_UP) for k, v in q.items()}, notes


def base_au_temps(periodicite, taux, q, reglage):
    """Salaire de base d'un mois payé à l'heure ou à la journée, ligne par ligne."""
    unite = lambda v: 'h' if periodicite == 'horaire' else 'jour' if v < 2 else 'jours'
    fr = lambda v: v.replace('.', ',')
    lignes = [{'libelle': f"{titre} : {fr(nombre(q[k]))} {unite(q[k])} × {fr(format(D(taux), '.2f'))} DH", 'montant': format(argent(q[k] * D(taux)), '.2f')}
              for k, titre in (('travail', 'Heures travaillées' if periodicite == 'horaire' else 'Jours travaillés'), ('feries', 'Jours fériés payés'), ('conges', 'Congés et absences payés')) if q[k] > 0]
    # Mois habituel : sert seulement à estimer le revenu annuel pour les frais professionnels.
    usuel = D(taux) * (D(reglage['heures_annuelles']) / 12 if periodicite == 'horaire' else D(52 * len(jours_travail(reglage))) / 12)
    return {'periodicite': periodicite, 'taux': format(D(taux), '.2f'), 'base_mensuelle': format(argent(usuel), '.2f'),
            'base_payee': format(sum((D(x['montant']) for x in lignes), D(0)), '.2f'), 'jours_payes': None,
            'quantites': {k: nombre(v) for k, v in q.items()}, 'lignes': lignes}


def elements(base_mensuelle, base_payee, heures, reglage, taux, periodicite='mensuelle'):
    """Lignes de gain du mois : heures supplémentaires, jours fériés travaillés, puis ancienneté.

    `base_mensuelle` est le salaire du contrat : du mois, de l'heure ou de la journée selon `periodicite`.
    """
    lignes = []
    horaire = (D(base_mensuelle) if periodicite == 'horaire' else D(base_mensuelle) / heures_journee(reglage) if periodicite == 'journaliere'
               else D(base_mensuelle) * 12 / D(reglage['heures_annuelles']))
    for code, (libelle, coefficient) in HEURES.items():
        if periodicite == 'horaire' and code in SUPPLEMENTAIRES:   # l'heure elle-même est déjà dans les heures travaillées
            libelle, coefficient = 'Majoration ' + libelle[0].lower() + libelle[1:], coefficient - 1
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
