from typing import Callable, Literal
from google import genai
from pydantic import BaseModel

from app.config import Settings
from app.db.models import LeadRead

_PLACEHOLDER_KEYS = {
    "",
    "colocar_tu_api_key_real_aqui",
    "your_api_key_here",
    "placeholder",
    "changeme",
    "none",
    "null",
    "test",
}


class DraftGenerationResult(BaseModel):
    """Structured result for lead reply draft generation."""

    draft: str
    mode: Literal["llm", "fallback"]
    provider: str
    model: str
    reason: str | None = None


def is_valid_api_key(api_key: str | None) -> bool:
    """Check whether LLM_API_KEY is present and not a placeholder."""
    if not api_key:
        return False
    cleaned = api_key.strip()
    lowered = cleaned.lower()
    if lowered in _PLACEHOLDER_KEYS:
        return False
    if lowered.startswith(("colocar_", "tu_api_key", "your_", "sk-placeholder")):
        return False
    return True


def _build_prompt(lead: LeadRead) -> str:
    currency_label = "Soles peruanos (PEN, S/)" if lead.moneda == "PEN" else "Dólares estadounidenses (USD, $)"
    return (
        "Eres el director comercial de una agencia digital especializada en landing pages y software a medida.\n"
        "Redacta un borrador de respuesta breve, cálido y profesional en español para el siguiente prospecto.\n"
        "Debes mencionar explícitamente su tipo de proyecto, la moneda y el rango de presupuesto indicado, y proponer una llamada breve de descubrimiento.\n\n"
        f"- Nombre: {lead.nombre}\n"
        f"- Empresa: {lead.empresa}\n"
        f"- Tipo de proyecto: {lead.tipo_proyecto}\n"
        f"- Moneda: {currency_label}\n"
        f"- Presupuesto indicado: {lead.rango_presupuesto}\n"
        f"- Plazo: {lead.plazo}\n"
        f"- Prioridad interna: {lead.nivel_prioridad} ({lead.puntaje}/100)\n"
        f"- Descripción: {lead.descripcion}\n"
    )


def _build_fallback_draft(lead: LeadRead) -> str:
    currency_hint = "S/" if lead.moneda == "PEN" else "USD"
    project_label = (
        "sistema de software a medida"
        if lead.tipo_proyecto == "software"
        else "landing page enfocada en conversión"
    )
    return (
        f"Hola {lead.nombre},\n\n"
        f"Gracias por contactar a nuestra agencia para el proyecto de {lead.empresa}. "
        f"Revisamos tu solicitud de {project_label} con presupuesto estimado en {lead.moneda} ({lead.rango_presupuesto}, moneda {currency_hint}) "
        f"y un plazo objetivo de {lead.plazo}.\n\n"
        f"Nos gustaría agendar una breve llamada de descubrimiento de 20 minutos para alinear alcance, "
        f"entregables del MVP y próximos pasos.\n\n"
        f"¿Qué horario te funciona mejor esta semana para coordinar por {lead.contacto}?\n\n"
        f"Saludos,\nEquipo Comercial"
    )


def generate_lead_draft(
    lead: LeadRead,
    settings: Settings,
    client_factory: Callable[[str], object] | None = None,
) -> DraftGenerationResult:
    """Generate a commercial reply draft using google.genai.Client or controlled fallback."""
    provider = settings.LLM_PROVIDER.strip().lower() or "gemini"
    model = settings.LLM_MODEL.strip() or "gemini-2.5-flash"

    if not is_valid_api_key(settings.LLM_API_KEY):
        return DraftGenerationResult(
            draft=_build_fallback_draft(lead),
            mode="fallback",
            provider=provider,
            model=model,
            reason="Modo fallback controlado: LLM_API_KEY no configurada o es un placeholder.",
        )

    if provider != "gemini":
        return DraftGenerationResult(
            draft=_build_fallback_draft(lead),
            mode="fallback",
            provider=provider,
            model=model,
            reason=f"Modo fallback controlado: proveedor '{provider}' no habilitado en esta fase.",
        )

    try:
        factory = client_factory or (lambda key: genai.Client(api_key=key))
        client = factory(settings.LLM_API_KEY.strip())
        prompt = _build_prompt(lead)
        response = client.models.generate_content(model=model, contents=prompt)
        text = getattr(response, "text", None)
        if not text or not str(text).strip():
            return DraftGenerationResult(
                draft=_build_fallback_draft(lead),
                mode="fallback",
                provider=provider,
                model=model,
                reason="Modo fallback controlado: el modelo devolvió una respuesta vacía.",
            )
        return DraftGenerationResult(
            draft=str(text).strip(),
            mode="llm",
            provider=provider,
            model=model,
            reason=None,
        )
    except Exception as exc:
        return DraftGenerationResult(
            draft=_build_fallback_draft(lead),
            mode="fallback",
            provider=provider,
            model=model,
            reason=f"Modo fallback controlado: error al invocar Gemini ({type(exc).__name__}).",
        )
