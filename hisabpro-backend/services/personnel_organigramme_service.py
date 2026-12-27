"""Lot 989 : photo du salarié et organigramme (qui dépend de qui)."""
import base64
from datetime import date
from io import BytesIO

from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import Field
from sqlalchemy import text

from services import personnel_workflow_service as w
from services.personnel_workflow_schemas import Base

MAX_PHOTO = 10 * 1024 * 1024
COTE = 240


class Lien(Base):
    employe_id: int = Field(gt=0, strict=True)
    responsable_id: int | None = Field(default=None, gt=0, strict=True)


def installe(db):
    return bool(db.scalar(text("SELECT to_regclass('public.personnel_photos') IS NOT NULL AND to_regclass('public.personnel_organigramme') IS NOT NULL")))


def exiger(db):
    if not installe(db):
        raise HTTPException(503, 'Installer la migration 137 avant les candidatures, l’organigramme et les photos.')


def reduire(brut):
    """Photo recadrée au carré et réécrite : ni taille d'origine, ni position GPS, ni appareil conservés."""
    if not brut or len(brut) > MAX_PHOTO:
        raise HTTPException(413, 'Choisissez une photo de 10 Mo au maximum.')
    try:
        with Image.open(BytesIO(brut)) as image:
            if image.format not in {'JPEG', 'MPO', 'PNG'}:
                raise HTTPException(400, 'Choisissez une photo JPEG ou PNG.')
            if image.width * image.height > (16_000_000 if image.format == 'PNG' else 60_000_000):
                raise HTTPException(400, 'Cette photo a trop de pixels. Réduisez-la avant de l’ajouter.')
            if min(image.size) < 40:
                raise HTTPException(400, 'Cette photo est trop petite.')
            image.draft('RGB', (COTE * 2, COTE * 2))  # décode un JPEG directement en taille réduite
            image = ImageOps.exif_transpose(image)
            if image.mode in {'RGBA', 'LA', 'P', 'PA'}:
                fond = Image.new('RGBA', image.size, 'white')
                image = Image.alpha_composite(fond, image.convert('RGBA'))
            image = ImageOps.fit(image.convert('RGB'), (COTE, COTE), centering=(0.5, 0.4))
            sortie = BytesIO()
            Image.frombytes('RGB', image.size, image.tobytes()).save(sortie, 'JPEG', quality=80)
            return sortie.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(400, 'Photo illisible. Choisissez une photo JPEG ou PNG.') from None


def photos(db, sid, ids):
    """Photos en data URL par salarié ; {} si la migration 137 est absente."""
    if not ids or not installe(db):
        return {}
    rows = db.execute(text('SELECT employe_id,image FROM personnel_photos WHERE societe_id=:s AND employe_id=ANY(:i)'), {'s': sid, 'i': list(ids)}).all()
    return {e: 'data:image/jpeg;base64,' + base64.b64encode(bytes(i)).decode('ascii') for e, i in rows}


def verifier_photo(db, user, eid):
    w.autoriser(db, user, 'proposer'); exiger(db)
    d = w.dossier(db, user['societe_id'], eid, bloquer=True)
    if d['statut'] == 'SORTI' or d['date_sortie_approuvee'] and d['date_sortie_approuvee'] <= date.today():
        raise HTTPException(409, 'Ce salarié est sorti : sa photo ne peut plus être changée, seulement supprimée.')
    return d


@w.transaction
def deposer_photo(db, user, eid, brut):
    d = verifier_photo(db, user, eid); image = reduire(brut)
    db.execute(text('INSERT INTO personnel_photos(employe_id,societe_id,image,modifie_par) VALUES(:e,:s,:i,:u) ON CONFLICT(employe_id,societe_id) '
        'DO UPDATE SET image=excluded.image,modifie_par=excluded.modifie_par,modifie_at=clock_timestamp()'), {'e': eid, 's': user['societe_id'], 'i': image, 'u': user['id']})
    w.evenement(db, user, d, 'PHOTO_MODIFIEE', 'Photo du salarié ajoutée ou remplacée')
    return {'photo': 'data:image/jpeg;base64,' + base64.b64encode(image).decode('ascii')}


