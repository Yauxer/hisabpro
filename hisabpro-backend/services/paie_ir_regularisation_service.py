"""Lot 992 : régularisation annuelle de l'IR, avec la paie de décembre ou du mois de sortie.

Les montants viennent des bulletins valides de l'année et de leurs contrôles IR, dont les empreintes sont vérifiées,
et d'une reprise saisie pour les mois payés avant HisabPro. Un mois manquant bloque la régularisation, jamais la paie.
"""
from calendar import monthrange
from datetime import date
from decimal import Decimal as D
import json

from fastapi import HTTPException
from pydantic import Field, model_validator
from sqlalchemy import text

from services import paie_bulletins_service as bulletins, paie_campagnes_service as brut, personnel_fin_contrat_service as fin_contrat, personnel_workflow_service as w
from services import paie_ir_regularisation_moteur as moteur
from services.paie_ir_annuel_moteur import REFERENTIEL
from services.personnel_workflow_schemas import Base

Montant = lambda **k: Field(ge=0, max_digits=12, decimal_places=2, **k)


class Reprise(Base):
    du: int = Field(ge=1, le=11, strict=True)
    au: int = Field(ge=1, le=11, strict=True)
    brut_imposable: D = Montant()
    base_frais: D = Montant()
    cotisations: D = Montant()
    autres_deductions: D = Montant(default=D(0))
    ir_retenu: D = Montant()
    personnes_charge: int = Field(ge=0, le=20, strict=True)
    reference: str = Field(min_length=1, max_length=300)

    @model_validator(mode='after')
    def coherente(self):
        if self.au < self.du:
            raise ValueError('Le dernier mois de la reprise précède le premier.')
        if self.base_frais > self.brut_imposable:
            raise ValueError('La base des frais professionnels ne peut pas dépasser le brut imposable.')
        if self.cotisations + self.autres_deductions + self.ir_retenu > self.brut_imposable:
            raise ValueError('Les retenues de la reprise dépassent le brut imposable.')
        return self


class Situation(Base):
    employe_id: int = Field(gt=0, strict=True)
    annee: int = Field(ge=2026, le=2100, strict=True)
    seul_employeur: bool | None = Field(default=None, strict=True)
    reprise: Reprise | None = None
    motif: str = Field(min_length=1, max_length=500)


def installee(db):
    return bool(db.scalar(text("SELECT to_regclass('public.paie_ir_situations') IS NOT NULL")))


def situation_de(db, sid, eid, annee):
    if not installee(db):
        return None
    return db.execute(text('SELECT seul_employeur,reprise,motif FROM paie_ir_situations WHERE societe_id=:s AND employe_id=:e AND annee=:a ORDER BY id DESC LIMIT 1'),
                      {'s': sid, 'e': eid, 'a': annee}).mappings().first()


def ligne_controle(c, ir):
    """Faits fiscaux d'un mois, depuis le contrôle IR du bulletin."""
    b, d = c['bases_sources'], c['declaration']
    return {'mois': [int(c['periode'][5:7])], 'brut_imposable': b['brut_imposable'], 'base_frais': b['base_frais_professionnels'], 'cotisations': b['cotisations_salariales_deductibles'],
            'autres': d['autres_deductions_declarees'], 'frais': d['frais_professionnels_declares'], 'personnes': d['personnes_charge'], 'ir': ir}


def lignes_annee(db, sid, eid, annee):
    """Bulletins valides de l'année : [(ligne, bulletin)]."""
    r = []
    for b in db.execute(text("SELECT b.id,b.periode,b.contenu,b.empreinte,c.contenu AS controle,c.empreinte AS controle_empreinte FROM paie_bulletins b "
                             "JOIN paie_controles_mensuels c ON c.id=b.controle_id AND c.societe_id=b.societe_id "
                             "WHERE b.societe_id=:s AND b.employe_id=:e AND b.statut='VALIDE' AND extract(year FROM b.periode)=:a ORDER BY b.periode"),
                        {'s': sid, 'e': eid, 'a': annee}).mappings():
        if brut.empreinte(b['contenu']) != b['empreinte'] or brut.empreinte(b['controle']) != b['controle_empreinte']:
            raise HTTPException(409, f"Empreinte du bulletin de {b['periode']:%m/%Y} incohérente : ne pas utiliser ce bulletin.")
        r.append((ligne_controle(b['controle'], b['contenu']['ir_retenu']), b))
    return r


