from pathlib import Path
import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.config import Settings, get_settings, sqlite_path_from_url
from app.db.database import (
    create_lead,
    get_connection,
    get_lead_by_id,
    list_leads,
    update_lead_draft,
    update_lead_status,
)
from app.db.models import LeadCreate, LeadRead, LeadStatusUpdate, VALID_STATUSES
from app.services.brief_exporter import export_lead_brief
from app.services.lead_scoring import (
    BUDGET_RANGES,
    TIMELINE_OPTIONS,
    calculate_lead_score,
)
from app.services.llm_client import generate_lead_draft

router = APIRouter()
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _wants_json(request: Request) -> bool:
    if request.headers.get("x-requested-with", "").lower() == "fetch":
        return True
    accept = request.headers.get("accept", "").lower()
    return "application/json" in accept and "text/html" not in accept


async def send_lead_webhook(
    lead: LeadRead,
    webhook_url: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> bool:
    """Send optional webhook notification when WEBHOOK_ALERT_URL is configured."""
    target = webhook_url.strip()
    if not target:
        return False

    payload = {
        "event": "lead.created",
        "id": lead.id,
        "nombre": lead.nombre,
        "empresa": lead.empresa,
        "tipo_proyecto": lead.tipo_proyecto,
        "moneda": lead.moneda,
        "rango_presupuesto": lead.rango_presupuesto,
        "plazo": lead.plazo,
        "puntaje": lead.puntaje,
        "nivel_prioridad": lead.nivel_prioridad,
        "estado": lead.estado,
        "contacto": lead.contacto,
    }
    try:
        async with httpx.AsyncClient(timeout=5.0, transport=transport) as client:
            response = await client.post(target, json=payload)
            return 200 <= response.status_code < 300
    except Exception:
        return False


def _form_context(
    *,
    ui_state: str = "disponible",
    form_values: dict[str, str] | None = None,
    created_lead: LeadRead | None = None,
    error_message: str | None = None,
) -> dict:
    values = form_values or {
        "nombre": "",
        "empresa": "",
        "tipo_proyecto": "landing",
        "moneda": "PEN",
        "rango_presupuesto": BUDGET_RANGES["PEN"][0],
        "plazo": TIMELINE_OPTIONS[1],
        "descripcion": "",
        "contacto": "",
    }
    return {
        "ui_state": ui_state,
        "form_values": values,
        "budget_ranges": BUDGET_RANGES,
        "timeline_options": TIMELINE_OPTIONS,
        "created_lead": created_lead,
        "error_message": error_message,
    }


@router.get("/", response_class=HTMLResponse)
async def public_lead_form(request: Request):
    """Render public lead capture form with PEN default and 4 UI states."""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context=_form_context(),
    )


@router.post("/", response_class=HTMLResponse)
async def submit_public_lead(
    request: Request,
    nombre: str = Form(""),
    empresa: str = Form(""),
    tipo_proyecto: str = Form("landing"),
    moneda: str = Form("PEN"),
    rango_presupuesto: str = Form(""),
    plazo: str = Form(""),
    descripcion: str = Form(""),
    contacto: str = Form(""),
    settings: Settings = Depends(get_settings),
):
    """Validate, score, persist a new lead and optionally notify via webhook."""
    raw_values = {
        "nombre": nombre,
        "empresa": empresa,
        "tipo_proyecto": tipo_proyecto,
        "moneda": moneda or "PEN",
        "rango_presupuesto": rango_presupuesto,
        "plazo": plazo,
        "descripcion": descripcion,
        "contacto": contacto,
    }
    try:
        lead_in = LeadCreate(**raw_values)
        score_result = calculate_lead_score(
            tipo_proyecto=lead_in.tipo_proyecto,
            moneda=lead_in.moneda,
            rango_presupuesto=lead_in.rango_presupuesto,
            plazo=lead_in.plazo,
            descripcion=lead_in.descripcion,
        )
    except (ValidationError, ValueError) as exc:
        if isinstance(exc, ValidationError):
            first_err = exc.errors()[0]
            field = ".".join(str(p) for p in first_err.get("loc", []))
            message = f"Revisa el campo '{field}': {first_err.get('msg', 'valor inválido')}"
        else:
            message = str(exc)

        if _wants_json(request):
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                content={"status": "error", "detail": message},
            )
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context=_form_context(
                ui_state="error",
                form_values=raw_values,
                error_message=message,
            ),
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    with get_connection(db_path) as conn:
        created = create_lead(
            conn,
            lead_data=lead_in,
            puntaje=score_result.puntaje,
            nivel_prioridad=score_result.nivel_prioridad,
        )

    transport = getattr(request.app.state, "webhook_transport", None)
    webhook_sent = await send_lead_webhook(
        created, settings.WEBHOOK_ALERT_URL, transport=transport
    )

    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={
                "status": "ok",
                "lead": created.model_dump(),
                "webhook_sent": webhook_sent,
            },
        )

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context=_form_context(ui_state="exito", created_lead=created),
        status_code=status.HTTP_201_CREATED,
    )


@router.get("/admin/leads", response_class=HTMLResponse)
async def admin_leads_inbox(
    request: Request,
    estado: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
):
    """Render internal commercial inbox with optional status filter."""
    selected_estado = estado.strip() if estado else None
    if selected_estado == "Todos" or selected_estado == "":
        selected_estado = None
    if selected_estado is not None and selected_estado not in VALID_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Estado de filtro inválido: {selected_estado}",
        )

    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    with get_connection(db_path) as conn:
        leads_list = list_leads(conn, estado=selected_estado)

    return templates.TemplateResponse(
        request=request,
        name="admin_leads.html",
        context={
            "leads": leads_list,
            "statuses": VALID_STATUSES,
            "selected_estado": selected_estado or "Todos",
        },
    )


@router.post("/admin/leads/{lead_id}/status")
async def change_lead_status(
    request: Request,
    lead_id: int,
    estado: str = Form(...),
    settings: Settings = Depends(get_settings),
):
    """Update a lead's commercial status in one click."""
    try:
        payload = LeadStatusUpdate(estado=estado)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Estado inválido: {estado}",
        ) from exc

    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    with get_connection(db_path) as conn:
        updated = update_lead_status(conn, lead_id, payload.estado)

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead no encontrado.",
        )

    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ok", "lead": updated.model_dump()},
        )
    return RedirectResponse(url="/admin/leads", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/admin/leads/{lead_id}/draft")
async def create_lead_reply_draft(
    request: Request,
    lead_id: int,
    settings: Settings = Depends(get_settings),
):
    """Generate an AI reply draft (or controlled fallback) using lead currency."""
    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    with get_connection(db_path) as conn:
        lead = get_lead_by_id(conn, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead no encontrado.",
            )
        result = generate_lead_draft(lead, settings)
        updated = update_lead_draft(conn, lead_id, result.draft)
        if updated is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead no encontrado.",
            )

    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "ok",
                "lead_id": lead_id,
                "draft": result.draft,
                "mode": result.mode,
                "provider": result.provider,
                "model": result.model,
                "reason": result.reason,
            },
        )
    return RedirectResponse(url="/admin/leads", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/admin/leads/{lead_id}/brief")
async def download_lead_brief(
    lead_id: int,
    settings: Settings = Depends(get_settings),
):
    """Export the lead as a downloadable input_brief.md file."""
    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    with get_connection(db_path) as conn:
        lead = get_lead_by_id(conn, lead_id)

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead no encontrado.",
        )

    markdown = export_lead_brief(lead)
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="input_brief.md"',
        },
    )
