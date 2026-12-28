"""Lot 987 : congés et absences du Personnel protégé, soldes et lien avec la paie."""
from datetime import date
from decimal import Decimal as D
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, model_validator
from sqlalchemy import text

from services import personnel_workflow_service as w
from services.paie_presence_moteur import droits_conge, jours_absence, nombre
from services.personnel_workflow_schemas import Base

TYPES = {'CONGE_PAYE': 'Congé payé', 'CONGE_SANS_SOLDE': 'Congé sans solde', 'ABSENCE_NON_JUSTIFIEE': 'Absence non justifiée',
         'MALADIE': 'Maladie', 'ACCIDENT_TRAVAIL': 'Accident du travail', 'MATERNITE': 'Maternité', 'NAISSANCE': 'Naissance',
         'EVENEMENT_FAMILIAL': 'Événement familial', 'AUTRE': 'Autre'}


class Absence(Base):
    employe_id: int = Field(gt=0, strict=True)
    type_absence: Literal[tuple(TYPES)]
    remuneree: bool = Field(strict=True)
    date_debut: date
    date_fin: date
    demi_journee: bool = Field(default=False, strict=True)
    jour_repos: int = Field(default=7, ge=1, le=7, strict=True)
    jours_feries: list[date] = Field(default_factory=list, max_length=60)
    motif: str = Field(min_length=1, max_length=500)

    @model_validator(mode='after')
    def coherente(self):
        if self.date_fin < self.date_debut:
            raise ValueError('La fin précède le début de l’absence.')
        if (self.date_fin - self.date_debut).days > 400:
            raise ValueError('Une absence ne peut pas dépasser 400 jours.')
        if self.demi_journee and self.date_debut != self.date_fin:
            raise ValueError('Une demi-journée concerne un seul jour.')
        if self.type_absence == 'CONGE_PAYE' and not self.remuneree:
            raise ValueError('Un congé payé est rémunéré.')
        if self.type_absence in {'CONGE_SANS_SOLDE', 'ABSENCE_NON_JUSTIFIEE'} and self.remuneree:
            raise ValueError('Ce type d’absence n’est pas rémunéré.')
        if any(not self.date_debut <= j <= self.date_fin for j in self.jours_feries):
            raise ValueError('Les jours fériés doivent être compris dans l’absence.')
        self.jours_feries = sorted(set(self.jours_feries))
        return self


class Decision(Base):
    motif: str = Field(min_length=1, max_length=500)


class Depart(Base):
    employe_id: int = Field(gt=0, strict=True)
    date_reference: date
    solde: D = Field(ge=-60, le=200, max_digits=4, decimal_places=1)
    motif: str = Field(min_length=1, max_length=500)


def installee(db):
    return bool(db.scalar(text("SELECT to_regclass('public.personnel_absences') IS NOT NULL")))


def autoriser(db, user, action=None):
    ctx = w.autoriser(db, user, action)
    if not installee(db):
        raise HTTPException(503, 'Installer la migration135 des congés et absences.')
    # La nature d'une absence peut révéler une donnée de santé.
    if w.SENSIBLE not in ctx['capacites']:
        raise HTTPException(403, 'Habilitation identifiants sensibles requise pour les congés et absences.')
    return ctx


def verrou(db, sid, eid):
    db.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:c,0))'), {'c': f'hisabpro:absences:{sid}:{eid}'})


def periodicite(db, sid, eid, debut, fin):
    """Mode de salaire applicable sur la période : 'mensuelle', 'journaliere', 'horaire', ou None."""
    return db.scalar(text('SELECT periodicite FROM personnel_remunerations_periodes WHERE societe_id=:s AND employe_id=:e AND date_effet<=:f '
                          'AND (date_fin_effet_exclue IS NULL OR date_fin_effet_exclue>:d) ORDER BY date_effet DESC LIMIT 1'), {'s': sid, 'e': eid, 'd': debut, 'f': fin})


def refuser_mois_paye(db, a):
    """Une absence qui change le salaire ne se modifie plus quand le bulletin du mois est établi.

    Une absence payée ne change que le salaire des personnes payées à l'heure ou à la journée."""
    if a['remuneree'] and periodicite(db, a['societe_id'], a['employe_id'], a['date_debut'], a['date_fin']) in (None, 'mensuelle') or not db.scalar(text("SELECT to_regclass('public.paie_bulletins') IS NOT NULL")):
        return
    p = db.scalar(text("SELECT min(periode) FROM paie_bulletins WHERE societe_id=:s AND employe_id=:e AND statut='VALIDE' "
                       "AND periode BETWEEN date_trunc('month',CAST(:d AS date)) AND :f"),
                  {'s': a['societe_id'], 'e': a['employe_id'], 'd': a['date_debut'], 'f': a['date_fin']})
    if p:
        raise HTTPException(409, f'Le bulletin de {p:%m/%Y} est déjà établi : annulez-le avant de modifier une absence de ce mois.')


