"""Candidatures, organigramme et photo du salarié (lot 989)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect
from auth import get_current_user, requiert_personnel_ecriture
from database import get_db
from services import personnel_candidatures_service as service, personnel_coffre_service as coffre, personnel_organigramme_service as organigramme
from services.personnel_acces_service import reponse_privee

router = APIRouter(prefix='/personnel', tags=['Candidatures et organigramme'], dependencies=[Depends(reponse_privee)])


async def corps(request, limite, message):
    """Fichier reçu en mémoire, sans copie en clair sur disque, arrêté dès la limite."""
    contenu = bytearray()
    try:
        async for morceau in request.stream():
            if len(contenu) + len(morceau) > limite:
                raise HTTPException(413, message)
            contenu.extend(morceau)
    except ClientDisconnect:
        raise HTTPException(400, 'Envoi interrompu ; rien n’a été enregistré.') from None
    return bytes(contenu)


@router.get('/organigramme')
def lire_organigramme(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return organigramme.lire(db, user)


@router.post('/organigramme')
def rattacher(data: organigramme.Lien, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return organigramme.rattacher(db, user, data)


@router.post('/{employe_id}/photo')
async def deposer_photo(employe_id: int, request: Request, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    await run_in_threadpool(organigramme.verifier_photo, db, user, employe_id)
    await run_in_threadpool(db.rollback)  # aucun verrou gardé pendant l'envoi du fichier
    brut = await corps(request, organigramme.MAX_PHOTO, 'Choisissez une photo de 10 Mo au maximum.')
    return await run_in_threadpool(organigramme.deposer_photo, db, user, employe_id, brut)


@router.post('/{employe_id}/photo/supprimer')
def supprimer_photo(employe_id: int, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return organigramme.supprimer_photo(db, user, employe_id)


@router.get('/candidatures')
def lister(statut: Literal['RECUE', 'ENTRETIEN', 'RETENUE', 'REFUSEE', 'EMBAUCHEE'] | None = None, recherche: str | None = Query(None, max_length=150),
           decalage: int = Query(0, ge=0), limite: int = Query(25, ge=1, le=100), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.lister(db, user, statut, recherche, decalage, limite)


@router.post('/candidatures', status_code=201)
def creer(data: service.Candidature, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.creer(db, user, data)


@router.get('/candidatures/{ident}')
def lire(ident: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.lire(db, user, ident)


@router.post('/candidatures/{ident}')
def modifier(ident: int, data: service.Modification, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.modifier(db, user, ident, data)


@router.post('/candidatures/{ident}/supprimer')
def supprimer(ident: int, data: service.Suppression, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.supprimer(db, user, ident, data)


@router.post('/candidatures/{ident}/embaucher', status_code=201)
def embaucher(ident: int, data: service.Embauche, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.embaucher(db, user, ident, data)


@router.post('/candidatures/{ident}/pieces', status_code=201)
async def deposer(ident: int, request: Request, categorie: service.CATEGORIES, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    await run_in_threadpool(service.collecte, db, user, ident)
    await run_in_threadpool(db.rollback)
    brut = await corps(request, coffre.MAX_PIECE, 'Le fichier dépasse la limite de 4 Mo.')
    return await run_in_threadpool(service.deposer, db, user, ident, categorie, brut)


@router.get('/candidatures/{ident}/pieces/{piece_id}')
def telecharger(ident: int, piece_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    brut, mime, categorie = service.telecharger(db, user, ident, piece_id)
    extension = {'application/pdf': 'pdf', 'image/png': 'png', 'image/jpeg': 'jpg'}[mime]
    return Response(brut, media_type=mime, headers={'Content-Disposition': f'attachment; filename="candidature-{ident}-{categorie}.{extension}"',
        'Cache-Control': 'no-store', 'Pragma': 'no-cache', 'X-Content-Type-Options': 'nosniff'})


@router.post('/candidatures/{ident}/pieces/{piece_id}/supprimer')
def supprimer_piece(ident: int, piece_id: int, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.supprimer_piece(db, user, ident, piece_id)
