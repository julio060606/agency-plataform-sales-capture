import json
from pathlib import Path
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.database import (
    change_lead_status_with_history,
    create_lead,
    get_blueprint_run_by_slug,
    get_db,
    get_lead_by_id,
    get_lead_detail,
    list_blueprint_runs,
    list_leads_with_history,
    update_lead_draft,
)
from app.db.models import (
    LeadCreate,
    LeadStatusPatch,
    TokensUpdatePayload,
    VALID_STATUSES,
)
from app.routers.leads import send_lead_webhook
from app.services.blueprint_engine import (
    create_blueprint_zip_bytes,
    generate_blueprint_from_lead,
    generate_blueprint_from_text_or_file,
    read_blueprint_files,
    update_design_tokens,
    validate_slug,
)
from app.services.brief_exporter import export_lead_brief
from app.services.lead_scoring import calculate_lead_score
from app.services.llm_client import generate_lead_draft

router = APIRouter(prefix="/api/v1", tags=["api-v1"])


@router.get("/health")
def api_health(db: Session = Depends(get_db)):
    """Execute a live SELECT 1 check against the configured database."""
    try:
        db.execute(text("SELECT 1")).scalar()
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database healthcheck failed: {type(exc).__name__}",
        ) from exc


@router.post("/leads", status_code=status.HTTP_201_CREATED)
async def api_create_lead(
    request: Request,
    payload: LeadCreate,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Create and score a lead (PEN/USD), persist in DB and notify optional webhook."""
    try:
        score_result = calculate_lead_score(
            tipo_proyecto=payload.tipo_proyecto,
            moneda=payload.moneda,
            rango_presupuesto=payload.rango_presupuesto,
            plazo=payload.plazo,
            descripcion=payload.descripcion,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    created = create_lead(
        db,
        lead_data=payload,
        puntaje=score_result.puntaje,
        nivel_prioridad=score_result.nivel_prioridad,
    )
    transport = getattr(request.app.state, "webhook_transport", None)
    webhook_sent = await send_lead_webhook(
        created, settings.WEBHOOK_ALERT_URL, transport=transport
    )
    return {
        "status": "ok",
        "lead": created.model_dump(),
        "webhook_sent": webhook_sent,
    }


@router.get("/leads")
def api_list_leads(
    estado: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """List leads with optional status filter, last status change and history count."""
    selected = estado.strip() if estado else None
    if selected in ("", "Todos"):
        selected = None
    if selected is not None and selected not in VALID_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Estado inválido: {selected}",
        )
    items = list_leads_with_history(db, estado=selected)
    return {
        "items": [item.model_dump() for item in items],
        "total": len(items),
    }


@router.get("/leads/{lead_id}")
def api_get_lead_detail(
    lead_id: int,
    db: Session = Depends(get_db),
):
    """Return full lead detail including ordered status_history."""
    detail = get_lead_detail(db, lead_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead no encontrado.",
        )
    return detail.model_dump()


@router.patch("/leads/{lead_id}/status")
def api_patch_lead_status(
    lead_id: int,
    payload: LeadStatusPatch,
    db: Session = Depends(get_db),
):
    """Change lead status and record mandatory justification in lead_status_history."""
    result = change_lead_status_with_history(
        db,
        lead_id=lead_id,
        estado=payload.estado,
        justificacion=payload.justificacion,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead no encontrado.",
        )
    updated_lead, history_entry = result
    return {
        "status": "ok",
        "lead": updated_lead.model_dump(),
        "history_entry": history_entry.model_dump(),
    }


@router.post("/leads/{lead_id}/draft")
def api_generate_lead_draft(
    lead_id: int,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Generate a commercial reply draft using lead currency and persist it."""
    lead = get_lead_by_id(db, lead_id)
    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead no encontrado.",
        )
    result = generate_lead_draft(lead, settings)
    updated = update_lead_draft(db, lead_id, result.draft)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead no encontrado.",
        )
    return {
        "status": "ok",
        "lead_id": lead_id,
        "draft": result.draft,
        "mode": result.mode,
        "provider": result.provider,
        "model": result.model,
        "reason": result.reason,
    }


