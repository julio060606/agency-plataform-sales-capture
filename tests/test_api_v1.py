import io
import json
from pathlib import Path
import zipfile
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings, get_settings
from app.db.database import (
    create_db_engine,
    get_session,
    init_db,
    normalize_database_url,
)
from app.main import create_app


def test_normalize_database_url_for_neon_preserves_query_params():
    neon_postgres = (
        "postgres://user:secret@ep-frosty-hall.us-east-2.aws.neon.tech/neondb"
        "?sslmode=require&channel_binding=require"
    )
    neon_postgresql = (
        "postgresql://user:secret@ep-frosty-hall.us-east-2.aws.neon.tech/neondb"
        "?sslmode=require&channel_binding=require"
    )
    expected = (
        "postgresql+psycopg://user:secret@ep-frosty-hall.us-east-2.aws.neon.tech/neondb"
        "?sslmode=require&channel_binding=require"
    )

    assert normalize_database_url(neon_postgres) == expected
    assert normalize_database_url(neon_postgresql) == expected
    assert normalize_database_url(expected) == expected
    assert normalize_database_url("sqlite:///./data/agency.db") == "sqlite:///./data/agency.db"


def test_sqlite_foreign_keys_pragma_and_postgres_engine_config():
    pg_url = "postgresql://user:pass@localhost:5432/testdb?sslmode=require"
    pg_engine = create_db_engine(pg_url)
    assert pg_engine.dialect.name == "postgresql"
    assert pg_engine.dialect.driver == "psycopg"
    assert pg_engine.pool._pre_ping is True
    assert pg_engine.pool._recycle == 300
    pg_engine.dispose()


def test_sqlite_pragma_foreign_keys_enabled_in_session(temp_db_path: Path):
    init_db(temp_db_path)
    with get_session(temp_db_path) as session:
        fk_status = session.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_status == 1


@pytest.fixture()
def api_client(tmp_path: Path):
    db_path = tmp_path / "api_v1_test.db"
    output_dir = tmp_path / "output"
    settings = Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="",
        LLM_MODEL="gemini-2.5-flash",
        DATABASE_URL=f"sqlite:///{db_path.as_posix()}",
        OUTPUT_DIR=output_dir.as_posix(),
        WEBHOOK_ALERT_URL="",
        CORS_ORIGINS="http://localhost:5173",
        APP_ENV="test",
    )
    init_db(db_path)
    app = create_app(settings_override=settings)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as tc:
        yield tc, output_dir


