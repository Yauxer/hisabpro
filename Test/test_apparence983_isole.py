"""983 — apparence des documents commerciaux : couleur, modèle, police. PostgreSQL nonce, données fictives."""
from datetime import date
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from sqlalchemy import text
from test_e2e_facturation_isole import application  # noqa: F401
from test_ras_lecture_conservation import client
from test_e2e_ras_capture_isole import ok

ROOT = Path(__file__).resolve().parents[1]
JOUR = date.today().isoformat()


def contenu(pdf: bytes) -> str:
    r = PdfReader(BytesIO(pdf))
    return "".join(p.get_contents().get_data().decode("latin-1") for p in r.pages)


def facture_pdf(api, fid):
    r = api.get(f"/api/factures/{fid}/pdf")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf"), r.text
    return r.content


def test_983_apparence_enregistree_appliquee_et_repli(application):
    api, _, _ = client(application)
    try:
        # La migration 133 est rejouable sur la base de test.
        with application["engine"].begin() as db:
            db.execute(text((ROOT / "hisabpro-backend/133_apparence_documents.sql").read_text(encoding="utf-8")
                            .replace("BEGIN;", "").replace("COMMIT;", "")))
        t = ok(api.post("/api/tiers", json={"nom": "Client apparence983", "type": "client"}), 201)
        f = ok(api.post("/api/factures", json={"type": "vente", "tiers": t["nom"], "tiers_id": t["id"], "date": JOUR, "ras_taux": 0,
               "lignes": [{"description": "Prestation fictive983", "quantite": 1, "prix_unitaire": 1000, "tva": 20}]}), 201)
        ok(api.post(f"/api/factures/{f['id']}/valider"))

        a = ok(api.get("/api/societe/apparence-documents"))
        assert (a["couleur"], a["modele"], a["police"], a["disponible"]) == (None, "classique", "helvetica", True)
        defaut = facture_pdf(api, f["id"])
        assert b"/Times-Roman" not in defaut

        for mauvais in ({"couleur": "rouge"}, {"modele": "fantaisie"}, {"police": "comic"}):
            r = api.put("/api/societe/apparence-documents", json={"modele": "classique", "police": "helvetica", **mauvais})
            assert r.status_code == 422, r.text
        a = ok(api.put("/api/societe/apparence-documents", json={"couleur": "#8e1b3a", "modele": "bandeau", "police": "times"}))
        assert (a["couleur"], a["modele"], a["police"]) == ("#8E1B3A", "bandeau", "times")
        assert ok(api.get("/api/societe/apparence-documents"))["couleur"] == "#8E1B3A"

        pdf = facture_pdf(api, f["id"])
        assert b"/Times-Roman" in pdf and b"/Times-Bold" in pdf
        flux = contenu(pdf)
        assert ".556863 .105882 .227451" in flux, "couleur bordeaux absente du PDF"
        assert "Prestation fictive983" in "".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)  # contenu inchangé

        # Aperçu : n'enregistre rien.
        r = api.post("/api/societe/apparence-documents/apercu", json={"couleur": "#2E7D32", "modele": "sobre", "police": "helvetica"})
        assert r.status_code == 200 and r.content.startswith(b"%PDF") and ".180392 .490196 .196078" in contenu(r.content)
        assert ok(api.get("/api/societe/apparence-documents"))["modele"] == "bandeau"

        # Retour aux couleurs d'origine.
        ok(api.put("/api/societe/apparence-documents", json={"couleur": None, "modele": "classique", "police": "helvetica"}))
        assert b"/Times-Roman" not in facture_pdf(api, f["id"])

        # Base sans la migration 133 : les PDF restent disponibles avec le rendu d'origine, l'enregistrement est refusé.
        with application["engine"].begin() as db:
            db.execute(text("DROP TABLE societe_apparence_documents"))
        assert ok(api.get("/api/societe/apparence-documents"))["disponible"] is False
        assert facture_pdf(api, f["id"]).startswith(b"%PDF")
        r = api.put("/api/societe/apparence-documents", json={"couleur": "#2E7D32", "modele": "sobre", "police": "times"})
        assert r.status_code == 503 and "migration 133" in r.json()["detail"], r.text
    finally:
        api.close()
