from dataclasses import dataclass
import io
import json
from pathlib import Path
import re
import sqlite3
from typing import Callable, Literal
import unicodedata
import zipfile

from google import genai
from google.genai import types

from app.config import Settings
from app.db.database import (
    create_blueprint_run,
    get_lead_by_id,
    slug_exists_in_db,
)
from app.db.models import BlueprintRunCreate, BlueprintRunRead, LeadRead
from app.services.brief_exporter import export_lead_brief
from app.services.llm_client import is_valid_api_key

BLUEPRINT_FILENAMES: tuple[str, ...] = (
    "01_alcance_mvp.md",
    "02_sitemap_y_flujos.md",
    "03_design_tokens.json",
    "04_engram_seed.md",
)
ALLOWED_BRIEF_EXTENSIONS: set[str] = {".md", ".txt", ".json"}
_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class BlueprintRunResult:
    """Output bundle returned after running Brief-to-Blueprint."""

    run: BlueprintRunRead
    files: dict[str, str]


def normalize_slug(raw_name: str) -> str:
    """Normalize a client or file name into a safe lowercase [a-z0-9-] slug."""
    ascii_text = (
        unicodedata.normalize("NFKD", raw_name or "")
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    cleaned = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return cleaned[:64].strip("-") or "cliente-proyecto"


def validate_slug(slug: str) -> str:
    """Validate an incoming route slug against strict [a-z0-9-] rules."""
    if not slug or not _SLUG_PATTERN.fullmatch(slug):
        raise ValueError("Slug inválido.")
    return slug


def resolve_blueprint_dir(output_root: Path, slug: str) -> Path:
    """Resolve output/<slug> safely and block path traversal outside output_root."""
    safe_slug = validate_slug(slug)
    root_resolved = output_root.resolve()
    target_resolved = (root_resolved / safe_slug).resolve()
    if target_resolved == root_resolved or not target_resolved.is_relative_to(
        root_resolved
    ):
        raise ValueError("Ruta fuera del directorio permitido.")
    return target_resolved


def allocate_unique_slug(
    conn: sqlite3.Connection, base_slug: str, output_root: Path
) -> str:
    """Return base_slug or incremental slug-2, slug-3 if already used in DB or disk."""
    safe_base = normalize_slug(base_slug)
    candidate = safe_base
    suffix = 2
    while slug_exists_in_db(conn, candidate) or (output_root / candidate).exists():
        candidate = f"{safe_base}-{suffix}"
        suffix += 1
    return candidate


def _extract_client_hint(
    brief_text: str, client_name: str, filename: str | None
) -> str:
    if client_name and client_name.strip():
        return client_name.strip()
    if filename:
        stem = Path(filename).stem.strip()
        if stem and stem.lower() not in {"input_brief", "brief", "resumen"}:
            return stem
    for line in brief_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            heading = re.sub(r"^Input Brief\s*[—-]\s*", "", heading, flags=re.I)
            if heading:
                return heading
    return "cliente-proyecto"


def _detect_currency_context(brief_text: str) -> str:
    upper = brief_text.upper()
    if "USD" in upper or "$" in brief_text:
        if "PEN" in upper or "S/" in brief_text:
            return "PEN / USD"
        return "USD ($)"
    if "PEN" in upper or "S/" in brief_text:
        return "PEN (S/)"
    return "Por definir en reunión"


def _extract_highlights(brief_text: str, limit: int = 10) -> list[str]:
    highlights: list[str] = []
    for line in brief_text.splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#"):
            continue
        cleaned = raw.lstrip("-*").strip()
        if len(cleaned) >= 10:
            highlights.append(cleaned)
        if len(highlights) >= limit:
            break
    return highlights or ["Definir objetivo principal y flujo MVP con el cliente."]


def _build_fallback_artifacts(
    slug: str, client_label: str, brief_text: str
) -> dict[str, str]:
    currency_ctx = _detect_currency_context(brief_text)
    highlights = _extract_highlights(brief_text)
    bullet_lines = "\n".join(f"- {item}" for item in highlights)

    alcance_md = "\n".join(
        [
            f"# 01 — Alcance MVP ({client_label})",
            "",
            f"- **Slug del proyecto:** `{slug}`",
            f"- **Referencia de moneda / presupuesto:** {currency_ctx}",
            "",
            "## Puntos clave extraídos del Brief",
            bullet_lines,
            "",
            "## Exclusiones estrictas (Anti-Scope-Creep)",
            "- Sin scraping automatizado de redes sociales.",
            "- Sin módulos multi-tenant ni roles complejos no solicitados en el brief.",
            "- Sin procesamiento nativo de audio/video dentro de esta aplicación.",
            "",
            "## Criterios de aceptación del MVP",
            "1. Flujo principal navegable de punta a punta en escritorio y móvil.",
            "2. Persistencia verificada con pruebas automatizadas (`pytest`).",
            "3. Entrega revisada en HITL antes de pasar a producción.",
            "",
        ]
    )

    sitemap_md = "\n".join(
        [
            f"# 02 — Sitemap y Flujos ({client_label})",
            "",
            "## Site Map",
            "- `/` — Vista principal / captación o entrada del usuario",
            "- `/panel` — Operación interna y gestión HITL",
            "- `/detalle` — Revisión de estado y exportación",
            "",
            "## Diagrama de Flujo",
            "```mermaid",
            "flowchart TD",
            f"  A[\"Entrada Brief: {client_label}\"] --> B[\"Validación y Calificación\"]",
            "  B --> C{\"Revisión HITL\"}",
            "  C -->|Aprobado| D[\"Ejecución MVP\"]",
            "  C -->|Ajustes| B",
            "  D --> E[\"Entrega y Cierre\"]",
            "```",
            "",
        ]
    )

    tokens_obj = {
        "meta": {
            "client": client_label,
            "slug": slug,
            "currency": currency_ctx,
        },
        "colors": {
            "primary": "#4f46e5",
            "primaryHover": "#4338ca",
            "surface": "#ffffff",
            "background": "#f8fafc",
            "textPrimary": "#0f172a",
            "textMuted": "#475569",
            "border": "#e2e8f0",
        },
        "typography": {
            "fontSans": "Inter, system-ui, sans-serif",
            "fontMono": "JetBrains Mono, monospace",
            "headingScale": "1.25",
        },
        "spacing": {
            "xs": "0.25rem",
            "sm": "0.5rem",
            "md": "1rem",
            "lg": "1.5rem",
            "xl": "2rem",
        },
        "borderRadius": {
            "md": "0.5rem",
            "xl": "1rem",
        },
    }

    engram_md = "\n".join(
        [
            f"# 04 — Engram Seed ({client_label})",
            "",
            f"- **Proyecto / Slug:** `{slug}`",
            f"- **Moneda detectada:** {currency_ctx}",
            "",
            "## ADRs Iniciales Sugeridos",
            "- **ADR-01:** Alcance acotado al MVP definido en `01_alcance_mvp.md` con revisión HITL.",
            "- **ADR-02:** Design tokens centralizados en `03_design_tokens.json` editables antes de maquetar.",
            "- **ADR-03:** Validación automática de contratos y rutas antes de entrega.",
            "",
            "## Resumen de Contexto",
            brief_text.strip()[:800],
            "",
        ]
    )

    return {
        "01_alcance_mvp.md": alcance_md,
        "02_sitemap_y_flujos.md": sitemap_md,
        "03_design_tokens.json": json.dumps(tokens_obj, indent=2, ensure_ascii=False)
        + "\n",
        "04_engram_seed.md": engram_md,
    }


def _build_blueprint_prompt(slug: str, client_label: str, brief_text: str) -> str:
    return (
        "Eres arquitecto de software y diseñador de producto.\n"
        "A partir del siguiente brief, devuelve EXCLUSIVAMENTE un objeto JSON válido con exactamente 4 claves:\n"
        '  1. "alcance_mvp_md": string Markdown con alcance MVP, exclusiones anti-scope-creep y criterios de aceptación (respeta la moneda PEN/USD si aparece).\n'
        '  2. "sitemap_y_flujos_md": string Markdown con Site Map y al menos un bloque ```mermaid válido (flowchart TD).\n'
        '  3. "design_tokens": objeto JSON con claves "colors", "typography" y "spacing".\n'
        '  4. "engram_seed_md": string Markdown con ADRs semilla y contexto para memoria persistente.\n\n'
        f"Cliente: {client_label} (slug: {slug})\n\n"
        f"Brief de entrada:\n{brief_text}\n"
    )


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_llm_blueprint_json(raw_text: str) -> dict[str, str]:
    parsed = json.loads(_strip_json_fences(raw_text))
    if not isinstance(parsed, dict):
        raise ValueError("La respuesta JSON del LLM no es un objeto.")

    alcance = parsed.get("alcance_mvp_md")
    sitemap = parsed.get("sitemap_y_flujos_md")
    tokens = parsed.get("design_tokens")
    engram = parsed.get("engram_seed_md")

    if not isinstance(alcance, str) or not alcance.strip():
        raise ValueError("Falta alcance_mvp_md válido en respuesta LLM.")
    if (
        not isinstance(sitemap, str)
        or not sitemap.strip()
        or "mermaid" not in sitemap.lower()
    ):
        raise ValueError("Falta sitemap_y_flujos_md con diagrama Mermaid.")
    if not isinstance(tokens, dict) or not tokens:
        raise ValueError("Falta design_tokens como objeto JSON.")
    if not isinstance(engram, str) or not engram.strip():
        raise ValueError("Falta engram_seed_md válido en respuesta LLM.")

    return {
        "01_alcance_mvp.md": alcance.strip() + "\n",
        "02_sitemap_y_flujos.md": sitemap.strip() + "\n",
        "03_design_tokens.json": json.dumps(tokens, indent=2, ensure_ascii=False) + "\n",
        "04_engram_seed.md": engram.strip() + "\n",
    }


def _generate_artifacts_with_fallback(
    *,
    slug: str,
    client_label: str,
    brief_text: str,
    settings: Settings,
    client_factory: Callable[[str], object] | None = None,
) -> tuple[dict[str, str], Literal["llm", "fallback"], str | None]:
    provider = settings.LLM_PROVIDER.strip().lower() or "gemini"
    model = settings.LLM_MODEL.strip() or "gemini-2.5-flash"

    if not is_valid_api_key(settings.LLM_API_KEY):
        return (
            _build_fallback_artifacts(slug, client_label, brief_text),
            "fallback",
            "Modo fallback controlado: LLM_API_KEY no configurada o es un placeholder.",
        )

    if provider != "gemini":
        return (
            _build_fallback_artifacts(slug, client_label, brief_text),
            "fallback",
            f"Modo fallback controlado: proveedor '{provider}' no soportado.",
        )

    try:
        factory = client_factory or (
            lambda key: genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=30000),
            )
        )
        client = factory(settings.LLM_API_KEY.strip())
        prompt = _build_blueprint_prompt(slug, client_label, brief_text)
        response = client.models.generate_content(model=model, contents=prompt)
        raw_text = getattr(response, "text", None)
        if not raw_text or not str(raw_text).strip():
            raise ValueError("Respuesta vacía del modelo.")
        files = _parse_llm_blueprint_json(str(raw_text))
        return files, "llm", None
    except (json.JSONDecodeError, ValueError) as exc:
        return (
            _build_fallback_artifacts(slug, client_label, brief_text),
            "fallback",
            f"Modo fallback controlado: el LLM devolvió JSON inválido o incompleto ({exc}).",
        )
    except Exception as exc:
        return (
            _build_fallback_artifacts(slug, client_label, brief_text),
            "fallback",
            f"Modo fallback controlado: fallo al invocar Gemini ({type(exc).__name__}).",
        )


