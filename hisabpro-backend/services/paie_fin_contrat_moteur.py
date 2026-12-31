"""Lot 991 : indemnités de fin de contrat. Fonctions pures, sans base de données.

Textes lus : Code du travail (loi 65-99, version du 26/10/2011), art. 43, 51 à 53, 55, 57, 58, 60, 61, 76 et 249 à 254 ;
décret n° 2-04-469 du 29 décembre 2004, art. 1 (durée du préavis) ; CGI 2026, art. 57-7° (exonération d'IR,
1 000 000 DH au total pour le licenciement et les dommages et intérêts).
CNSS : arrêté n° 1314-25, connu par la presse seulement (texte officiel non consulté) : exonération dans la même
limite, si l'indemnité résulte d'une conciliation, d'une décision de justice ou d'une sentence arbitrale.
Lot 993 : note circulaire DGI n° 733 (2023), p. 60-61 (un seul plafond de 1 000 000 DH, départ volontaire compris, excédent
imposable dans les conditions de droit commun) ; note n° 717 (2011, copie), p. 362 (prime de retraite imposable, impôt étalé
sur quatre ans) ; note circulaire CNSS sur l'assiette (2004, copie ; plafond de 2 080 fois le SMIG horaire ou 260 fois le SMAG
journalier pour le départ ou la mise à la retraite) ; presse seulement pour l'arrêté n° 1314-25.
Lot 1000 : SMIG 2026 lu dans le décret n° 2.25.983 (voir paie_smig_moteur, source unique des montants).

Conventions HisabPro, affichées à l'écran et modifiables quand c'est possible :
- un jour de congé = salaire du mois / 26 ; un jour de préavis = salaire du mois / 30 ;
- une heure = salaire moyen du mois × 12 / heures de travail de l'année ;
- une année commencée compte pour une année (art. 53 : « chaque année ou fraction d'année »).
"""
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP

from services.paie_presence_moteur import ajouter_mois, nombre
from services.paie_smig_moteur import SMIG

MOTIFS = {'LICENCIEMENT': 'Licenciement', 'DEPART_VOLONTAIRE': 'Départ volontaire négocié', 'FAUTE_GRAVE': 'Licenciement pour faute grave', 'DEMISSION': 'Démission', 'FIN_CDD': 'Fin du contrat à durée déterminée',
          'FIN_ESSAI': "Fin de la période d'essai", 'RETRAITE': 'Départ à la retraite', 'DECES': 'Décès', 'AUTRE': 'Autre fin de contrat'}
CATEGORIES = {'CADRE': 'Cadre ou assimilé', 'EMPLOYE': 'Employé ou ouvrier'}
ACCORDS = {'AUCUN': 'Aucun', 'CONCILIATION': "Conciliation devant l'inspecteur du travail", 'DECISION': 'Décision de justice ou sentence arbitrale'}
TRANCHES = ((5, 96), (10, 144), (15, 192), (None, 240))
PLAFOND = D(1000000)
CONVENUES = {'DEPART_VOLONTAIRE': 'Indemnité de départ volontaire', 'RETRAITE': 'Prime de départ à la retraite'}
SMIG_HORAIRE = {d.year: m for d, m, _ in SMIG if d.year >= 2026}  # secteur non agricole ; une année sans décret connu reste à saisir


def plafond_cnss(annee):
    """Part du départ volontaire ou de la prime de retraite hors CNSS et AMO ; None si le SMIG de l'année n'est pas connu."""
    return argent(2080 * SMIG_HORAIRE[annee]) if annee in SMIG_HORAIRE else None


def argent(v):
    return D(v).quantize(D('0.01'), rounding=ROUND_HALF_UP)


def texte(v):
    return format(argent(v), '.2f')


def anciennete(entree, sortie):
    """(années complètes, année commencée en plus, mois complets) ; `sortie` est le dernier jour du contrat."""
    fin = sortie + timedelta(1)
    mois = 0
    while ajouter_mois(entree, mois + 1) <= fin:
        mois += 1
    annees = mois // 12
    return annees, ajouter_mois(entree, 12 * annees) < fin, mois


def preavis_legal(categorie, entree, sortie):
    """(mois, jours) dus en licenciement ou démission d'un contrat à durée indéterminée."""
    annees, reste, _ = anciennete(entree, sortie)
    rang = 0 if annees < 1 else 2 if annees > 5 or annees == 5 and reste else 1
    return ((1, 0), (2, 0), (3, 0))[rang] if categorie == 'CADRE' else ((0, 8), (1, 0), (2, 0))[rang]


