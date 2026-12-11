from pathlib import Path
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.config import Settings, get_settings, sqlite_path_from_url
from app.db.database import (
    get_blueprint_run_by_slug,
    get_connection,
    list_blueprint_runs,
)
from app.services.blueprint_engine import (
    create_blueprint_zip_bytes,
    generate_blueprint_from_lead,
    generate_blueprint_from_text_or_file,
    read_blueprint_files,
    update_design_tokens,
    validate_slug,
)

router = APIRouter()
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _wants_json(request: Request) -> bool:
    if request.headers.get("x-requested-with", "").lower() == "fetch":
        return True
    accept = request.headers.get("accept", "").lower()
    return "application/json" in accept and "text/html" not in accept


@router.get("/admin/blueprints/nuevo", response_class=HTMLResponse)
async def new_blueprint_page(
    request: Request,
    settings: Settings = Depends(get_settings),
):
    """Render Module 2 decoupled Brief-to-Blueprint upload/paste view + history."""
    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    with get_connection(db_path) as conn:
        runs = list_blueprint_runs(conn)

    return templates.TemplateResponse(
        request=request,
        name="blueprint_new.html",
        context={
            "runs": runs,
            "ui_state": "disponible",
            "error_message": None,
            "nombre_cliente": "",
            "texto_brief": "",
        },
    )


@router.post("/admin/blueprints/nuevo", response_class=HTMLResponse)
async def create_blueprint_from_input(
    request: Request,
    nombre_cliente: str = Form(""),
    texto_brief: str = Form(""),
    archivo: UploadFile | None = File(default=None),
    settings: Settings = Depends(get_settings),
):
    """Run Brief-to-Blueprint from uploaded .md/.txt/.json file or pasted text."""
    has_file = bool(archivo and archivo.filename and archivo.filename.strip())
    raw_bytes: bytes | None = None
    filename: str | None = None
    if has_file and archivo is not None:
        filename = archivo.filename
        raw_bytes = await archivo.read()

    fuente_tipo = "upload" if has_file else "paste"
    db_path = sqlite_path_from_url(settings.DATABASE_URL)

    try:
        with get_connection(db_path) as conn:
            result = generate_blueprint_from_text_or_file(
                conn,
                settings=settings,
                fuente_tipo=fuente_tipo,
                filename=filename,
                raw_bytes=raw_bytes,
                pasted_text=texto_brief,
                client_name=nombre_cliente,
            )
    except ValueError as exc:
        if _wants_json(request):
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                content={"status": "error", "detail": str(exc)},
            )
        with get_connection(db_path) as conn:
            runs = list_blueprint_runs(conn)
        return templates.TemplateResponse(
            request=request,
            name="blueprint_new.html",
            context={
                "runs": runs,
                "ui_state": "error",
                "error_message": str(exc),
                "nombre_cliente": nombre_cliente,
                "texto_brief": texto_brief,
            },
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    redirect_url = f"/admin/blueprints/{result.run.slug_cliente}"
    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={
                "status": "ok",
                "slug": result.run.slug_cliente,
                "mode": result.run.mode,
                "reason": result.run.reason,
                "redirect_url": redirect_url,
            },
        )
    return RedirectResponse(url=redirect_url, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/admin/leads/{lead_id}/blueprint")
async def create_blueprint_from_lead_route(
    request: Request,
    lead_id: int,
    settings: Settings = Depends(get_settings),
):
    """Trigger Brief-to-Blueprint directly from an existing Module 0 lead."""
    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    try:
        with get_connection(db_path) as conn:
            result = generate_blueprint_from_lead(conn, lead_id, settings)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    redirect_url = f"/admin/blueprints/{result.run.slug_cliente}"
    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={
                "status": "ok",
                "slug": result.run.slug_cliente,
                "mode": result.run.mode,
                "reason": result.run.reason,
                "redirect_url": redirect_url,
            },
        )
    return RedirectResponse(url=redirect_url, status_code=status.HTTP_303_SEE_OTHER)


@router.get("/admin/blueprints/{slug}", response_class=HTMLResponse)
async def view_blueprint(
    request: Request,
    slug: str,
    settings: Settings = Depends(get_settings),
):
    """Render HITL Blueprint viewer for the 4 generated files and live JSON editor."""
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

    db_path = sqlite_path_from_url(settings.DATABASE_URL)
    with get_connection(db_path) as conn:
        run = get_blueprint_run_by_slug(conn, safe_slug)

    return templates.TemplateResponse(
        request=request,
        name="blueprint_view.html",
        context={
            "slug": safe_slug,
            "run": run,
            "files": files,
            "tokens_raw": files["03_design_tokens.json"],
        },
    )


@router.post("/admin/blueprints/{slug}/tokens")
async def save_blueprint_tokens(
    request: Request,
    slug: str,
    tokens_json: str = Form(...),
    settings: Settings = Depends(get_settings),
):
    """Validate JSON syntax before overwriting 03_design_tokens.json on disk."""
    try:
        safe_slug = validate_slug(slug)
        parsed = update_design_tokens(Path(settings.OUTPUT_DIR), safe_slug, tokens_json)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        detail = str(exc)
        status_code = (
            status.HTTP_400_BAD_REQUEST
            if "Slug" in detail or "permitido" in detail
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        if _wants_json(request):
            return JSONResponse(
                status_code=status_code,
                content={"status": "error", "detail": detail},
            )
        raise HTTPException(status_code=status_code, detail=detail) from exc

    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ok", "slug": safe_slug, "tokens": parsed},
        )
    return RedirectResponse(
        url=f"/admin/blueprints/{safe_slug}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/admin/blueprints/{slug}/download")
async def download_blueprint_zip(
    slug: str,
    settings: Settings = Depends(get_settings),
):
    """Download the 4 deterministic blueprint files bundled as a .zip archive."""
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
