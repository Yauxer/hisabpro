"""Congés et absences du Personnel protégé (lot 987)."""
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from auth import get_current_user, requiert_personnel_ecriture
from database import get_db
from services import personnel_absences_service as service
from services.personnel_acces_service import reponse_privee

router = APIRouter(prefix='/personnel/absences', tags=['Congés et absences'], dependencies=[Depends(reponse_privee)])
CIBLES = {'approuver': 'APPROUVE', 'refuser': 'REFUSE', 'annuler': 'ANNULE'}


@router.get('')
def lister(employe_id: int | None = Query(None, gt=0), statut: Literal['DEMANDE', 'APPROUVE', 'REFUSE', 'ANNULE'] | None = None,
           decalage: int = Query(0, ge=0), limite: int = Query(25, ge=1, le=100), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.lister(db, user, employe_id, statut, decalage, limite)


@router.get('/soldes')
def soldes(au: date = Query(default_factory=date.today), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.soldes(db, user, au)


@router.post('', status_code=201)
def creer(data: service.Absence, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.creer(db, user, data)


@router.post('/soldes', status_code=201)
def depart(data: service.Depart, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.enregistrer_depart(db, user, data)


@router.post('/{ident}/{action}')
def decider(ident: int, action: Literal['approuver', 'refuser', 'annuler'], data: service.Decision,
            user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.decider(db, user, ident, CIBLES[action], data)
