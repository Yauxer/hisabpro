"""Lot 991 : préparation et approbation des indemnités de fin de contrat, reprises par la paie du mois de sortie."""
from datetime import date, timedelta
from decimal import Decimal as D
import json
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, field_validator
from sqlalchemy import text

from services import paie_fin_contrat_moteur as moteur, paie_temps_moteur as temps
from services import personnel_absences_service as absences, personnel_pointage_service as pointage, personnel_workflow_service as w
from services.paie_presence_moteur import nombre
from services.personnel_workflow_schemas import Base

Montant = lambda **k: Field(ge=0, max_digits=12, decimal_places=2, **k)


class Saisie(Base):
    motif: Literal[tuple(moteur.MOTIFS)]
    categorie: Literal[tuple(moteur.CATEGORIES)]
    jours_conge: D = Field(ge=0, le=120, max_digits=5, decimal_places=2)
    salaire_mensuel: D = Montant()
    salaire_moyen: D = Montant()
    preavis_mois: int = Field(default=0, ge=0, le=12, strict=True)
    preavis_jours: int = Field(default=0, ge=0, le=30, strict=True)
    preavis_reference: str | None = Field(default=None, max_length=300)
    delegue: bool = Field(default=False, strict=True)
    licenciement_convenu: D | None = Montant(default=None)
    dommages: D = Montant(default=D(0))
    accord: Literal[tuple(moteur.ACCORDS)] = 'AUCUN'
    reference_accord: str | None = Field(default=None, max_length=300)
    indemnite_convenue: D = Montant(default=D(0))
    indemnite_reference: str | None = Field(default=None, max_length=300)
    plafond_cnss: D | None = Montant(default=None)
    ir_etale: D | None = Montant(default=None)
    ir_etale_reference: str | None = Field(default=None, max_length=300)

    @field_validator('preavis_reference', 'reference_accord', 'indemnite_reference', 'ir_etale_reference')
    @classmethod
    def vide(cls, v):
        return (v or '').strip() or None


class Enregistrement(Base):
    employe_id: int = Field(gt=0, strict=True)
    revision: int = Field(default=0, ge=0, strict=True)
    saisie: Saisie


Decision = pointage.Decision


def installee(db):
    return bool(db.scalar(text("SELECT to_regclass('public.personnel_fins_contrat') IS NOT NULL")))


def autoriser(db, user, action=None):
    ctx = w.autoriser(db, user, action)
    if not installee(db):
        raise HTTPException(503, 'Installer la migration139 des indemnités de fin de contrat.')
    if not {w.REMUNERATION, w.SENSIBLE} <= set(ctx['capacites']):
        raise HTTPException(403, 'Habilitations rémunération et identifiants sensibles requises pour les fins de contrat.')
    return ctx


def active(db, sid, eid, bloquer=False):
    return db.execute(text("SELECT * FROM personnel_fins_contrat WHERE societe_id=:s AND employe_id=:e AND statut IN ('BROUILLON','APPROUVE')" + (' FOR UPDATE' if bloquer else '')),
                      {'s': sid, 'e': eid}).mappings().first()