@w.transaction
def supprimer_photo(db, user, eid):
    w.autoriser(db, user, 'proposer'); exiger(db)
    d = w.dossier(db, user['societe_id'], eid, bloquer=True)
    if db.execute(text('DELETE FROM personnel_photos WHERE employe_id=:e AND societe_id=:s'), {'e': eid, 's': user['societe_id']}).rowcount:
        w.evenement(db, user, d, 'PHOTO_SUPPRIMEE', 'Photo du salarié supprimée')
    return {'photo': None}


def presents(db, sid):
    """Salariés en poste aujourd'hui, avec leur responsable enregistré."""
    f = w.fiches_installees(db)
    rows = db.execute(text('SELECT d.employe_id,d.matricule_cle AS matricule,e.nom,e.poste,o.responsable_id,' + ('f.service' if f else 'NULL') + ' AS service,r.nom AS responsable_nom '
        'FROM personnel_dossiers d JOIN employes e ON e.id=d.employe_id AND e.societe_id=d.societe_id '
        'LEFT JOIN personnel_organigramme o ON o.employe_id=d.employe_id AND o.societe_id=d.societe_id LEFT JOIN employes r ON r.id=o.responsable_id AND r.societe_id=o.societe_id '
        + ('LEFT JOIN personnel_fiches f ON f.employe_id=d.employe_id AND f.societe_id=d.societe_id ' if f else '') +
        "WHERE d.societe_id=:s AND d.statut IN ('ACTIF','SUSPENDU') AND (d.date_sortie_approuvee IS NULL OR d.date_sortie_approuvee>:j) ORDER BY e.nom,d.employe_id"),
        {'s': sid, 'j': date.today()}).mappings().all()
    return [dict(r) for r in rows]


def lire(db, user):
    w.autoriser(db, user); exiger(db)
    sid = user['societe_id']; lignes = presents(db, sid); ids = {x['employe_id'] for x in lignes}; images = photos(db, sid, ids)
    for x in lignes:
        x['photo'] = images.get(x['employe_id'])
        # Un responsable parti n'est pas remplacé d'office : le salarié remonte et l'écran le signale.
        x['responsable_parti'] = x['responsable_nom'] if x['responsable_id'] and x['responsable_id'] not in ids else None
        if x['responsable_parti']:
            x['responsable_id'] = None
        x.pop('responsable_nom')
    return {'societe': db.scalar(text('SELECT raison_sociale FROM societes WHERE id=:s'), {'s': sid}), 'salaries': lignes}


@w.transaction
def rattacher(db, user, data):
    w.autoriser(db, user, 'proposer'); exiger(db)  # verrou par société : pas de boucle créée par deux saisies simultanées
    sid = user['societe_id']; d = w.dossier(db, sid, data.employe_id, bloquer=True)
    tous = {x['employe_id']: x for x in presents(db, sid)}
    if data.employe_id not in tous or data.responsable_id is not None and data.responsable_id not in tous:
        raise HTTPException(409, 'Choisissez deux salariés en poste.')
    if data.responsable_id is None:
        db.execute(text('DELETE FROM personnel_organigramme WHERE employe_id=:e AND societe_id=:s'), {'e': data.employe_id, 's': sid})
        motif = 'Aucun responsable'
    else:
        liens = dict(db.execute(text('SELECT employe_id,responsable_id FROM personnel_organigramme WHERE societe_id=:s'), {'s': sid}).all())
        x, vus = data.responsable_id, set()
        while x is not None and x not in vus:
            if x == data.employe_id:
                raise HTTPException(409, f"Impossible : {tous[data.responsable_id]['nom']} dépend déjà de {tous[data.employe_id]['nom']}.")
            vus.add(x); x = liens.get(x)
        db.execute(text('INSERT INTO personnel_organigramme(employe_id,societe_id,responsable_id,modifie_par) VALUES(:e,:s,:r,:u) ON CONFLICT(employe_id,societe_id) '
            'DO UPDATE SET responsable_id=excluded.responsable_id,modifie_par=excluded.modifie_par,modifie_at=clock_timestamp()'),
            {'e': data.employe_id, 's': sid, 'r': data.responsable_id, 'u': user['id']})
        motif = 'Responsable : ' + tous[data.responsable_id]['nom']
    w.evenement(db, user, d, 'RESPONSABLE_MODIFIE', motif)
    return {'employe_id': data.employe_id, 'responsable_id': data.responsable_id}
