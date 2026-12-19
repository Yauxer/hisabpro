"""983 — onglet « Apparence des documents » : choix, aperçu PDF et enregistrement. UI Edge, API réelles, données fictives."""
from pathlib import Path
import os
import uuid

import httpx
import pytest
from sqlalchemy import text

from browser_support import chromium_executable
from test_e2e_administration_isole import connexion, observer
from test_e2e_facturation_isole import application  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]


def test_983_onglet_apparence_documents(application):
    with application["engine"].begin() as db:   # migration 133 rejouable
        db.execute(text((ROOT / "hisabpro-backend/133_apparence_documents.sql").read_text(encoding="utf-8")
                        .replace("BEGIN;", "").replace("COMMIT;", "")))
    suffix = uuid.uuid4().hex[:8]
    email, password = f"apparence-{suffix}@example.com", "ApparenceE2E983!"
    r = httpx.post(application["api_url"] + "/api/auth/register", json={"nom": "Administrateur apparence", "email": email,
                   "password": password, "raison_sociale": f"Apparence fictive {suffix}"})
    assert r.status_code == 200, r.text
    jeton = r.json()["access_token"]
    playwright = pytest.importorskip("playwright.sync_api")
    executable = chromium_executable()
    if not executable:
        pytest.skip("Chromium/Edge requis")
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable, headless=True)
        try:
            page = browser.new_page()
            page.set_default_timeout(20000)
            errors, server_errors = observer(page, application["api_url"])
            connexion(page, application["web_url"], email, password)
            page.goto(application["web_url"] + "/parametres", wait_until="domcontentloaded")
            page.get_by_role("button", name="Apparence des documents").click()
            carte = page.get_by_label("Apparence des documents")
            carte.get_by_role("radio", name="Bordeaux").click()
            carte.get_by_role("radio", name="Bandeau").click()
            carte.get_by_role("radio", name="Classique (Times)").click()
            with page.expect_response(lambda r: r.url.endswith("/apparence-documents/apercu")) as rep:
                carte.get_by_role("button", name="Aperçu PDF").click()
            assert rep.value.status == 200 and rep.value.headers["content-type"].startswith("application/pdf")
            carte.locator("iframe[title='Aperçu de la facture']").wait_for()
            if os.environ.get("HISABPRO_CAPTURES"):   # capture facultative pour contrôle visuel
                page.set_viewport_size({"width": 1366, "height": 1100})
                carte.screenshot(path=os.path.join(os.environ["HISABPRO_CAPTURES"], "apparence983.png"))
            with page.expect_response(lambda r: r.url.endswith("/api/societe/apparence-documents") and r.request.method == "PUT") as rep:
                carte.get_by_role("button", name="Enregistrer").click()
            assert rep.value.status == 200, rep.value.text()
            enregistre = httpx.get(application["api_url"] + "/api/societe/apparence-documents",
                                   headers={"Authorization": "Bearer " + jeton}).json()
            assert (enregistre["couleur"], enregistre["modele"], enregistre["police"]) == ("#8E1B3A", "bandeau", "times")
            page.reload(wait_until="domcontentloaded")
            page.get_by_role("button", name="Apparence des documents").click()
            carte = page.get_by_label("Apparence des documents")
            playwright.expect(carte.get_by_role("radio", name="Bandeau")).to_have_attribute("aria-checked", "true")
            playwright.expect(carte.get_by_role("radio", name="Bordeaux")).to_have_attribute("aria-checked", "true")
            assert not errors, errors
            assert not server_errors, server_errors
        except Exception:
            print("Page fictive :", page.url, page.locator("body").inner_text()[:4000])
            print("Log API isolée :", application["api_log"].read_text(encoding="utf-8", errors="replace")[-5000:])
            raise
        finally:
            browser.close()