def situation(db, ctx, d):
    """Faits du dossier à la sortie, et valeurs proposées que l'utilisateur peut corriger."""
    from services.personnel_documents_service import duree_contrat
    sid, eid, sortie = d['societe_id'], d['employe_id'], d['date_sortie_approuvee']
    if sortie is None:
        raise HTTPException(409, 'Faites d’abord approuver la date de sortie du salarié.')
    entree = d['date_embauche']
    if entree is None or entree > sortie:
        raise HTTPException(409, 'Date d’entrée du salarié manquante ou incohérente.')
    p = w.projection(db, d, ctx, max(entree, sortie - timedelta(1)))
    if not p['contrat'] or not p['remuneration']:
        raise HTTPException(409, 'Contrat et rémunération approuvés requis à la date de sortie.')
    periode = sortie.replace(day=1)
    societe = pointage.reglage_au(db, sid, periode)
    reglage = pointage.reglage_de(db, sid, eid, periode, societe)
    prime = pointage.anciennete_salarie(db, sid, eid, entree, periode, societe)
    r, mode = p['remuneration'], p['remuneration']['periodicite']
    base = D(r['montant']) if mode == 'mensuelle' else D(temps.base_au_temps(mode, r['montant'], dict.fromkeys(('travail', 'feries', 'conges'), D(0)), reglage)['base_mensuelle'])
    mensuel = moteur.argent(base * (100 + prime['taux']) / 100)
    bulletins = db.execute(text("SELECT periode,contenu->>'brut' AS brut FROM paie_bulletins WHERE societe_id=:s AND employe_id=:e AND statut='VALIDE' AND periode<:p "
                                "AND periode>=CAST(:p AS date)-interval '12 months' ORDER BY periode"), {'s': sid, 'e': eid, 'p': periode}).mappings().all() \
        if db.scalar(text("SELECT to_regclass('public.paie_bulletins') IS NOT NULL")) else []
    moyen = moteur.argent(sum((D(b['brut']) for b in bulletins), D(0)) / len(bulletins)) if bulletins else mensuel
    solde = absences.solde_salarie(db, sid, eid, sortie, entree, sortie) if absences.installee(db) else None
    naissance = w.fiches(db, sid, [eid]).get(eid, {}).get('date_naissance')
    jours = moteur.jours_conge(solde and solde['solde'], solde and solde['date_reference'], entree, sortie, naissance)
    annees, reste, mois = moteur.anciennete(entree, sortie)
    duree = duree_contrat(p['contrat']['type_contrat'])
    cdi = duree == 'à durée indéterminée'
    categorie = str(p['fiche'].get('categorie') or '').strip().lower()
    plafond = moteur.plafond_cnss(sortie.year)
    return {'cdi': cdi, 'entree': entree, 'sortie': sortie, 'naissance': naissance, 'heures_annuelles': D(reglage['heures_annuelles']),
            'faits': {'date_embauche': entree, 'date_sortie': sortie, 'contrat': duree, 'cdi': cdi, 'anciennete': {'annees': annees, 'mois': mois - 12 * annees}, 'annees_comptees': annees + reste,
                      'periodicite': mode, 'prime_anciennete': prime['taux'], 'bulletins_retenus': len(bulletins), 'solde_conges': solde and solde['solde'], 'motif_dossier': w.motif_sortie(db, d),
                      'preavis_legal': {c: dict(zip(('mois', 'jours'), moteur.preavis_legal(c, entree, sortie))) for c in moteur.CATEGORIES} if cdi else None},
            'proposition': {'categorie': 'CADRE' if categorie.startswith('cadre') else 'EMPLOYE' if categorie.startswith(('employ', 'ouvrier')) else None,
                            'jours_conge': None if jours is None else nombre(jours), 'salaire_mensuel': moteur.texte(mensuel), 'salaire_moyen': moteur.texte(moyen),
                            'plafond_cnss': None if plafond is None else moteur.texte(plafond)}}


def calcul(s, saisie):
    return moteur.calculer(saisie.model_dump(), s['entree'], s['sortie'], s['cdi'], s['heures_annuelles'], s['naissance'])


def fiche_sortie(r):
    return r and {k: r[k] for k in ('id', 'revision', 'statut', 'date_sortie', 'saisie', 'resultat', 'prepare_par', 'motif_decision')}