@w.transaction
def creer(db, user, data):
    autoriser(db, user, 'proposer')
    sid = user['societe_id']
    d = w.dossier(db, sid, data.employe_id, bloquer=True)
    verrou(db, sid, data.employe_id)
    if d['statut'] in {'BROUILLON', 'A_VALIDER'}:
        raise HTTPException(409, 'Faire approuver le dossier du salarié avant de saisir une absence.')
    if d['date_embauche'] and data.date_debut < d['date_embauche'] or d['date_sortie_approuvee'] and data.date_fin > d['date_sortie_approuvee']:
        raise HTTPException(400, 'L’absence est hors des dates d’entrée et de sortie du salarié.')
    if db.scalar(text("SELECT EXISTS(SELECT 1 FROM personnel_absences WHERE societe_id=:s AND employe_id=:e AND statut IN ('DEMANDE','APPROUVE') AND date_debut<=:f AND date_fin>=:d)"),
                 {'s': sid, 'e': data.employe_id, 'd': data.date_debut, 'f': data.date_fin}):
        raise HTTPException(409, 'Une absence existe déjà sur cette période.')
    v = data.model_dump()
    jours = jours_absence(v)
    if jours <= 0:
        raise HTTPException(400, 'Aucun jour de travail dans cette période.')
    refuser_mois_paye(db, {**v, 'societe_id': sid})
    i = db.scalar(text('INSERT INTO personnel_absences(societe_id,employe_id,type_absence,remuneree,date_debut,date_fin,demi_journee,jour_repos,jours_feries,jours,motif,prepare_par) '
                       'VALUES(:s,:employe_id,:type_absence,:remuneree,:date_debut,:date_fin,:demi_journee,:jour_repos,CAST(:jours_feries AS date[]),:j,:motif,:u) RETURNING id'),
                  {**v, 's': sid, 'u': user['id'], 'j': jours})
    w.evenement(db, user, d, 'ABSENCE_DEMANDEE', f'Absence {i} enregistrée')
    return {'id': i, 'jours': nombre(jours), 'statut': 'DEMANDE'}


@w.transaction
def decider(db, user, ident, cible, data):
    from services.personnel_acces_service import validation_unique
    sid = user['societe_id']
    autoriser(db, user, 'proposer' if cible == 'ANNULE' else 'approuver')
    a = db.execute(text('SELECT * FROM personnel_absences WHERE id=:i AND societe_id=:s FOR UPDATE'), {'i': ident, 's': sid}).mappings().first()
    if not a:
        raise HTTPException(404, 'Absence introuvable dans cette société.')
    d = w.dossier(db, sid, a['employe_id'], bloquer=True)
    if user['id'] == d['utilisateur_beneficiaire_id']:
        raise HTTPException(403, 'Un salarié ne peut pas décider de sa propre absence.')
    if cible != 'ANNULE' and user['id'] == a['prepare_par'] and not validation_unique(db, sid):
        raise HTTPException(403, 'La décision doit être prise par un autre compte habilité.')
    if a['statut'] not in ({'DEMANDE', 'APPROUVE'} if cible == 'ANNULE' else {'DEMANDE'}):
        raise HTTPException(409, 'Cette absence est déjà traitée.')
    if cible == 'APPROUVE' or a['statut'] == 'APPROUVE':
        refuser_mois_paye(db, a)
    db.execute(text('UPDATE personnel_absences SET statut=:c,decision_par=:u,decision_at=clock_timestamp(),motif_decision=:m WHERE id=:i AND societe_id=:s'),
               {'c': cible, 'u': user['id'], 'm': data.motif, 'i': ident, 's': sid})
    w.evenement(db, user, d, 'ABSENCE_' + cible, f'Absence {ident} : décision enregistrée')
    return {'id': ident, 'statut': cible}


