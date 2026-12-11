from typing import Literal
from pydantic import BaseModel, Field, field_validator

VALID_PROJECT_TYPES = ("landing", "software")
VALID_CURRENCIES = ("PEN", "USD")
VALID_PRIORITIES = ("alta", "media", "baja")
VALID_STATUSES = ("Nuevo", "Calificado", "Propuesta", "Cerrado", "Descartado")
VALID_BLUEPRINT_SOURCES = ("lead", "upload", "paste")
VALID_GENERATION_MODES = ("llm", "fallback")


class LeadCreate(BaseModel):
    """Input contract for creating a lead from the public form."""

    nombre: str = Field(..., min_length=1, max_length=120)
    empresa: str = Field(..., min_length=1, max_length=120)
    tipo_proyecto: Literal["landing", "software"]
    moneda: Literal["PEN", "USD"] = "PEN"
    rango_presupuesto: str = Field(..., min_length=1, max_length=80)
    plazo: str = Field(..., min_length=1, max_length=80)
    descripcion: str = Field(..., min_length=1, max_length=4000)
    contacto: str = Field(..., min_length=1, max_length=160)

    @field_validator(
        "nombre",
        "empresa",
        "rango_presupuesto",
        "plazo",
        "descripcion",
        "contacto",
        mode="before",
    )
    @classmethod
    def strip_and_require_non_empty(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("El campo debe ser texto.")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Este campo es obligatorio.")
        return cleaned


class LeadStatusUpdate(BaseModel):
    """Payload to update a lead commercial status."""

    estado: Literal["Nuevo", "Calificado", "Propuesta", "Cerrado", "Descartado"]


class LeadRead(BaseModel):
    """Persisted lead representation returned from SQLite."""

    id: int
    nombre: str
    empresa: str
    tipo_proyecto: Literal["landing", "software"]
    moneda: Literal["PEN", "USD"]
    rango_presupuesto: str
    plazo: str
    descripcion: str
    contacto: str
    puntaje: int
    nivel_prioridad: Literal["alta", "media", "baja"]
    estado: Literal["Nuevo", "Calificado", "Propuesta", "Cerrado", "Descartado"]
    borrador_respuesta: str | None = None
    created_at: str
    updated_at: str


class BlueprintRunCreate(BaseModel):
    """Input contract for recording a Blueprint generation run."""

    slug_cliente: str = Field(..., min_length=1, max_length=100)
    lead_id: int | None = None
    fuente_tipo: Literal["lead", "upload", "paste"]
    archivo_origen: str = Field(..., min_length=1, max_length=255)
    output_dir: str = Field(..., min_length=1, max_length=500)
    mode: Literal["llm", "fallback"]
    reason: str | None = None


class BlueprintRunRead(BaseModel):
    """Persisted blueprint run record from SQLite."""

    id: int
    slug_cliente: str
    lead_id: int | None = None
    fuente_tipo: Literal["lead", "upload", "paste"]
    archivo_origen: str
    output_dir: str
    mode: Literal["llm", "fallback"]
    reason: str | None = None
    created_at: str