def lire(db, user, eid):
    ctx = autoriser(db, user)
    d = w.dossier(db, user['societe_id'], eid)
    s = situation(db, ctx, d)
    periode = d['date_sortie_approuvee'].replace(day=1)
    bulletin = db.scalar(text("SELECT id FROM paie_bulletins WHERE societe_id=:s AND employe_id=:e AND periode=:p AND statut='VALIDE'"),
                         {'s': user['societe_id'], 'e': eid, 'p': periode}) if db.scalar(text("SELECT to_regclass('public.paie_bulletins') IS NOT NULL")) else None
    return {'employe_id': eid, 'faits': s['faits'], 'proposition': s['proposition'], 'fin': fiche_sortie(active(db, user['societe_id'], eid)), 'bulletin_id': bulletin,
            'est_beneficiaire': d['utilisateur_beneficiaire_id'] == user['id'], 'motifs': moteur.MOTIFS, 'categories': moteur.CATEGORIES, 'accords': moteur.ACCORDS}


def simuler(db, user, eid, saisie):
    """Montants affichés pendant la saisie ; rien n'est enregistré."""
    ctx = autoriser(db, user)
    r, erreurs = calcul(situation(db, ctx, w.dossier(db, user['societe_id'], eid)), saisie)
    return {**r, 'erreurs': erreurs}


def dossier_modifiable(db, user, eid):
    d = w.dossier(db, user['societe_id'], eid, bloquer=True)
    if d['utilisateur_beneficiaire_id'] == user['id']:
        raise HTTPException(403, 'Un salarié ne peut pas préparer ni décider sa propre fin de contrat.')
    return d


@w.transaction
def enregistrer(db, user, data):
    ctx = autoriser(db, user, 'proposer')
    sid, eid = user['societe_id'], data.employe_id
    d = dossier_modifiable(db, user, eid)
    s = situation(db, ctx, d)
    pointage.refuser_mois_paye(db, sid, s['sortie'].replace(day=1), eid)
    r, erreurs = calcul(s, data.saisie)
    if erreurs:
        raise HTTPException(400, ' '.join(erreurs))
    f = active(db, sid, eid, True)
    if f and f['statut'] != 'BROUILLON':
        raise HTTPException(409, 'Ces indemnités sont approuvées : annulez-les avant de les modifier.')
    if (f['revision'] if f else 0) != data.revision:
        raise HTTPException(409, 'Fin de contrat modifiée entre-temps. Rechargez avant de réessayer.')
    p = {'s': sid, 'e': eid, 'd': s['sortie'], 'j': json.dumps(data.saisie.model_dump(mode='json')), 'r': json.dumps(r), 'u': user['id']}
    if f:
        db.execute(text('UPDATE personnel_fins_contrat SET date_sortie=:d,saisie=CAST(:j AS jsonb),resultat=CAST(:r AS jsonb),prepare_par=:u,modifie_at=clock_timestamp(),revision=revision+1 '
                        'WHERE id=:i AND societe_id=:s'), {**p, 'i': f['id']})
        ident = f['id']
    else:
        ident = db.scalar(text('INSERT INTO personnel_fins_contrat(societe_id,employe_id,date_sortie,saisie,resultat,prepare_par) VALUES(:s,:e,:d,CAST(:j AS jsonb),CAST(:r AS jsonb),:u) RETURNING id'), p)
    return {'id': ident, 'revision': data.revision + 1, 'statut': 'BROUILLON', 'resultat': r}


