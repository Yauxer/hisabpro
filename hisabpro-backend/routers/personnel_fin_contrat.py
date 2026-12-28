"""Indemnités de fin de contrat du Personnel protégé (lot 991)."""
from typing import Literal
from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session
from auth import get_current_user, requiert_personnel_ecriture
from database import get_db
from services import personnel_fin_contrat_service as service
from services.personnel_acces_service import reponse_privee

router = APIRouter(prefix='/personnel/fins-contrat', tags=['Fin de contrat'], dependencies=[Depends(reponse_privee)])


@router.get('/{employe_id}')
def lire(employe_id: int = Path(gt=0), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.lire(db, user, employe_id)


@router.post('', status_code=201)
def enregistrer(data: service.Enregistrement, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.enregistrer(db, user, data)


@router.post('/{employe_id}/calcul')
def simuler(data: service.Saisie, employe_id: int = Path(gt=0), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.simuler(db, user, employe_id, data)


@router.post('/{ident}/{action}')
def decider(ident: int, action: Literal['approuver', 'annuler'], data: service.Decision, user=Depends(requiert_personnel_ecriture), db: Session = Depends(get_db)):
    return service.decider(db, user, ident, {'approuver': 'APPROUVE', 'annuler': 'ANNULE'}[action], data)