@w.transaction
def enregistrer_depart(db, user, data):
    autoriser(db, user, 'proposer')
    d = w.dossier(db, user['societe_id'], data.employe_id, bloquer=True)
    if d['date_embauche'] and data.date_reference < d['date_embauche']:
        raise HTTPException(400, 'La date de départ précède l’entrée du salarié.')
    if data.date_reference > date.today():
        raise HTTPException(400, 'La date de départ ne peut pas être future.')
    db.execute(text('INSERT INTO personnel_conges_departs(societe_id,employe_id,date_reference,solde,motif,auteur_id) VALUES(:s,:e,:d,:v,:m,:u)'),
               {'s': user['societe_id'], 'e': data.employe_id, 'd': data.date_reference, 'v': data.solde, 'm': data.motif, 'u': user['id']})
    w.evenement(db, user, d, 'CONGES_DEPART', 'Solde de départ des congés enregistré')
    return {'employe_id': data.employe_id}


def lister(db, user, employe_id, statut, decalage, limite):
    autoriser(db, user)
    p = {'s': user['societe_id'], 'e': employe_id, 'st': statut, 'o': decalage, 'l': limite}
    cond = 'a.societe_id=:s AND (CAST(:e AS integer) IS NULL OR a.employe_id=:e) AND (CAST(:st AS text) IS NULL OR a.statut=:st)'
    rows = db.execute(text('SELECT a.*,e.nom,u.nom AS prepare_par_nom FROM personnel_absences a JOIN employes e ON e.id=a.employe_id AND e.societe_id=a.societe_id '
                           f'JOIN utilisateurs u ON u.id=a.prepare_par WHERE {cond} ORDER BY a.date_debut DESC,a.id DESC OFFSET :o LIMIT :l'), p).mappings()
    return {'total': db.scalar(text(f'SELECT count(*) FROM personnel_absences a WHERE {cond}'), p), 'types': TYPES,
            'elements': [{**r, 'jours': nombre(r['jours']), 'libelle': TYPES[r['type_absence']]} for r in rows]}


def solde_salarie(db, sid, eid, au, entree, sortie=None):
    depart = db.execute(text('SELECT date_reference,solde FROM personnel_conges_departs WHERE societe_id=:s AND employe_id=:e ORDER BY id DESC LIMIT 1'), {'s': sid, 'e': eid}).mappings().first()
    if not depart or depart['date_reference'] > au:
        return None
    naissance = w.fiches(db, sid, [eid]).get(eid, {}).get('date_naissance')
    limite = min(au, sortie) if sortie else au
    r = droits_conge(depart['date_reference'], depart['solde'], limite, entree, naissance)
    pris = D(0); prevus = D(0)
    for a in db.execute(text("SELECT * FROM personnel_absences WHERE societe_id=:s AND employe_id=:e AND statut='APPROUVE' AND type_absence='CONGE_PAYE' AND date_fin>=:d"),
                        {'s': sid, 'e': eid, 'd': depart['date_reference']}).mappings():
        jusqu = jours_absence(a, depart['date_reference'], au)
        pris += jusqu
        prevus += jours_absence(a, depart['date_reference']) - jusqu
    ouverture = None
    if entree:
        from services.paie_presence_moteur import ajouter_mois
        ouverture = ajouter_mois(entree, 6)
    return {'date_reference': depart['date_reference'], **{k: nombre(r[k]) for k in ('depart', 'acquis', 'anciennete')}, 'pris': nombre(pris), 'prevus': nombre(prevus),
            'solde': nombre(r['total'] - pris), 'droit_ouvert_le': ouverture, 'droit_ouvert': ouverture is None or ouverture <= au}


def soldes(db, user, au):
    autoriser(db, user)
    rows = db.execute(text("SELECT d.employe_id,e.nom,d.matricule_cle AS matricule,e.date_embauche,d.date_sortie_approuvee FROM personnel_dossiers d "
                           "JOIN employes e ON e.id=d.employe_id AND e.societe_id=d.societe_id WHERE d.societe_id=:s AND d.statut IN ('ACTIF','SUSPENDU') ORDER BY e.nom,d.employe_id LIMIT 500"),
                      {'s': user['societe_id']}).mappings().all()
    return [{**r, 'conges': solde_salarie(db, user['societe_id'], r['employe_id'], au, r['date_embauche'], r['date_sortie_approuvee'])} for r in rows]


def du_mois(db, sid, eid, debut, fin):
    """Absences non payées du mois pour la paie : approuvées, et présence d'une demande en attente."""
    if not installee(db):
        return [], False
    rows = db.execute(text("SELECT * FROM personnel_absences WHERE societe_id=:s AND employe_id=:e AND NOT remuneree AND statut IN ('DEMANDE','APPROUVE') AND date_debut<=:f AND date_fin>=:d ORDER BY id"),
                      {'s': sid, 'e': eid, 'd': debut, 'f': fin}).mappings().all()
    return [r for r in rows if r['statut'] == 'APPROUVE'], any(r['statut'] == 'DEMANDE' for r in rows)
