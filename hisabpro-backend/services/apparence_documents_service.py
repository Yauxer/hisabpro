"""Lot 983 : apparence des documents commerciaux (couleur, modèle, police).

Sans réglage enregistré, ou si la migration 133 n'est pas encore installée, les
PDF gardent leur rendu d'origine : la lecture ne fait jamais échouer un document.
Seule l'apparence change ; le contenu légal du document est inchangé.
"""
import functools

from sqlalchemy import text

from pdf_generator import MODELES_DOCUMENTS, POLICES_DOCUMENTS, normaliser_apparence

DEFAUT = {"couleur": None, "modele": "classique", "police": "helvetica"}


def _droit(db, privileges: str) -> bool:
    """Table présente (migration 133) et accessible au rôle courant, sans lever d'erreur SQL."""
    return bool(db.execute(text("""
        SELECT CASE WHEN to_regclass('public.societe_apparence_documents') IS NULL THEN false
                    ELSE has_table_privilege('public.societe_apparence_documents', :p) END"""), {"p": privileges}).scalar())


def table_disponible(db) -> bool:
    """Enregistrement possible : migration 133 installée et droits d'écriture accordés."""
    return all(_droit(db, droit) for droit in ("SELECT", "INSERT", "UPDATE"))  # tous requis


def lire(db, societe_id: int) -> dict:
    if not _droit(db, "SELECT"):
        return dict(DEFAUT)
    r = db.execute(text("SELECT couleur, modele, police FROM societe_apparence_documents WHERE societe_id = :s"),
                   {"s": societe_id}).mappings().first()
    return {"couleur": r["couleur"], "modele": r["modele"], "police": r["police"]} if r else dict(DEFAUT)


def valider(couleur, modele, police) -> dict:
    """Refuse (ValueError) une valeur hors liste ; normalise la couleur en #RRGGBB majuscules."""
    c = (couleur or "").strip().upper() or None
    if c is not None and not (len(c) == 7 and c[0] == "#" and all(ch in "0123456789ABCDEF" for ch in c[1:])):
        raise ValueError("Couleur attendue au format #RRGGBB.")
    if modele not in MODELES_DOCUMENTS:
        raise ValueError(f"Modèle inconnu : choisissez parmi {', '.join(MODELES_DOCUMENTS)}.")
    if police not in POLICES_DOCUMENTS:
        raise ValueError(f"Police inconnue : choisissez parmi {', '.join(POLICES_DOCUMENTS)}.")
    return {"couleur": c, "modele": modele, "police": police}


def enregistrer(db, societe_id: int, utilisateur_id: int, apparence: dict) -> dict:
    db.execute(text("""
        INSERT INTO societe_apparence_documents (societe_id, couleur, modele, police, modifie_par, modifie_le)
        VALUES (:s, :c, :m, :p, :u, clock_timestamp())
        ON CONFLICT (societe_id) DO UPDATE SET couleur = EXCLUDED.couleur, modele = EXCLUDED.modele,
            police = EXCLUDED.police, modifie_par = EXCLUDED.modifie_par, modifie_le = EXCLUDED.modifie_le"""),
        {"s": societe_id, "c": apparence["couleur"], "m": apparence["modele"], "p": apparence["police"], "u": utilisateur_id})
    return apparence


def generer_document_societe(db, societe_id: int):
    """`generer_document` avec l'apparence choisie par la société."""
    from pdf_generator import generer_document
    return functools.partial(generer_document, apparence=normaliser_apparence(lire(db, societe_id)))
