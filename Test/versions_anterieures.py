"""Approbation fictive datée d'avant la prise d'effet d'une version de règle de paie.

Une version ne peut être approuvée que pour une date future. Les scénarios de novembre 2026 ne peuvent donc
plus passer par l'API : l'approbation est inscrite telle qu'elle aurait été faite en octobre 2026.
Réservé aux bases isolées des tests.
"""
from sqlalchemy import text
from postgres_isole import verifier_cible_isolee


def approuver_en_octobre(app, table, version_id, decideur, verifiee=False):
    assert table in {'paie_rubrique_versions', 'paie_branche_sociale_versions'}
    c = app['cluster']; assert verifier_cible_isolee(c['url'], c['directory'], c['nonce'])
    with app['engine'].begin() as db:
        db.execute(text("SET LOCAL session_replication_role='replica'"))
        r = db.execute(text(f"UPDATE {table} SET statut='APPROUVEE',decision_par=:u,decision_at='2026-10-15 10:00',motif_decision='Décision FICTIVE',"
                            "reference_controle='CONTROLE-FICTIF',verification_reglementaire_confirmee=:v WHERE id=:i AND statut='PROPOSEE' AND date_debut>'2026-10-15'"),
                       {'u': decideur, 'v': verifiee, 'i': version_id})
        assert r.rowcount == 1
