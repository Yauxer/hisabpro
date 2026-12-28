"""Pointage, heures supplémentaires et réglages d'ancienneté du Personnel protégé (lot 988)."""
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session
from auth import get_current_user, requiert_personnel_ecriture
from database import get_db
from services import personnel_pointage_service as service
from services.personnel_acces_service import reponse_privee

router = APIRouter(prefix='/personnel/pointage', tags=['Pointage et heures supplémentaires'], dependencies=[Depends(reponse_privee)])


def mois(periode: date = Query(...)):
    if periode.day != 1:
        raise HTTPException(400, 'Période au premier du mois requise.')
    return periode


@router.get('')
def lister(periode: date = Depends(mois), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.lister(db, user, periode)


@router.post('', status_code=201)
def enregistrer(data: service.Feuille, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.enregistrer(db, user, data)


@router.post('/reglages', status_code=201)
def regler(data: service.Reglage, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.regler(db, user, data)


@router.post('/durees', status_code=201)
def regler_duree(data: service.Duree, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.regler_duree(db, user, data)


@router.get('/{employe_id}')
def lire(employe_id: int = Path(gt=0), periode: date = Depends(mois), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.lire(db, user, employe_id, periode)


@router.post('/{ident}/{action}')
def decider(ident: int, action: Literal['approuver', 'annuler'], data: service.Decision, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.decider(db, user, ident, {'approuver': 'APPROUVE', 'annuler': 'ANNULE'}[action], data)
