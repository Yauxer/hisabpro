"""Lot 989 : candidatures. Données limitées, supprimables ; pièces chiffrées par le coffre RH.

Cadre lu : délibération CNDP n° 298-AU-2014 du 11/04/2014, articles 3, 4, 6 et 7.
"""
import base64
from datetime import date
from typing import Literal

from fastapi import HTTPException
from pydantic import EmailStr, Field, model_validator
from sqlalchemy import text

from services import personnel_coffre_service as coffre, personnel_workflow_service as w
from services.personnel_coffre_crypto import ConfigurationCoffreError, IntegriteCoffreError
from services.personnel_organigramme_service import exiger
from services.personnel_workflow_schemas import Base, Creation

CHAMPS = ('nom', 'poste', 'email', 'telephone', 'adresse', 'niveau_etudes', 'formation', 'experience', 'note', 'date_candidature', 'conserver_jusqu_au', 'statut')
CATEGORIES = Literal['cv', 'lettre', 'diplome', 'autre']


class Candidature(Base):
    nom: str = Field(min_length=1, max_length=150)
    poste: str = Field(min_length=1, max_length=150)
    email: EmailStr | None = None
    telephone: str | None = Field(default=None, max_length=50)
    adresse: str | None = Field(default=None, max_length=300)
    niveau_etudes: str | None = Field(default=None, max_length=120)
    formation: str | None = Field(default=None, max_length=2000)
    experience: str | None = Field(default=None, max_length=2000)
    note: str | None = Field(default=None, max_length=2000)
    date_candidature: date
    conserver_jusqu_au: date
    statut: Literal['RECUE', 'ENTRETIEN', 'RETENUE', 'REFUSEE'] = 'RECUE'
    information_confirmee: Literal[True]

    @model_validator(mode='after')
    def dates(self):
        if self.date_candidature > date.today():
            raise ValueError('La date de candidature ne peut pas être future.')
        if self.conserver_jusqu_au < self.date_candidature:
            raise ValueError('La date de suppression prévue précède la candidature.')
        return self


class Modification(Candidature):
    revision: int = Field(gt=0, strict=True)


class Suppression(Base):
    confirmation: Literal['SUPPRIMER_CANDIDATURE']


class Embauche(Creation):
    revision: int = Field(gt=0, strict=True)


def acces(db, user, ecriture=False):
    ctx = w.autoriser(db, user, 'proposer' if ecriture else None); exiger(db)
    if w.SENSIBLE not in ctx['capacites']:
        raise HTTPException(403, 'Habilitation identifiants sensibles requise pour les candidatures.')
    return ctx


def tracer(db, user, ident, action):
    db.execute(text('INSERT INTO personnel_candidatures_journal(societe_id,candidature_id,action,auteur_id) VALUES(:s,:i,:a,:u)'),
        {'s': user['societe_id'], 'i': ident, 'a': action, 'u': user['id']})


def trouver(db, user, ident, bloquer=False):
    r = db.execute(text('SELECT * FROM personnel_candidatures WHERE id=:i AND societe_id=:s' + (' FOR UPDATE' if bloquer else '')), {'i': ident, 's': user['societe_id']}).mappings().first()
    if r is None:
        raise HTTPException(404, 'Candidature introuvable dans cette société.')
    return r


def vue(r):
    return {**{k: r[k] for k in ('id', *CHAMPS, 'employe_id', 'revision', 'cree_at')}, 'a_supprimer': r['conserver_jusqu_au'] < date.today()}


def lister(db, user, statut, recherche, decalage, limite):
    acces(db, user)
    p = {'s': user['societe_id'], 'd': decalage, 'l': limite, 'j': date.today()}; ou = 'societe_id=:s'
    if statut:
        ou += ' AND statut=:st'; p['st'] = statut
    if recherche:
        ou += ' AND (nom ILIKE :q OR poste ILIKE :q)'; p['q'] = '%' + recherche.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    rows = db.execute(text(f'SELECT * FROM personnel_candidatures WHERE {ou} ORDER BY date_candidature DESC,id DESC OFFSET :d LIMIT :l'), p).mappings().all()
    return {'total': db.scalar(text(f'SELECT count(*) FROM personnel_candidatures WHERE {ou}'), p), 'elements': [vue(r) for r in rows],
            'a_supprimer': db.scalar(text('SELECT count(*) FROM personnel_candidatures WHERE societe_id=:s AND conserver_jusqu_au<:j'), p)}


def lire(db, user, ident):
    acces(db, user); r = trouver(db, user, ident)
    pieces = db.execute(text('SELECT id,categorie,mime,octets,deposee_at FROM personnel_candidatures_pieces WHERE candidature_id=:i AND societe_id=:s ORDER BY id'),
        {'i': ident, 's': user['societe_id']}).mappings().all()
    return {**vue(r), 'pieces': [dict(x) for x in pieces], 'depot_possible': coffre.etat(db, user)['collecte_autorisee']}


@w.transaction
def creer(db, user, data):
    acces(db, user, True)
    ident = db.scalar(text(f"INSERT INTO personnel_candidatures(societe_id,information_confirmee,cree_par,modifie_par,{','.join(CHAMPS)}) VALUES(:s,true,:u,:u,{','.join(':' + k for k in CHAMPS)}) RETURNING id"),
        {**data.model_dump(), 's': user['societe_id'], 'u': user['id']})
    tracer(db, user, ident, 'CREEE')
    return vue(trouver(db, user, ident))