def concerne(e, debut):
    """Dernier mois de paie de l'année pour ce salarié."""
    fin = debut.replace(day=monthrange(debut.year, debut.month)[1])
    return debut.month == 12 or e['date_sortie_approuvee'] is not None and debut <= e['date_sortie_approuvee'] <= fin


def preparer(db, sid, e, debut, lignes):
    """(lignes à additionner hors mois courant, état, message). `lignes` : bulletins de l'année."""
    annee, entree, sortie = debut.year, e['date_embauche'], e['date_sortie_approuvee']
    s = situation_de(db, sid, e['employe_id'], annee)
    avant = [x for x, b in lignes if b['periode'] < debut]
    connus = {m for x in avant for m in x['mois']}
    rep = s and s['reprise']
    if rep:
        repris = set(range(rep['du'], rep['au'] + 1))
        if repris & connus or rep['au'] >= debut.month:
            return avant, 'A_COMPLETER', 'La reprise couvre un mois qui a déjà un bulletin : corrigez-la.'
        avant = [{'mois': sorted(repris), 'brut_imposable': rep['brut_imposable'], 'base_frais': rep['base_frais'], 'cotisations': rep['cotisations'],
                  'autres': rep['autres_deductions'], 'frais': None, 'personnes': rep['personnes_charge'], 'ir': rep['ir_retenu']}, *avant]
        connus |= repris
    if annee != REFERENTIEL['annee']:
        return avant, 'NON_DISPONIBLE', f"Barème annuel {annee} non disponible."
    if any(b['periode'] > debut for _, b in lignes):
        return avant, 'NON_DISPONIBLE', 'Un bulletin plus récent existe déjà cette année.'
    premier = entree.month if entree and entree.year == annee else 1
    manquants = moteur.mois_manquants(premier, debut.month - 1, connus)
    if manquants:
        return avant, 'A_COMPLETER', 'Mois sans bulletin : ' + ', '.join(moteur.MOIS[m - 1] for m in manquants) + '. Établissez les bulletins ou saisissez les montants déjà payés.'
    particuliers = [x['mois'][0] for x in avant if x['frais'] is not None and not moteur.frais_habituels(x['base_frais'], x['frais'])]
    if particuliers:
        return avant, 'NON_DISPONIBLE', 'Frais professionnels particuliers en ' + ', '.join(moteur.MOIS[m - 1] for m in particuliers) + ' : à régulariser à la main.'
    entiere = debut.month == 12 and (entree is None or entree <= date(annee, 1, 1)) and (sortie is None or sortie >= date(annee, 12, 31))
    if not entiere and not (s and s['seul_employeur']):
        if s and s['seul_employeur'] is False:
            return avant, 'AUTRE_EMPLOYEUR', "Autre employeur dans l'année : le salarié régularise lui-même avec sa déclaration annuelle."
        return avant, 'A_CONFIRMER', "Année incomplète : confirmez que le salarié n'a pas eu d'autre employeur dans l'année."
    return avant, 'PRET', None


def pour_bulletin(db, sid, e, controle, debut, disponible):
    """(régularisation à figer dans le bulletin ou None, message ou None)."""
    if not concerne(e, debut):
        return None, None
    avant, etat, message = preparer(db, sid, e, debut, lignes_annee(db, sid, e['employe_id'], debut.year))
    if etat != 'PRET':
        return None, "Impôt de l'année non régularisé. " + message
    r = moteur.calculer([*avant, ligne_controle(controle, '0')], fin_contrat.prime_etalee(db, sid, e['employe_id'], e['date_sortie_approuvee']))
    retenu = max(D(0), min(D(r['ir_du_mois']), disponible))
    r = {'annee': debut.year, **r, 'ir_habituel': bulletins.texte(bulletins.ir_arrondi(controle)), 'ir_retenu': moteur.texte(retenu), 'reste_a_retenir': moteur.texte(D(r['ir_du_mois']) - retenu)}
    return r, message_resultat(r)


