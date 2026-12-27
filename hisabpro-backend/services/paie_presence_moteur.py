"""Lot 987 : jours payés d'un mois incomplet et droits à congé. Fonctions pures, sans base de données.

Code du travail (loi 65-99, version consolidée du 26/10/2011, adala.justice.gov.ma) :
art. 231 (1,5 jour par mois, 2 jours avant 18 ans, après six mois de service), 232 (+1,5 jour par
période de cinq ans, 30 jours au plus), 236 (jours autres que le repos hebdomadaire et les jours
fériés), 238 (un mois = 26 jours de travail).

La loi ne fixe pas de formule de retenue pour un salaire mensuel. Convention HisabPro, affichée et
confirmée avant le calcul : chaque jour non payé retire 1/26 du salaire de base ; au-delà de 13 jours
manquants, on paie les jours réellement travaillés (1/26 par jour).
"""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP

BASE = D(26)


def ouvrables(debut, fin, repos=7, exclus=()):
    return [j for i in range((fin - debut).days + 1) if (j := debut + timedelta(i)).isoweekday() != repos and j not in exclus]


def jours_absence(a, debut=None, fin=None):
    """Jours de travail couverts par l'absence, limités à la période demandée."""
    d = max(a['date_debut'], debut) if debut else a['date_debut']
    f = min(a['date_fin'], fin) if fin else a['date_fin']
    if f < d:
        return D(0)
    n = len(ouvrables(d, f, a['jour_repos'], set(a['jours_feries'] or ())))
    return D(n) / 2 if a['demi_journee'] else D(n)


def nombre(v):
    t = format(D(v), 'f')
    return t.rstrip('0').rstrip('.') if '.' in t else t


def presence(debut, fin, entree, sortie, absences, base):
    """Jours payés et base du mois. `sortie` est le dernier jour travaillé ; `absences` = non rémunérées."""
    d = max(debut, entree) if entree else debut
    f = min(fin, sortie) if sortie else fin
    total = D(len(ouvrables(debut, fin)))
    contrat = D(len(ouvrables(d, f))) if f >= d else D(0)
    absents = sum((jours_absence(a, d, f) for a in absences), D(0))
    manquants = total - contrat + absents
    if manquants <= 0:
        payes = BASE
    elif manquants <= 13:
        payes = BASE - manquants
    else:
        payes = min(BASE, max(D(0), total - manquants))
    montant = (D(base) * payes / BASE).quantize(D('0.01'), rounding=ROUND_HALF_UP)
    return {'base_mensuelle': format(D(base), '.2f'), 'base_payee': format(montant, '.2f'), 'jours_payes': nombre(payes),
            'jours_hors_contrat': nombre(total - contrat), 'jours_absence': nombre(absents),
            'absence_ids': sorted(a['id'] for a in absences)}


def ajouter_mois(d, n):
    a, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(a, m + 1, min(d.day, monthrange(a, m + 1)[1]))


def droits_conge(depart, solde, au, entree=None, naissance=None):
    """Solde de départ + droits acquis par mois complet + jours d'ancienneté à chaque anniversaire."""
    acquis = D(0)
    n = 1
    while (echeance := ajouter_mois(depart, n)) <= au:
        mineur = naissance is not None and ajouter_mois(depart, n - 1) < ajouter_mois(naissance, 18 * 12)
        acquis += D(2) if mineur else D('1.5')
        n += 1
    anciennete = D(0)
    if entree:
        k = 5
        while (anniversaire := ajouter_mois(entree, 12 * k)) <= au:
            if anniversaire > depart:
                anciennete += min(D('1.5') * (k // 5), D(12))   # 18 + 12 = plafond de 30 jours
            k += 1
    return {'depart': D(solde), 'acquis': acquis, 'anciennete': anciennete, 'total': D(solde) + acquis + anciennete}