def ouverte(db, user, ident, revision=None):
    r = trouver(db, user, ident, True)
    if r['statut'] == 'EMBAUCHEE':
        raise HTTPException(409, 'Ce candidat est déjà salarié : modifiez sa fiche.')
    if revision is not None and r['revision'] != revision:
        raise HTTPException(409, 'Cette candidature a changé entre-temps. Rechargez-la.')
    return r


@w.transaction
def modifier(db, user, ident, data):
    acces(db, user, True); ouverte(db, user, ident, data.revision)
    db.execute(text(f"UPDATE personnel_candidatures SET {','.join(f'{k}=:{k}' for k in CHAMPS)},revision=revision+1,modifie_par=:u,modifie_at=clock_timestamp() WHERE id=:i AND societe_id=:s"),
        {**data.model_dump(), 'i': ident, 's': user['societe_id'], 'u': user['id']})
    tracer(db, user, ident, 'MODIFIEE')
    return vue(trouver(db, user, ident))


@w.transaction
def supprimer(db, user, ident, data):
    acces(db, user, True); trouver(db, user, ident, True)
    db.execute(text('DELETE FROM personnel_candidatures WHERE id=:i AND societe_id=:s'), {'i': ident, 's': user['societe_id']})
    tracer(db, user, ident, 'SUPPRIMEE')
    return {'id': ident, 'supprimee': True}


@w.transaction
def embaucher(db, user, ident, data):
    """Dossier salarié et lien créés ensemble : l'un n'existe pas sans l'autre."""
    acces(db, user, True); r = ouverte(db, user, ident, data.revision)
    if r['statut'] != 'RETENUE':
        raise HTTPException(409, 'Passez d’abord la candidature au statut « Retenue ».')
    d = w.creer.__wrapped__(db, user, Creation(**data.model_dump(exclude={'revision'}, exclude_unset=True)))
    db.execute(text("UPDATE personnel_candidatures SET statut='EMBAUCHEE',employe_id=:e,revision=revision+1,modifie_par=:u,modifie_at=clock_timestamp() WHERE id=:i AND societe_id=:s"),
        {'e': d['employe_id'], 'u': user['id'], 'i': ident, 's': user['societe_id']})
    tracer(db, user, ident, 'EMBAUCHEE')
    return d


def collecte(db, user, ident):
    acces(db, user, True); ouverte(db, user, ident)
    p = coffre.politique(db, user['societe_id'])
    if not p:
        raise HTTPException(409, 'Le coffre RH n’est pas prêt : un administrateur doit le configurer dans Habilitations avant d’ajouter un CV.')
    return p, coffre.trousseau()


@w.transaction
def deposer(db, user, ident, categorie, brut):
    p, cles = collecte(db, user, ident)
    if not brut or len(brut) > coffre.MAX_PIECE:
        raise HTTPException(413, 'Pièce vide ou dépassant la limite de 4 Mo.')
    mime = coffre.type_piece(brut)
    pid = db.scalar(text("SELECT nextval(pg_get_serial_sequence('public.personnel_candidatures_pieces','id'))"))
    cle, jeton = cles.chiffrer('piece-candidature', {'societe_id': user['societe_id'], 'candidature_id': ident, 'piece_id': pid}, {'contenu': base64.b64encode(brut).decode('ascii'), 'mime': mime})
    db.execute(text('INSERT INTO personnel_candidatures_pieces(id,societe_id,candidature_id,politique_id,categorie,mime,octets,cle_id,contenu_chiffre,deposee_par) VALUES(:p,:s,:i,:po,:c,:m,:n,:k,:j,:u)'),
        {'p': pid, 's': user['societe_id'], 'i': ident, 'po': p['id'], 'c': categorie, 'm': mime, 'n': len(brut), 'k': cle, 'j': jeton, 'u': user['id']})
    tracer(db, user, ident, 'PIECE_DEPOSEE')
    return {'id': pid, 'categorie': categorie, 'mime': mime, 'octets': len(brut)}


def piece(db, user, ident, pid):
    r = db.execute(text('SELECT * FROM personnel_candidatures_pieces WHERE id=:p AND candidature_id=:i AND societe_id=:s'), {'p': pid, 'i': ident, 's': user['societe_id']}).mappings().first()
    if r is None:
        raise HTTPException(404, 'Pièce introuvable dans cette candidature.')
    return r


@w.transaction
def telecharger(db, user, ident, pid):
    acces(db, user); r = piece(db, user, ident, pid)
    try:
        d = coffre.trousseau().dechiffrer(r['cle_id'], r['contenu_chiffre'], 'piece-candidature', {'societe_id': user['societe_id'], 'candidature_id': ident, 'piece_id': pid})
        brut = base64.b64decode(d['contenu'], validate=True)
        if len(brut) != r['octets'] or d['mime'] != r['mime']:
            raise IntegriteCoffreError()
    except ConfigurationCoffreError:
        raise HTTPException(503, 'Une clé du coffre RH est indisponible.') from None
    except (IntegriteCoffreError, ValueError, TypeError, KeyError):
        raise HTTPException(409, 'Intégrité de la pièce non vérifiée ; aucun contenu restitué.') from None
    tracer(db, user, ident, 'PIECE_CONSULTEE')
    return brut, r['mime'], r['categorie']


@w.transaction
def supprimer_piece(db, user, ident, pid):
    acces(db, user, True); piece(db, user, ident, pid)
    db.execute(text('DELETE FROM personnel_candidatures_pieces WHERE id=:p AND candidature_id=:i AND societe_id=:s'), {'p': pid, 'i': ident, 's': user['societe_id']})
    tracer(db, user, ident, 'PIECE_SUPPRIMEE')
    return {'id': pid, 'supprimee': True}
