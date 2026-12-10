from dataclasses import dataclass
import re

BUDGET_RANGES: dict[str, list[str]] = {
    "PEN": [
        "< S/ 1,500",
        "S/ 1,500 - S/ 5,000",
        "S/ 5,000 - S/ 15,000",
        "> S/ 15,000",
    ],
    "USD": [
        "< $400 USD",
        "$400 - $1,350 USD",
        "$1,350 - $4,000 USD",
        "> $4,000 USD",
    ],
}

TIMELINE_OPTIONS: list[str] = [
    "Urgente (< 2 semanas)",
    "1-2 meses",
    "3+ meses / Flexible",
]

_PEN_BUDGET_MAP: dict[str, int] = {
    "<s/1500": 10,
    "menosdes/1500": 10,
    "tramo1": 10,
    "s/1500-s/5000": 25,
    "s/1500-5000": 25,
    "tramo2": 25,
    "s/5000-s/15000": 35,
    "s/5000-15000": 35,
    "tramo3": 35,
    ">s/15000": 45,
    "masdes/15000": 45,
    "tramo4": 45,
}

_USD_BUDGET_MAP: dict[str, int] = {
    "<$400usd": 10,
    "<$400": 10,
    "menosde$400usd": 10,
    "menosde$400": 10,
    "tramo1": 10,
    "$400-$1350usd": 25,
    "$400-$1350": 25,
    "tramo2": 25,
    "$1350-$4000usd": 35,
    "$1350-$4000": 35,
    "tramo3": 35,
    ">$4000usd": 45,
    ">$4000": 45,
    "masde$4000usd": 45,
    "masde$4000": 45,
    "tramo4": 45,
}

_TIMELINE_MAP: dict[str, int] = {
    "urgente(<2semanas)": 20,
    "urgente": 20,
    "<2semanas": 20,
    "1-2meses": 25,
    "1a2meses": 25,
    "3+meses/flexible": 10,
    "3+meses": 10,
    "flexible": 10,
}

_PROJECT_TYPE_MAP: dict[str, int] = {
    "software": 15,
    "landing": 10,
}


def _compact(value: str) -> str:
    return re.sub(r"[\s,]+", "", value.strip().lower())


@dataclass(frozen=True)
class LeadScoreResult:
    puntaje: int
    nivel_prioridad: str
    desglose: dict[str, int]


def score_budget(rango_presupuesto: str, moneda: str = "PEN") -> int:
    """Compute budget score (max 45) for PEN or USD ranges."""
    currency = moneda.strip().upper()
    key = _compact(rango_presupuesto)
    if currency == "PEN":
        if key in _PEN_BUDGET_MAP:
            return _PEN_BUDGET_MAP[key]
        raise ValueError(f"Rango de presupuesto inválido para PEN: {rango_presupuesto}")
    if currency == "USD":
        if key in _USD_BUDGET_MAP:
            return _USD_BUDGET_MAP[key]
        raise ValueError(f"Rango de presupuesto inválido para USD: {rango_presupuesto}")
    raise ValueError(f"Moneda no soportada: {moneda}")


def score_timeline(plazo: str) -> int:
    """Compute timeline score (max 25)."""
    key = _compact(plazo)
    if key in _TIMELINE_MAP:
        return _TIMELINE_MAP[key]
    raise ValueError(f"Plazo inválido: {plazo}")


def score_project_type(tipo_proyecto: str) -> int:
    """Compute project type score (max 15)."""
    key = tipo_proyecto.strip().lower()
    if key in _PROJECT_TYPE_MAP:
        return _PROJECT_TYPE_MAP[key]
    raise ValueError(f"Tipo de proyecto inválido: {tipo_proyecto}")


def score_description(descripcion: str) -> int:
    """Compute description detail score (max 15)."""
    return 15 if len(descripcion.strip()) >= 80 else 5


def determine_priority(puntaje: int) -> str:
    """Map numeric score (0-100) to priority level."""
    if puntaje >= 70:
        return "alta"
    if puntaje >= 40:
        return "media"
    return "baja"


def calculate_lead_score(
    tipo_proyecto: str,
    moneda: str,
    rango_presupuesto: str,
    plazo: str,
    descripcion: str,
) -> LeadScoreResult:
    """Calculate total deterministic lead score and priority."""
    presupuesto_pts = score_budget(rango_presupuesto, moneda)
    plazo_pts = score_timeline(plazo)
    tipo_pts = score_project_type(tipo_proyecto)
    descripcion_pts = score_description(descripcion)

    total = min(100, max(0, presupuesto_pts + plazo_pts + tipo_pts + descripcion_pts))
    return LeadScoreResult(
        puntaje=total,
        nivel_prioridad=determine_priority(total),
        desglose={
            "presupuesto": presupuesto_pts,
            "plazo": plazo_pts,
            "tipo_proyecto": tipo_pts,
            "descripcion": descripcion_pts,
        },
    )