def heures_licenciement(entree, sortie):
    """Détail par tranche ; vide avant six mois de travail."""
    annees, reste, mois = anciennete(entree, sortie)
    if mois < 6:
        return []
    total, avant, r = annees + reste, 0, []
    for limite, heures in TRANCHES:
        n = (total if limite is None else min(total, limite)) - avant
        if n <= 0:
            break
        r.append({'annees': n, 'heures_par_an': heures, 'heures': n * heures})
        avant = limite
    return r


def jours_conge(solde, reference, entree, sortie, naissance=None):
    """Solde acquis, avec le mois commencé après six mois de service (art. 251). None si le solde est inconnu."""
    if anciennete(entree, sortie)[2] < 1:
        return D(0)
    if solde is None:
        return None
    jours = D(solde)
    if anciennete(entree, sortie)[2] >= 6:
        n = 1
        while ajouter_mois(reference, n) <= sortie:
            n += 1
        if ajouter_mois(reference, n - 1) < sortie:
            mineur = naissance is not None and ajouter_mois(reference, n - 1) < ajouter_mois(naissance, 18 * 12)
            jours += D(2) if mineur else D('1.5')
    return max(D(0), jours)


def calculer(s, entree, sortie, cdi, heures_annuelles, naissance=None):
    """Montants dus et leur traitement. `s` : saisie vérifiée ; renvoie (résultat, erreurs)."""
    erreurs, notes, lignes = [], [], []
    mois_ref, moyen = D(s['salaire_mensuel']), D(s['salaire_moyen'])
    fr = lambda v: nombre(v).replace('.', ',')

    def ligne(code, libelle, montant, hors_ir=0, hors_cnss=0):
        if montant > 0:
            lignes.append({'code': code, 'libelle': libelle, 'montant': texte(montant), 'hors_ir': texte(hors_ir), 'hors_cnss': texte(hors_cnss)})

    jours = D(s['jours_conge'])
    ligne('CONGES_NON_PRIS', f"Congés non pris : {fr(jours)} jour{'s' if jours >= 2 else ''}", argent(mois_ref / 26 * jours))

    pm, pj = int(s['preavis_mois']), int(s['preavis_jours'])
    if pm or pj:
        if s['motif'] in ('DEMISSION', 'FAUTE_GRAVE', 'FIN_CDD', 'DECES', 'RETRAITE', 'DEPART_VOLONTAIRE') and not s['preavis_reference']:
            erreurs.append(f"{MOTIFS[s['motif']]} : aucun préavis n'est dû par l'employeur dans le cas général. Indiquez la raison du paiement.")
        duree = ' et '.join(x for x in (f'{pm} mois' if pm else '', f"{pj} jour{'s' if pj > 1 else ''}" if pj else '') if x)
        ligne('PREAVIS', f'Indemnité de préavis : {duree}', argent(mois_ref * pm + mois_ref / 30 * pj))
    if s['motif'] == 'LICENCIEMENT' and cdi:
        lm, lj = preavis_legal(s['categorie'], entree, sortie)
        legal = f'{lm} mois' if lm else f'{lj} jours'
        if not (pm or pj):
            notes.append(f"Aucune indemnité de préavis : à condition que le salarié ait fait son préavis en entier ({legal} au moins, décret n° 2-04-469).")
        elif pm * 30 + pj < lm * 30 + lj:
            notes.append(f'Le préavis payé est plus court que le minimum de {legal} : le reste doit avoir été travaillé.')
    if s['motif'] == 'DEMISSION' and cdi:
        notes.append("Si le salarié n'a pas fait son préavis, il peut devoir une indemnité à l'employeur (article 51). HisabPro ne la retient pas.")

    tranches = heures_licenciement(entree, sortie) if s['motif'] == 'LICENCIEMENT' and cdi else []
    heures = sum(t['heures'] for t in tranches) * (2 if s['delegue'] else 1)
    legale = argent(moyen * 12 / D(heures_annuelles) * heures)
    verse = legale if s['licenciement_convenu'] is None else D(s['licenciement_convenu'])
    if s['licenciement_convenu'] is not None and s['motif'] != 'LICENCIEMENT':
        erreurs.append("L'indemnité de licenciement concerne seulement un licenciement sans faute grave.")
    elif verse < legale:
        erreurs.append(f"L'indemnité de licenciement ne peut pas être inférieure au minimum légal de {texte(legale)} DH (articles 52 et 53).")
    if s['motif'] == 'LICENCIEMENT' and not cdi:
        notes.append("Contrat à durée déterminée rompu avant son terme : la loi prévoit les salaires restant jusqu'au terme (article 33). Ce montant n'est pas calculé.")
    elif s['motif'] == 'LICENCIEMENT' and not tranches:
        notes.append('Moins de six mois de travail : pas d’indemnité légale de licenciement (article 52).')
    dommages = D(s['dommages'])
    if dommages and (s['motif'] not in ('LICENCIEMENT', 'FAUTE_GRAVE') or s['accord'] == 'AUCUN'):
        erreurs.append("Les dommages et intérêts se saisissent pour un licenciement, avec la conciliation ou la décision qui les fixe.")
    if s['accord'] != 'AUCUN' and not s['reference_accord']:
        erreurs.append('Indiquez la référence de la conciliation ou de la décision.')
    # Un seul plafond de 1 000 000 DH pour les deux montants, d'abord sur l'indemnité de licenciement.
    ex_l = min(verse, PLAFOND)
    ex_d = min(dommages, PLAFOND - ex_l)
    social = s['accord'] != 'AUCUN'
    ligne('LICENCIEMENT', 'Indemnité de licenciement', verse, ex_l, ex_l if social else 0)
    ligne('DOMMAGES', 'Dommages et intérêts', dommages, ex_d, ex_d if social else 0)
    if verse and not social:
        notes.append("Sans conciliation ni décision de justice, l'indemnité de licenciement est soumise ici à la CNSS et à l'AMO, mais pas à l'IR. Faites confirmer ce point par votre comptable ou la CNSS.")
    if verse + dommages > PLAFOND:
        notes.append('Au-delà de 1 000 000 DH, les indemnités sont soumises à l’IR (CGI, article 57-7°).')
    prime, etale = D(s['indemnite_convenue']), s['ir_etale']
    if s['motif'] in CONVENUES:
        if prime and not s['indemnite_reference']:
            erreurs.append("Indiquez la référence de l'accord, du contrat ou de la convention qui fixe le montant.")
        if prime and s['plafond_cnss'] is None:
            erreurs.append('Indiquez la part qui n’est pas soumise à la CNSS (0 si tout est soumis).')
        volontaire = s['motif'] == 'DEPART_VOLONTAIRE'
        ligne('INDEMNITE_DEPART' if volontaire else 'PRIME_RETRAITE', CONVENUES[s['motif']], prime, min(prime, PLAFOND) if volontaire else 0, min(prime, D(s['plafond_cnss'] or 0)))
        if volontaire:
            if not prime:
                erreurs.append("Indiquez l'indemnité convenue avec le salarié.")
            notes.append("La loi ne fixe pas de montant pour un départ volontaire : c'est l'accord écrit qui compte. Il est exonéré d'IR jusqu'à 1 000 000 DH (CGI, article 57-7°).")
        else:
            notes.append("La loi ne prévoit pas de prime de départ à la retraite : elle vient du contrat, de la convention collective ou du règlement intérieur. Elle est soumise à l'IR.")
            if naissance and sortie < ajouter_mois(naissance, 60 * 12):
                notes.append("Le salarié a moins de 60 ans à la sortie : vérifiez qu'il peut partir à la retraite (Code du travail, article 526).")
            if prime and etale is None:
                notes.append("Une note de la DGI de 2011 admet de calculer l'impôt de cette prime en l'étalant sur quatre ans. Ici, elle est imposée en entier cette année : demandez à votre comptable si l'étalement s'applique.")
    elif prime:
        erreurs.append("L'indemnité convenue concerne seulement un départ volontaire ou un départ à la retraite.")
    if etale is not None:
        if s['motif'] != 'RETRAITE' or not prime:
            erreurs.append("L'impôt étalé concerne seulement une prime de départ à la retraite.")
        elif not s['ir_etale_reference']:
            erreurs.append("Indiquez l'origine du calcul de l'impôt étalé.")
        if D(etale) > prime:
            erreurs.append("L'impôt étalé ne peut pas dépasser la prime.")
    if s['motif'] == 'DECES':
        notes.append("Les sommes dues sont versées aux ayants droit du salarié (article 257).")
    total = lambda k: sum((D(x[k]) for x in lignes), D(0))
    return {'lignes': lignes, 'total': texte(total('montant')), 'hors_ir': texte(total('hors_ir')), 'hors_cnss': texte(total('hors_cnss')),
            'tranches': tranches, 'heures': heures, 'licenciement_legal': texte(legale), 'notes': notes,
            **({'prime_etalee': {'prime': texte(prime), 'impot': texte(etale)}} if etale is not None else {})}, erreurs
