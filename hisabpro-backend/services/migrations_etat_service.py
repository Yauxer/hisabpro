"""Lot 1003 : migrations pas encore installées sur la base, d'après le registre de ops/migrations_hisabpro.py.

Lecture seule. Sert à vérifier de l'extérieur qu'une mise en ligne est complète : au démarrage de l'hébergement,
l'échec d'une migration n'arrête pas l'application et ne se voyait que dans les journaux.
"""
from pathlib import Path
import re

from sqlalchemy import text

BACK = Path(__file__).resolve().parents[1]
MOTIF = re.compile(r'^(\d{3})[a-z]?_.+\.sql$')
REPARATIONS = {'065', '067', '070'}     # sur demande nominative seulement, comme dans l'outil


def en_attente(engine):
    """Numéros des fichiers plus récents que la dernière migration enregistrée ; None si le registre est absent, vide ou illisible."""
    try:
        with engine.connect() as db:
            if not db.scalar(text("SELECT to_regclass('public.hisabpro_migrations') IS NOT NULL")):
                return None
            faites = {f for f in db.scalars(text('SELECT fichier FROM public.hisabpro_migrations')) if MOTIF.match(f)}
    except Exception:
        return None
    faites.discard('128_registre_migrations.sql')       # créé par l'outil lui-même : ne prouve pas les précédentes
    if not faites:
        return None
    derniere = max(f[:3] for f in faites)
    return sorted({p.name[:3] for p in BACK.iterdir() if MOTIF.match(p.name) and p.name[:3] > derniere} - REPARATIONS)
