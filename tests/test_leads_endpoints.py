import html
import json
import httpx

from app.config import Settings, get_settings
from app.db.database import init_db
from app.main import create_app


def test_get_home_form_has_pen_default_and_states(client):
    resp = client.get("/")
    assert resp.status_code == 200
    body = html.unescape(resp.text)
    assert "https://cdn.tailwindcss.com" in body
    assert 'value="PEN"' in body
    assert 'value="USD"' in body
    assert "< S/ 1,500" in body
    assert "S/ 1,500 - S/ 5,000" in body
    assert "Enviar solicitud" in body
    assert 'id="state-success"' in body
    assert 'id="state-error"' in body
    assert 'id="submit-btn"' in body


def test_post_lead_pen_and_usd_and_validation(client):
    valid_pen = {
        "nombre": "Diego Paredes",
        "empresa": "Grupo Andino",
        "tipo_proyecto": "software",
        "moneda": "PEN",
        "rango_presupuesto": "> S/ 15,000",
        "plazo": "1-2 meses",
        "descripcion": "Necesitamos un sistema web completo para controlar inventario, cotizaciones y ventas en tres sucursales.",
        "contacto": "+51 987 654 321",
    }
    resp_pen = client.post("/", data=valid_pen)
    assert resp_pen.status_code == 201
    assert "Diego Paredes" in resp_pen.text
    assert "100" in resp_pen.text

    valid_usd = {
        "nombre": "Sofia Navarro",
        "empresa": "Navarro Studio",
        "tipo_proyecto": "landing",
        "moneda": "USD",
        "rango_presupuesto": "$400 - $1,350 USD",
        "plazo": "Urgente (< 2 semanas)",
        "descripcion": "Landing page para lanzamiento.",
        "contacto": "sofia@navarro.io",
    }
    resp_usd = client.post(
        "/", data=valid_usd, headers={"X-Requested-With": "fetch"}
    )
    assert resp_usd.status_code == 201
    payload = resp_usd.json()
    assert payload["lead"]["moneda"] == "USD"
    assert payload["lead"]["puntaje"] == 60
    assert payload["lead"]["nivel_prioridad"] == "media"

    invalid_resp = client.post(
        "/",
        data={
            "nombre": "",
            "empresa": "X",
            "tipo_proyecto": "landing",
            "moneda": "PEN",
            "rango_presupuesto": "< S/ 1,500",
            "plazo": "1-2 meses",
            "descripcion": "",
            "contacto": "",
        },
    )
    assert invalid_resp.status_code == 422


def test_admin_inbox_filter_status_draft_and_brief_export(client):
    create_resp = client.post(
        "/",
        data={
            "nombre": "Mario Ruiz",
            "empresa": "Logistica Sur",
            "tipo_proyecto": "software",
            "moneda": "USD",
            "rango_presupuesto": "> $4,000 USD",
            "plazo": "1-2 meses",
            "descripcion": "Plataforma de tracking logistico con panel para clientes, alertas por estado y reportes exportables.",
            "contacto": "mario@logisticasur.com",
        },
        headers={"X-Requested-With": "fetch"},
    )
    assert create_resp.status_code == 201
    lead_id = create_resp.json()["lead"]["id"]

    inbox = client.get("/admin/leads")
    assert inbox.status_code == 200
    assert "Mario Ruiz" in inbox.text

    status_resp = client.post(
        f"/admin/leads/{lead_id}/status",
        data={"estado": "Calificado"},
        headers={"X-Requested-With": "fetch"},
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["lead"]["estado"] == "Calificado"

    filtered_calificado = client.get("/admin/leads?estado=Calificado")
    assert filtered_calificado.status_code == 200
    assert "Mario Ruiz" in filtered_calificado.text

    filtered_nuevo = client.get("/admin/leads?estado=Nuevo")
    assert filtered_nuevo.status_code == 200
    assert "Mario Ruiz" not in filtered_nuevo.text

    draft_resp = client.post(
        f"/admin/leads/{lead_id}/draft",
        headers={"X-Requested-With": "fetch"},
    )
    assert draft_resp.status_code == 200
    draft_data = draft_resp.json()
    assert draft_data["mode"] == "fallback"
    assert "USD" in draft_data["draft"]

    brief_resp = client.get(f"/admin/leads/{lead_id}/brief")
    assert brief_resp.status_code == 200
    assert "input_brief.md" in brief_resp.headers.get("content-disposition", "")
    assert "Mario Ruiz" in brief_resp.text
    assert "USD" in brief_resp.text
    assert "> $4,000 USD" in brief_resp.text


def test_optional_webhook_fires_when_configured_and_is_resilient(temp_db_path):
    captured_requests = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"ok": True})

    settings = Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="",
        LLM_MODEL="gemini-2.5-flash",
        DATABASE_URL=f"sqlite:///{temp_db_path.as_posix()}",
        WEBHOOK_ALERT_URL="https://hooks.example.test/lead-alert",
    )
    init_db(temp_db_path)
    app = create_app(
        settings_override=settings,
        webhook_transport=httpx.MockTransport(_handler),
    )
    app.dependency_overrides[get_settings] = lambda: settings

    from fastapi.testclient import TestClient

    with TestClient(app) as tc:
        resp = tc.post(
            "/",
            data={
                "nombre": "Valeria Cruz",
                "empresa": "Cruz Retail",
                "tipo_proyecto": "landing",
                "moneda": "PEN",
                "rango_presupuesto": "S/ 5,000 - S/ 15,000",
                "plazo": "1-2 meses",
                "descripcion": "Landing comercial de alta conversion para campana nacional con integracion a WhatsApp.",
                "contacto": "valeria@cruzretail.pe",
            },
            headers={"X-Requested-With": "fetch"},
        )
        assert resp.status_code == 201
        assert resp.json()["webhook_sent"] is True
        assert len(captured_requests) == 1
        assert captured_requests[0]["moneda"] == "PEN"
        assert captured_requests[0]["nombre"] == "Valeria Cruz"

    # Webhook failure (HTTP 500) must NOT break lead creation
    def _failing_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="Server error")

    app_fail = create_app(
        settings_override=settings,
        webhook_transport=httpx.MockTransport(_failing_handler),
    )
    app_fail.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app_fail) as tc_fail:
        resp_fail = tc_fail.post(
            "/",
            data={
                "nombre": "Renato Silva",
                "empresa": "Silva Tech",
                "tipo_proyecto": "software",
                "moneda": "USD",
                "rango_presupuesto": "> $4,000 USD",
                "plazo": "1-2 meses",
                "descripcion": "Sistema interno para gestion de ordenes y facturacion con dashboard ejecutivo.",
                "contacto": "renato@silvatech.com",
            },
            headers={"X-Requested-With": "fetch"},
        )
        assert resp_fail.status_code == 201
        assert resp_fail.json()["webhook_sent"] is False