def test_health_and_cors_headers(api_client):
    tc, _ = api_client
    resp = tc.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "connected"}
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_leads_crud_status_history_draft_brief_and_webhook(tmp_path: Path):
    captured_webhooks = []

    def _webhook_handler(request: httpx.Request) -> httpx.Response:
        captured_webhooks.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"ok": True})

    db_path = tmp_path / "leads_v1.db"
    settings = Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="",
        LLM_MODEL="gemini-2.5-flash",
        DATABASE_URL=f"sqlite:///{db_path.as_posix()}",
        OUTPUT_DIR=(tmp_path / "output").as_posix(),
        WEBHOOK_ALERT_URL="https://hooks.example.test/v1-lead",
        CORS_ORIGINS="http://localhost:5173",
        APP_ENV="test",
    )
    init_db(db_path)
    app = create_app(
        settings_override=settings,
        webhook_transport=httpx.MockTransport(_webhook_handler),
    )
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as tc:
        # Create PEN lead
        create_resp = tc.post(
            "/api/v1/leads",
            json={
                "nombre": "Camila Soto",
                "empresa": "Andes Salud",
                "tipo_proyecto": "software",
                "moneda": "PEN",
                "rango_presupuesto": "> S/ 15,000",
                "plazo": "1-2 meses",
                "descripcion": "Plataforma web para gestion de citas medicas, historias clinicas y facturacion integrada.",
                "contacto": "camila@andessalud.pe",
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()
        lead_id = created["lead"]["id"]
        assert created["lead"]["puntaje"] == 100
        assert created["lead"]["nivel_prioridad"] == "alta"
        assert created["webhook_sent"] is True
        assert len(captured_webhooks) == 1

        # Create USD lead
        usd_resp = tc.post(
            "/api/v1/leads",
            json={
                "nombre": "Mark Reed",
                "empresa": "Reed Co",
                "tipo_proyecto": "landing",
                "moneda": "USD",
                "rango_presupuesto": "$400 - $1,350 USD",
                "plazo": "Urgente (< 2 semanas)",
                "descripcion": "Landing comercial en ingles.",
                "contacto": "mark@reed.co",
            },
        )
        assert usd_resp.status_code == 201
        assert usd_resp.json()["lead"]["moneda"] == "USD"
        assert usd_resp.json()["lead"]["puntaje"] == 60

        # PATCH status requires non-empty justificacion
        empty_just_resp = tc.patch(
            f"/api/v1/leads/{lead_id}/status",
            json={"estado": "Calificado", "justificacion": "   "},
        )
        assert empty_just_resp.status_code == 422

        # Valid status changes create history rows
        st1 = tc.patch(
            f"/api/v1/leads/{lead_id}/status",
            json={
                "estado": "Calificado",
                "justificacion": "Presupuesto confirmado en llamada inicial.",
            },
        )
        assert st1.status_code == 200
        assert st1.json()["lead"]["estado"] == "Calificado"
        assert st1.json()["history_entry"]["estado_anterior"] == "Nuevo"
        assert st1.json()["history_entry"]["estado_nuevo"] == "Calificado"

        st2 = tc.patch(
            f"/api/v1/leads/{lead_id}/status",
            json={
                "estado": "Propuesta",
                "justificacion": "Propuesta economica enviada por correo.",
            },
        )
        assert st2.status_code == 200

        # List with filter includes last_status_change and status_history_count
        list_resp = tc.get("/api/v1/leads?estado=Propuesta")
        assert list_resp.status_code == 200
        items = list_resp.json()["items"]
        assert len(items) == 1
        assert items[0]["id"] == lead_id
        assert items[0]["status_history_count"] == 2
        assert items[0]["last_status_change"]["estado_nuevo"] == "Propuesta"

        # Detail includes ordered status_history
        detail_resp = tc.get(f"/api/v1/leads/{lead_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()
        assert len(detail["status_history"]) == 2
        assert detail["status_history"][0]["estado_nuevo"] == "Propuesta"
        assert detail["status_history"][1]["estado_nuevo"] == "Calificado"

        # Draft fallback + brief export
        draft_resp = tc.post(f"/api/v1/leads/{lead_id}/draft")
        assert draft_resp.status_code == 200
        assert draft_resp.json()["mode"] == "fallback"
        assert "PEN" in draft_resp.json()["draft"]

        brief_resp = tc.get(f"/api/v1/leads/{lead_id}/brief")
        assert brief_resp.status_code == 200
        assert "input_brief.md" in brief_resp.headers.get("content-disposition", "")
        assert "Camila Soto" in brief_resp.text
        assert "PEN" in brief_resp.text


def test_blueprints_api_v1_endpoints_tokens_zip_and_path_traversal(api_client):
    tc, output_dir = api_client

    # Create a lead first
    lead_resp = tc.post(
        "/api/v1/leads",
        json={
            "nombre": "Luis Alva",
            "empresa": "Alva Retail",
            "tipo_proyecto": "software",
            "moneda": "USD",
            "rango_presupuesto": "$1,350 - $4,000 USD",
            "plazo": "1-2 meses",
            "descripcion": "Ecommerce B2B con catalogo por niveles de precio y pagos en dolares.",
            "contacto": "luis@alvaretail.com",
        },
    )
    assert lead_resp.status_code == 201
    lead_id = lead_resp.json()["lead"]["id"]

    # Generate blueprint from lead
    from_lead = tc.post(f"/api/v1/blueprints/from-lead/{lead_id}")
    assert from_lead.status_code == 201
    bp1 = from_lead.json()
    slug1 = bp1["run"]["slug_cliente"]
    assert slug1 == "alva-retail"
    assert bp1["mode"] == "fallback"
    assert bp1["reason"]
    assert set(bp1["files"].keys()) == {
        "01_alcance_mvp.md",
        "02_sitemap_y_flujos.md",
        "03_design_tokens.json",
        "04_engram_seed.md",
    }

    # Manual upload (.md) & paste with same client name produces slug-2
    manual_err = tc.post("/api/v1/blueprints/manual", data={"texto_brief": "   "})
    assert manual_err.status_code == 422

    manual_ok = tc.post(
        "/api/v1/blueprints/manual",
        data={"nombre_cliente": "Alva Retail"},
        files={
            "archivo": (
                "notas.md",
                b"# Alva Retail\nRequerimientos fase 2 con integracion ERP.",
                "text/markdown",
            )
        },
    )
    assert manual_ok.status_code == 201
    slug2 = manual_ok.json()["run"]["slug_cliente"]
    assert slug2 == "alva-retail-2"

    # List blueprints
    list_bp = tc.get("/api/v1/blueprints")
    assert list_bp.status_code == 200
    assert list_bp.json()["total"] == 2

    # Get blueprint detail
    detail_bp = tc.get(f"/api/v1/blueprints/{slug1}")
    assert detail_bp.status_code == 200
    assert detail_bp.json()["slug"] == slug1

    # PUT tokens: invalid JSON -> 422 without modifying file
    tokens_file = output_dir / slug1 / "03_design_tokens.json"
    before = tokens_file.read_text(encoding="utf-8")
    bad_put = tc.put(
        f"/api/v1/blueprints/{slug1}/tokens",
        json={"tokens_json": "{broken-json"},
    )
    assert bad_put.status_code == 422
    assert tokens_file.read_text(encoding="utf-8") == before

    # Valid PUT tokens updates disk
    good_put = tc.put(
        f"/api/v1/blueprints/{slug1}/tokens",
        json={"tokens": {"colors": {"primary": "#0f766e"}, "spacing": {"md": "16px"}}},
    )
    assert good_put.status_code == 200
    assert json.loads(tokens_file.read_text(encoding="utf-8"))["colors"]["primary"] == "#0f766e"

    # Download ZIP
    zip_resp = tc.get(f"/api/v1/blueprints/{slug1}/download")
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_resp.content), "r") as zf:
        assert len(zf.namelist()) == 4

    # Anti path-traversal
    for bad_slug in ("..%2F..%2Fetc", "bad_slug!", "foo..bar"):
        assert tc.get(f"/api/v1/blueprints/{bad_slug}").status_code in (400, 404, 422)
        assert tc.get(f"/api/v1/blueprints/{bad_slug}/download").status_code in (400, 404, 422)
        assert (
            tc.put(
                f"/api/v1/blueprints/{bad_slug}/tokens",
                json={"tokens": {"a": 1}},
            ).status_code
            in (400, 404, 422)
        )
