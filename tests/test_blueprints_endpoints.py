import io
import json
from pathlib import Path
import zipfile
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.db.database import init_db
from app.main import create_app


@pytest.fixture()
def bp_client(tmp_path: Path):
    db_path = tmp_path / "test_bp_web.db"
    output_dir = tmp_path / "output"
    settings = Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="",
        LLM_MODEL="gemini-2.5-flash",
        DATABASE_URL=f"sqlite:///{db_path.as_posix()}",
        OUTPUT_DIR=output_dir.as_posix(),
        WEBHOOK_ALERT_URL="",
        APP_ENV="test",
    )
    init_db(db_path)
    app = create_app(settings_override=settings)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as tc:
        yield tc, output_dir


def test_navigation_links_and_new_blueprint_page(bp_client):
    tc, _ = bp_client
    home = tc.get("/")
    assert home.status_code == 200
    assert "/admin/blueprints/nuevo" in home.text

    new_page = tc.get("/admin/blueprints/nuevo")
    assert new_page.status_code == 200
    assert "Brief-to-Blueprint" in new_page.text


def test_create_blueprint_from_lead_pen_and_usd(bp_client):
    tc, output_dir = bp_client

    lead_resp = tc.post(
        "/",
        data={
            "nombre": "Andrea Lima",
            "empresa": "Andes Logistics",
            "tipo_proyecto": "software",
            "moneda": "USD",
            "rango_presupuesto": "$1,350 - $4,000 USD",
            "plazo": "1-2 meses",
            "descripcion": "Plataforma logistica con seguimiento de envios, alertas por correo y panel de clientes.",
            "contacto": "andrea@andeslogistics.com",
        },
        headers={"X-Requested-With": "fetch"},
    )
    assert lead_resp.status_code == 201
    lead_id = lead_resp.json()["lead"]["id"]

    inbox = tc.get("/admin/leads")
    assert inbox.status_code == 200
    assert "Generar Blueprint" in inbox.text

    gen_resp = tc.post(
        f"/admin/leads/{lead_id}/blueprint",
        headers={"X-Requested-With": "fetch"},
    )
    assert gen_resp.status_code == 201
    data = gen_resp.json()
    slug = data["slug"]
    assert data["mode"] == "fallback"
    assert (output_dir / slug / "01_alcance_mvp.md").exists()

    viewer = tc.get(f"/admin/blueprints/{slug}")
    assert viewer.status_code == 200
    assert "Fallback controlado" in viewer.text
    assert "USD" in viewer.text
    assert "01_alcance_mvp.md" in viewer.text
    assert "02_sitemap_y_flujos.md" in viewer.text
    assert "03_design_tokens.json" in viewer.text
    assert "04_engram_seed.md" in viewer.text


def test_upload_paste_validation_tokens_and_zip_download(bp_client):
    tc, _ = bp_client

    # Empty submission rejected with 422
    empty_resp = tc.post(
        "/admin/blueprints/nuevo",
        data={"texto_brief": "   ", "nombre_cliente": "Vacio"},
        headers={"X-Requested-With": "fetch"},
    )
    assert empty_resp.status_code == 422

    # Invalid extension rejected with 422
    bad_ext = tc.post(
        "/admin/blueprints/nuevo",
        data={"nombre_cliente": "MalArchivo"},
        files={"archivo": ("script.exe", b"mz", "application/octet-stream")},
        headers={"X-Requested-With": "fetch"},
    )
    assert bad_ext.status_code == 422

    # Valid .md file upload succeeds
    ok_upload = tc.post(
        "/admin/blueprints/nuevo",
        data={"nombre_cliente": "Estudio Sol"},
        files={
            "archivo": (
                "resumen_reunion.md",
                b"# Estudio Sol\nLanding page + reservas en linea para consultorio.",
                "text/markdown",
            )
        },
        headers={"X-Requested-With": "fetch"},
    )
    assert ok_upload.status_code == 201
    slug = ok_upload.json()["slug"]
    assert slug == "estudio-sol"

    # Invalid JSON token edit rejected with 422
    bad_tokens = tc.post(
        f"/admin/blueprints/{slug}/tokens",
        data={"tokens_json": "{no-json"},
        headers={"X-Requested-With": "fetch"},
    )
    assert bad_tokens.status_code == 422

    # Valid JSON token edit succeeds
    good_tokens = tc.post(
        f"/admin/blueprints/{slug}/tokens",
        data={
            "tokens_json": json.dumps(
                {"colors": {"primary": "#1d4ed8"}, "spacing": {"unit": "8px"}}
            )
        },
        headers={"X-Requested-With": "fetch"},
    )
    assert good_tokens.status_code == 200
    assert good_tokens.json()["tokens"]["colors"]["primary"] == "#1d4ed8"

    # Download ZIP returns valid zip with 4 files
    zip_resp = tc.get(f"/admin/blueprints/{slug}/download")
    assert zip_resp.status_code == 200
    assert "application/zip" in zip_resp.headers["content-type"]
    with zipfile.ZipFile(io.BytesIO(zip_resp.content), "r") as zf:
        assert set(zf.namelist()) == {
            "01_alcance_mvp.md",
            "02_sitemap_y_flujos.md",
            "03_design_tokens.json",
            "04_engram_seed.md",
        }
        updated_tokens = json.loads(zf.read("03_design_tokens.json").decode("utf-8"))
        assert updated_tokens["colors"]["primary"] == "#1d4ed8"


def test_path_traversal_routes_rejected(bp_client):
    tc, _ = bp_client
    for bad_slug in ("..%2F..%2Fetc", "invalid_slug!", "foo..bar"):
        r1 = tc.get(f"/admin/blueprints/{bad_slug}")
        r2 = tc.get(f"/admin/blueprints/{bad_slug}/download")
        r3 = tc.post(
            f"/admin/blueprints/{bad_slug}/tokens",
            data={"tokens_json": '{"a": 1}'},
            headers={"X-Requested-With": "fetch"},
        )
        assert r1.status_code in (400, 404, 422)
        assert r2.status_code in (400, 404, 422)
        assert r3.status_code in (400, 404, 422)
