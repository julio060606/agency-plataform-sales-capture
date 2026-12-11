from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

VALID_PROJECT_TYPES = ("landing", "software")
VALID_CURRENCIES = ("PEN", "USD")
VALID_PRIORITIES = ("alta", "media", "baja")
VALID_STATUSES = ("Nuevo", "Calificado", "Propuesta", "Cerrado", "Descartado")
VALID_BLUEPRINT_SOURCES = ("lead", "upload", "paste")
VALID_GENERATION_MODES = ("llm", "fallback")


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base."""


class LeadORM(Base):
    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            "tipo_proyecto IN ('landing', 'software')",
            name="ck_leads_tipo_proyecto",
        ),
        CheckConstraint("moneda IN ('PEN', 'USD')", name="ck_leads_moneda"),
        CheckConstraint(
            "nivel_prioridad IN ('alta', 'media', 'baja')",
            name="ck_leads_nivel_prioridad",
        ),
        CheckConstraint(
            "estado IN ('Nuevo', 'Calificado', 'Propuesta', 'Cerrado', 'Descartado')",
            name="ck_leads_estado",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    empresa: Mapped[str] = mapped_column(String(120), nullable=False)
    tipo_proyecto: Mapped[str] = mapped_column(String(32), nullable=False)
    moneda: Mapped[str] = mapped_column(String(8), nullable=False, default="PEN")
    rango_presupuesto: Mapped[str] = mapped_column(String(80), nullable=False)
    plazo: Mapped[str] = mapped_column(String(80), nullable=False)
    descripcion: Mapped[str] = mapped_column(Text, nullable=False)
    contacto: Mapped[str] = mapped_column(String(160), nullable=False)
    puntaje: Mapped[int] = mapped_column(Integer, nullable=False)
    nivel_prioridad: Mapped[str] = mapped_column(String(16), nullable=False)
    estado: Mapped[str] = mapped_column(String(32), nullable=False, default="Nuevo")
    borrador_respuesta: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(64), nullable=False)

    status_history: Mapped[list["LeadStatusHistoryORM"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class LeadStatusHistoryORM(Base):
    __tablename__ = "lead_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lead_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    estado_anterior: Mapped[str] = mapped_column(String(32), nullable=False)
    estado_nuevo: Mapped[str] = mapped_column(String(32), nullable=False)
    justificacion: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)

    lead: Mapped["LeadORM"] = relationship(back_populates="status_history")


class BlueprintRunORM(Base):
    __tablename__ = "blueprint_runs"
    __table_args__ = (
        CheckConstraint(
            "fuente_tipo IN ('lead', 'upload', 'paste')",
            name="ck_blueprint_runs_fuente_tipo",
        ),
        CheckConstraint(
            "mode IN ('llm', 'fallback')",
            name="ck_blueprint_runs_mode",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug_cliente: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    lead_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("leads.id", ondelete="SET NULL"),
        nullable=True,
    )
    fuente_tipo: Mapped[str] = mapped_column(String(16), nullable=False)
    archivo_origen: Mapped[str] = mapped_column(String(255), nullable=False)
    output_dir: Mapped[str] = mapped_column(String(500), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class LeadCreate(BaseModel):
    """Input contract for creating a lead from the public form or API."""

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
    """Legacy form payload to update a lead commercial status."""

    estado: Literal["Nuevo", "Calificado", "Propuesta", "Cerrado", "Descartado"]


class LeadStatusPatch(BaseModel):
    """API v1 JSON payload requiring non-empty justification for status change."""

    estado: Literal["Nuevo", "Calificado", "Propuesta", "Cerrado", "Descartado"]
    justificacion: str = Field(..., min_length=1, max_length=1000)

    @field_validator("justificacion", mode="before")
    @classmethod
    def validate_justification(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("La justificación debe ser texto.")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("La justificación es obligatoria y no puede estar vacía.")
        return cleaned


class LeadRead(BaseModel):
    """Persisted lead representation returned from database."""

    model_config = ConfigDict(from_attributes=True)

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


class LeadStatusHistoryRead(BaseModel):
    """Status transition history record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    estado_anterior: str
    estado_nuevo: str
    justificacion: str
    created_at: str


class LeadListItem(LeadRead):
    """Lead summary enriched with latest status transition metadata."""

    last_status_change: LeadStatusHistoryRead | None = None
    status_history_count: int = 0


class LeadDetailRead(LeadRead):
    """Full lead detail including ordered status history."""

    status_history: list[LeadStatusHistoryRead] = Field(default_factory=list)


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
    """Persisted blueprint run record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug_cliente: str
    lead_id: int | None = None
    fuente_tipo: Literal["lead", "upload", "paste"]
    archivo_origen: str
    output_dir: str
    mode: Literal["llm", "fallback"]
    reason: str | None = None
    created_at: str


class TokensUpdatePayload(BaseModel):
    """Payload accepted by PUT /api/v1/blueprints/{slug}/tokens."""

    tokens: dict[str, Any] | None = None
    tokens_json: str | None = None