def message_resultat(r):
    prime = r.get('prime_etalee')
    r = {k: str(r[k]).replace('.', ',') for k in ('impot_annuel', 'deja_retenu', 'trop_retenu', 'reste_a_retenir')}
    m = f"Impôt de l'année régularisé : {r['impot_annuel']} DH dus, {r['deja_retenu']} DH déjà retenus avant ce mois."
    if prime:
        m += f" Dont {prime['impot'].replace('.', ',')} DH pour la prime de retraite, impôt étalé sur quatre ans."
    if r['trop_retenu'] != '0,00':
        m += (f" Trop retenu : {r['trop_retenu']} DH, non remboursés sur le bulletin. Le salarié peut demander la restitution avec sa déclaration annuelle de revenu (CGI, articles 82, 86 et 241 bis).")
    if r['reste_a_retenir'] != '0,00':
        m += f" Le salaire du mois ne suffit pas : il reste {r['reste_a_retenir']} DH d'impôt à verser. Voyez votre comptable."
    return m


def lister(db, user, periode):
    """Salariés dont c'est le dernier mois de paie de l'année, avec l'état de leur régularisation."""
    from services.paie_mois_service import salaries_actifs
    bulletins.autoriser(db, user)
    sid, debut = user['societe_id'], periode.replace(day=1)
    elements = []
    for e in salaries_actifs(db, sid, debut, debut.replace(day=monthrange(debut.year, debut.month)[1])):
        if not concerne(e, debut):
            continue
        lignes = lignes_annee(db, sid, e['employe_id'], debut.year)
        courant = next(((x, b) for x, b in lignes if b['periode'] == debut), None)
        avant, etat, message = preparer(db, sid, e, debut, lignes)
        resultat = courant and courant[1]['contenu'].get('regularisation_ir')
        if resultat:
            a_jour = etat == 'PRET' and all(resultat[k] == v for k, v in moteur.calculer([*avant, {**courant[0], 'ir': '0'}], resultat.get('prime_etalee')).items())
            etat, message = ('FAIT', message_resultat(resultat)) if a_jour else ('A_REFAIRE', "L'année a changé depuis ce bulletin : annulez-le, puis relancez le calcul.")
        elif courant:
            message = "Bulletin établi sans régularisation. " + (message or 'Annulez-le, puis relancez le calcul pour régulariser.')
            etat = 'SANS'
        s = situation_de(db, sid, e['employe_id'], debut.year)
        elements.append({'employe_id': e['employe_id'], 'nom': e['nom'], 'date_embauche': e['date_embauche'], 'date_sortie': e['date_sortie_approuvee'], 'etat': etat, 'message': message, 'resultat': resultat,
                         'mois_connus': sorted(m for x in avant for m in x['mois']), 'brut_connu': moteur.texte(sum((D(x['brut_imposable']) for x in avant), D(0))),
                         'ir_connu': moteur.texte(sum((D(x['ir']) for x in avant), D(0))), 'situation': s and dict(s), 'bulletin_id': courant and courant[1]['id']})
    return {'periode': debut, 'annee': debut.year, 'saisie_disponible': installee(db), 'elements': elements}


@w.transaction
def enregistrer(db, user, data):
    bulletins.autoriser(db, user, 'proposer')
    if not installee(db):
        raise HTTPException(503, 'Installer la migration140 de la régularisation annuelle de l’IR.')
    sid = user['societe_id']
    bulletins.verrou(db, sid)
    if not db.scalar(text('SELECT EXISTS(SELECT 1 FROM employes WHERE id=:e AND societe_id=:s)'), {'e': data.employe_id, 's': sid}):
        raise HTTPException(404, 'Salarié introuvable dans cette société.')
    lignes = lignes_annee(db, sid, data.employe_id, data.annee)
    if any('regularisation_ir' in b['contenu'] for _, b in lignes):
        raise HTTPException(409, "L'impôt de l'année est déjà régularisé : annulez d'abord le dernier bulletin.")
    if data.reprise:
        communs = {m for x, _ in lignes for m in x['mois']} & set(range(data.reprise.du, data.reprise.au + 1))
        if communs:
            raise HTTPException(409, 'Ces mois ont déjà un bulletin dans HisabPro : ' + ', '.join(moteur.MOIS[m - 1] for m in sorted(communs)) + '.')
    db.execute(text('INSERT INTO paie_ir_situations(societe_id,employe_id,annee,seul_employeur,reprise,motif,auteur_id) VALUES(:s,:e,:a,:q,CAST(:r AS jsonb),:m,:u)'),
               {'s': sid, 'e': data.employe_id, 'a': data.annee, 'q': data.seul_employeur, 'r': json.dumps(data.reprise.model_dump(mode='json')) if data.reprise else None,
                'm': data.motif, 'u': user['id']})
    return {'employe_id': data.employe_id, 'annee': data.annee}