@router.get("/leads/{lead_id}/brief")
def api_download_lead_brief(
    lead_id: int,
    db: Session = Depends(get_db),
):
    """Export the lead as input_brief.md including currency."""
    lead = get_lead_by_id(db, lead_id)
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


@router.get("/blueprints")
def api_list_blueprints(db: Session = Depends(get_db)):
    """List persisted blueprint generation runs."""
    runs = list_blueprint_runs(db)
    return {
        "items": [r.model_dump() for r in runs],
        "total": len(runs),
    }


@router.post("/blueprints/from-lead/{lead_id}", status_code=status.HTTP_201_CREATED)
def api_create_blueprint_from_lead(
    lead_id: int,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Generate a 4-file Blueprint directly from an existing lead."""
    try:
        result = generate_blueprint_from_lead(db, lead_id, settings)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "status": "ok",
        "run": result.run.model_dump(),
        "files": result.files,
        "mode": result.run.mode,
        "reason": result.run.reason,
    }


@router.post("/blueprints/manual", status_code=status.HTTP_201_CREATED)
async def api_create_blueprint_manual(
    nombre_cliente: str = Form(""),
    texto_brief: str = Form(""),
    archivo: UploadFile | None = File(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Generate a 4-file Blueprint from uploaded .md/.txt/.json file or pasted text."""
    has_file = bool(archivo and archivo.filename and archivo.filename.strip())
    raw_bytes: bytes | None = None
    filename: str | None = None
    if has_file and archivo is not None:
        filename = archivo.filename
        raw_bytes = await archivo.read()

    fuente_tipo = "upload" if has_file else "paste"
    try:
        result = generate_blueprint_from_text_or_file(
            db,
            settings=settings,
            fuente_tipo=fuente_tipo,
            filename=filename,
            raw_bytes=raw_bytes,
            pasted_text=texto_brief,
            client_name=nombre_cliente,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return {
        "status": "ok",
        "run": result.run.model_dump(),
        "files": result.files,
        "mode": result.run.mode,
        "reason": result.run.reason,
    }


@router.get("/blueprints/{slug}")
def api_get_blueprint(
    slug: str,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    """Return blueprint metadata and the 4 generated files safely."""
    try:
        safe_slug = validate_slug(slug)
        files = read_blueprint_files(Path(settings.OUTPUT_DIR), safe_slug)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    run = get_blueprint_run_by_slug(db, safe_slug)
    return {
        "slug": safe_slug,
        "run": run.model_dump() if run is not None else None,
        "files": files,
    }


@router.put("/blueprints/{slug}/tokens")
def api_update_blueprint_tokens(
    slug: str,
    payload: TokensUpdatePayload,
    settings: Settings = Depends(get_settings),
):
    """Validate JSON syntax before overwriting 03_design_tokens.json on disk."""
    try:
        safe_slug = validate_slug(slug)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if payload.tokens is not None:
        raw_json = json.dumps(payload.tokens, indent=2, ensure_ascii=False)
    elif payload.tokens_json is not None:
        raw_json = payload.tokens_json
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Debes enviar 'tokens' o 'tokens_json'.",
        )

    try:
        parsed = update_design_tokens(Path(settings.OUTPUT_DIR), safe_slug, raw_json)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        detail = str(exc)
        code = (
            status.HTTP_400_BAD_REQUEST
            if "Slug" in detail or "permitido" in detail
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        return JSONResponse(status_code=code, content={"status": "error", "detail": detail})

    return {
        "status": "ok",
        "slug": safe_slug,
        "tokens": parsed,
    }


@router.get("/blueprints/{slug}/download")
def api_download_blueprint_zip(
    slug: str,
    settings: Settings = Depends(get_settings),
):
    """Download the 4 deterministic blueprint files as a .zip archive."""
    try:
        safe_slug = validate_slug(slug)
        zip_bytes = create_blueprint_zip_bytes(Path(settings.OUTPUT_DIR), safe_slug)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_slug}_blueprint.zip"'
        },
    )
