"""1003 — migrations en attente visibles de l'extérieur. PostgreSQL nonce, aucune donnée d'entreprise."""
from pathlib import Path
import sys

import pytest
from sqlalchemy import create_engine, text

from postgres_isole import cluster_isole, verifier_cible_isolee
from services import migrations_etat_service as service

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'ops'))
import migrations_hisabpro as outil  # noqa: E402


def test_1003_memes_regles_que_l_outil():
    assert (service.BACK, service.MOTIF.pattern, service.REPARATIONS) == (outil.BACK, outil.MOTIF.pattern, outil.REPARATIONS)


def test_1003_etats(monkeypatch):
    noms = [p.name for p in outil.fichiers() if p.name != outil.REGISTRE]
    avant, derniere = noms[-2], noms[-1]
    with cluster_isole() as c:
        assert verifier_cible_isolee(c['url'], c['directory'], c['nonce']); e = create_engine(c['url'])
        noter = lambda nom: outil.enregistrer(e, outil.BACK / nom, 'constatee')
        try:
            assert service.en_attente(e) is None                                    # pas de registre : inconnu, jamais « à jour »
            outil.assurer_registre(e, outil.BACK); assert service.en_attente(e) is None
            noter(noms[0]); tout = service.en_attente(e)
            assert tout[-1] == derniere[:3] and not set(tout) & service.REPARATIONS and noms[0][:3] not in tout
            noter(avant); assert service.en_attente(e) == [derniere[:3]]
            # Vraie panne au démarrage : la dernière migration est refusée par cette base vide ; l'alerte reste.
            monkeypatch.setenv('URL1003', c['url'])
            with e.connect() as db: base = db.scalar(text('SELECT current_database()'))
            with pytest.raises(Exception, match='avant'):
                outil.main(['appliquer', '--url-env', 'URL1003', '--base-attendue', base, '--suivantes'])
            assert service.en_attente(e) == [derniere[:3]]
            noter(derniere); assert service.en_attente(e) == []
        finally: e.dispose()
    assert service.en_attente(create_engine('postgresql://x@127.0.0.1:1/x')) is None      # base coupée : pas d'erreur