def run_blueprint_pipeline(
    conn: sqlite3.Connection,
    *,
    brief_text: str,
    client_label: str,
    fuente_tipo: Literal["lead", "upload", "paste"],
    archivo_origen: str,
    settings: Settings,
    lead_id: int | None = None,
    client_factory: Callable[[str], object] | None = None,
) -> BlueprintRunResult:
    """Unified Brief-to-Blueprint pipeline writing 4 deterministic files + SQLite run."""
    cleaned_brief = brief_text.strip()
    if not cleaned_brief:
        raise ValueError("El contenido del brief no puede estar vacío.")

    output_root = Path(settings.OUTPUT_DIR)
    output_root.mkdir(parents=True, exist_ok=True)
    slug = allocate_unique_slug(conn, client_label, output_root)
    target_dir = resolve_blueprint_dir(output_root, slug)
    target_dir.mkdir(parents=True, exist_ok=True)

    files, mode, reason = _generate_artifacts_with_fallback(
        slug=slug,
        client_label=client_label,
        brief_text=cleaned_brief,
        settings=settings,
        client_factory=client_factory,
    )

    for filename in BLUEPRINT_FILENAMES:
        (target_dir / filename).write_text(files[filename], encoding="utf-8")

    run = create_blueprint_run(
        conn,
        BlueprintRunCreate(
            slug_cliente=slug,
            lead_id=lead_id,
            fuente_tipo=fuente_tipo,
            archivo_origen=archivo_origen,
            output_dir=str(target_dir),
            mode=mode,
            reason=reason,
        ),
    )
    return BlueprintRunResult(run=run, files=files)