@w.transaction
def decider(db, user, ident, cible, data):
    from services.personnel_acces_service import validation_unique
    sid = user['societe_id']
    ctx = autoriser(db, user, 'proposer' if cible == 'ANNULE' else 'approuver')
    q = 'SELECT * FROM personnel_fins_contrat WHERE id=:i AND societe_id=:s'
    f = db.execute(text(q), {'i': ident, 's': sid}).mappings().first()
    if not f:
        raise HTTPException(404, 'Fin de contrat introuvable dans cette société.')
    d = dossier_modifiable(db, user, f['employe_id'])
    f = db.execute(text(q + ' FOR UPDATE'), {'i': ident, 's': sid}).mappings().one()
    if f['statut'] not in ({'BROUILLON', 'APPROUVE'} if cible == 'ANNULE' else {'BROUILLON'}):
        raise HTTPException(409, 'Cette fin de contrat est déjà traitée.')
    if f['revision'] != data.revision:
        raise HTTPException(409, 'Fin de contrat modifiée entre-temps. Rechargez avant de réessayer.')
    if cible == 'APPROUVE' and user['id'] == f['prepare_par'] and not validation_unique(db, sid):
        raise HTTPException(403, 'L’approbation doit être faite par un autre compte habilité.')
    pointage.refuser_mois_paye(db, sid, f['date_sortie'].replace(day=1), f['employe_id'])
    if cible == 'APPROUVE':
        s = situation(db, ctx, d)
        r, erreurs = calcul(s, Saisie.model_validate(f['saisie']))
        if erreurs or s['sortie'] != f['date_sortie'] or r != f['resultat']:
            raise HTTPException(409, 'Le dossier ou un réglage a changé : enregistrez de nouveau les indemnités avant de les approuver.')
    db.execute(text('UPDATE personnel_fins_contrat SET statut=:c,decision_par=:u,decision_at=clock_timestamp(),motif_decision=:m WHERE id=:i AND societe_id=:s'),
               {'c': cible, 'u': user['id'], 'm': data.motif, 'i': ident, 's': sid})
    w.evenement(db, user, d, 'FIN_CONTRAT_' + cible, 'Indemnités de fin de contrat : décision enregistrée')
    return {'id': ident, 'statut': cible}


# ── Paie ────────────────────────────────────────────────────────────────────

def du_mois(db, sid, d, debut, fin):
    """(lignes approuvées du mois de sortie, message bloquant ou None)."""
    sortie = d['date_sortie_approuvee']
    if sortie is None or not debut <= sortie <= fin or not installee(db):
        return [], None
    f = active(db, sid, d['employe_id'])
    if f is None:
        return [], None
    if f['statut'] == 'BROUILLON':
        return [], 'Les indemnités de fin de contrat restent à approuver ou à annuler.'
    if f['date_sortie'] != sortie:
        return [], 'La date de sortie a changé depuis l’approbation des indemnités de fin de contrat.'
    return f['resultat']['lignes'], None


def prime_etalee(db, sid, eid, sortie):
    """Prime de retraite approuvée dont l'impôt étalé est fourni : {'prime', 'impot'} ou None."""
    f = active(db, sid, eid) if sortie and installee(db) else None
    return f['resultat'].get('prime_etalee') if f and f['statut'] == 'APPROUVE' and f['date_sortie'] == sortie else None


AVERTISSEMENT_IR = 'Impôt du mois calculé avec les indemnités, comme un revenu mensuel habituel : il peut être plus élevé que l’impôt de l’année. À régulariser avec votre comptable.'


def avertissement(db, sid, e, fin):
    """Texte à montrer avec le bulletin du mois de sortie."""
    f = active(db, sid, e['employe_id']) if installee(db) else None
    if not f or f['statut'] != 'APPROUVE':
        return None
    r = [AVERTISSEMENT_IR] \
        if any(D(x['montant']) > D(x['hors_ir']) for x in f['resultat']['lignes']) else []
    reste = db.scalar(text("SELECT coalesce(sum(a.montant),0)-coalesce(sum((SELECT sum((r->>'montant')::numeric) FROM paie_bulletins b CROSS JOIN LATERAL jsonb_array_elements(b.contenu->'retenues_avances') r "
                           "WHERE b.societe_id=a.societe_id AND b.statut='VALIDE' AND r->>'avance_id'=a.id::text)),0) FROM paie_avances a WHERE a.societe_id=:s AND a.employe_id=:e AND a.statut='ACTIVE'"),
                      {'s': sid, 'e': e['employe_id']})
    if reste > 0:
        r.append(f'Avances et prêts non remboursés avant ce bulletin : {moteur.texte(reste)} DH.')
    return ' '.join(r)