def generate_blueprint_from_lead(
    conn: sqlite3.Connection,
    lead_id: int,
    settings: Settings,
    client_factory: Callable[[str], object] | None = None,
) -> BlueprintRunResult:
    """Generate a Blueprint from an existing Module 0 lead via export_lead_brief."""
    lead: LeadRead | None = get_lead_by_id(conn, lead_id)
    if lead is None:
        raise LookupError(f"Lead #{lead_id} no encontrado.")

    brief_markdown = export_lead_brief(lead)
    client_label = lead.empresa.strip() or lead.nombre.strip()
    return run_blueprint_pipeline(
        conn,
        brief_text=brief_markdown,
        client_label=client_label,
        fuente_tipo="lead",
        archivo_origen=f"lead_{lead.id}_input_brief.md",
        settings=settings,
        lead_id=lead.id,
        client_factory=client_factory,
    )


def generate_blueprint_from_text_or_file(
    conn: sqlite3.Connection,
    *,
    settings: Settings,
    fuente_tipo: Literal["upload", "paste"],
    filename: str | None = None,
    raw_bytes: bytes | None = None,
    pasted_text: str = "",
    client_name: str = "",
    client_factory: Callable[[str], object] | None = None,
) -> BlueprintRunResult:
    """Generate a Blueprint from uploaded (.md/.txt/.json) file or pasted text."""
    extracted_client = client_name.strip()

    if fuente_tipo == "upload" or (filename and filename.strip()):
        if not filename or not filename.strip():
            raise ValueError("Debes seleccionar un archivo .md, .txt o .json.")
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_BRIEF_EXTENSIONS:
            raise ValueError(
                f"Extensión no permitida '{ext or 'sin extensión'}'. Solo se aceptan .md, .txt o .json."
            )
        if not raw_bytes:
            raise ValueError("El archivo subido está vacío.")
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("El archivo debe estar codificado en UTF-8.") from exc
        if not decoded.strip():
            raise ValueError("El archivo subido está vacío.")

        if ext == ".json":
            try:
                parsed_json = json.loads(decoded)
            except json.JSONDecodeError as exc:
                raise ValueError("El archivo .json no contiene JSON válido.") from exc
            if isinstance(parsed_json, dict) and not extracted_client:
                for key in ("cliente", "empresa", "client", "project", "nombre"):
                    val = parsed_json.get(key)
                    if isinstance(val, str) and val.strip():
                        extracted_client = val.strip()
                        break
            brief_text = json.dumps(parsed_json, indent=2, ensure_ascii=False)
        else:
            brief_text = decoded

        source_type: Literal["upload", "paste"] = "upload"
        origin_name = Path(filename).name
    else:
        if not pasted_text or not pasted_text.strip():
            raise ValueError("Debes subir un archivo válido o pegar el texto del brief.")
        brief_text = pasted_text
        source_type = "paste"
        origin_name = "pasted_brief.txt"

    client_label = _extract_client_hint(brief_text, extracted_client, filename)
    return run_blueprint_pipeline(
        conn,
        brief_text=brief_text,
        client_label=client_label,
        fuente_tipo=source_type,
        archivo_origen=origin_name,
        settings=settings,
        lead_id=None,
        client_factory=client_factory,
    )


def read_blueprint_files(output_root: Path, slug: str) -> dict[str, str]:
    """Read all 4 deterministic blueprint files safely from output/<slug>/."""
    target_dir = resolve_blueprint_dir(output_root, slug)
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Blueprint '{slug}' no encontrado.")

    contents: dict[str, str] = {}
    for filename in BLUEPRINT_FILENAMES:
        fpath = (target_dir / filename).resolve()
        if not fpath.is_relative_to(target_dir) or not fpath.is_file():
            raise FileNotFoundError(f"Falta archivo requerido: {filename}")
        contents[filename] = fpath.read_text(encoding="utf-8")
    return contents


def update_design_tokens(output_root: Path, slug: str, raw_json: str) -> dict:
    """Validate JSON syntax as an object before overwriting 03_design_tokens.json."""
    target_dir = resolve_blueprint_dir(output_root, slug)
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Blueprint '{slug}' no encontrado.")

    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido: {exc.msg} (línea {exc.lineno}).") from exc

    if not isinstance(parsed, dict):
        raise ValueError("El archivo 03_design_tokens.json debe ser un objeto JSON.")

    tokens_path = (target_dir / "03_design_tokens.json").resolve()
    if not tokens_path.is_relative_to(target_dir):
        raise ValueError("Ruta fuera del directorio permitido.")

    formatted = json.dumps(parsed, indent=2, ensure_ascii=False) + "\n"
    tokens_path.write_text(formatted, encoding="utf-8")
    return parsed


def create_blueprint_zip_bytes(output_root: Path, slug: str) -> bytes:
    """Build an in-memory .zip archive containing the 4 deterministic blueprint files."""
    files = read_blueprint_files(output_root, slug)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for filename in BLUEPRINT_FILENAMES:
            zf.writestr(filename, files[filename])
    return buffer.getvalue()
