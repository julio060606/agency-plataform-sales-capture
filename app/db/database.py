from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit, urlunsplit

from fastapi import Depends
from sqlalchemy import Engine, create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.db.models import (
    Base,
    BlueprintRunCreate,
    BlueprintRunORM,
    BlueprintRunRead,
    LeadCreate,
    LeadDetailRead,
    LeadListItem,
    LeadORM,
    LeadRead,
    LeadStatusHistoryORM,
    LeadStatusHistoryRead,
    VALID_STATUSES,
)

_ENGINE_CACHE: dict[str, Engine] = {}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_database_url(database_url: str | Path) -> str:
    """Normalize PostgreSQL URLs to postgresql+psycopg:// preserving query params."""
    if isinstance(database_url, Path):
        return f"sqlite:///{database_url.as_posix()}"

    raw = database_url.strip()
    if raw.startswith("sqlite://"):
        return raw

    parts = urlsplit(raw)
    if parts.scheme in ("postgres", "postgresql"):
        return urlunsplit(
            (
                "postgresql+psycopg",
                parts.netloc,
                parts.path,
                parts.query,
                parts.fragment,
            )
        )
    return raw


def _ensure_sqlite_parent_dir(normalized_url: str) -> None:
    prefix = "sqlite:///"
    if not normalized_url.startswith(prefix):
        return
    raw_path = normalized_url[len(prefix) :]
    if raw_path and raw_path != ":memory:":
        Path(raw_path).parent.mkdir(parents=True, exist_ok=True)


def create_db_engine(database_url: str | Path) -> Engine:
    """Create a configured SQLAlchemy 2.0 Engine for Neon PostgreSQL or SQLite."""
    normalized = normalize_database_url(database_url)
    if normalized.startswith("postgresql+psycopg://"):
        return create_engine(
            normalized,
            pool_pre_ping=True,
            pool_recycle=300,
            connect_args={"prepare_threshold": None},
        )

    _ensure_sqlite_parent_dir(normalized)
    engine = create_engine(
        normalized,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def get_engine(database_url: str | Path) -> Engine:
    """Return a cached SQLAlchemy Engine for the given database target."""
    normalized = normalize_database_url(database_url)
    engine = _ENGINE_CACHE.get(normalized)
    if engine is None:
        engine = create_db_engine(normalized)
        _ENGINE_CACHE[normalized] = engine
    return engine


def init_db(db_target: Engine | str | Path) -> Engine:
    """Create all tables defined on Base.metadata if they do not exist."""
    engine = db_target if isinstance(db_target, Engine) else get_engine(db_target)
    Base.metadata.create_all(bind=engine)
    return engine


@contextmanager
def get_session(db_target: Engine | str | Path) -> Iterator[Session]:
    """Yield a transactional SQLAlchemy Session."""
    engine = db_target if isinstance(db_target, Engine) else get_engine(db_target)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# Backward-compatible alias for Module 0/2 internal callers & unit tests
get_connection = get_session


def get_db(settings: Settings = Depends(get_settings)) -> Iterator[Session]:
    """FastAPI dependency yielding a SQLAlchemy Session."""
    with get_session(settings.DATABASE_URL) as session:
        yield session


def create_lead(
    session: Session,
    lead_data: LeadCreate,
    puntaje: int,
    nivel_prioridad: str,
) -> LeadRead:
    """Insert a new lead and return the persisted LeadRead."""
    now = _utc_now_iso()
    lead_orm = LeadORM(
        nombre=lead_data.nombre,
        empresa=lead_data.empresa,
        tipo_proyecto=lead_data.tipo_proyecto,
        moneda=lead_data.moneda,
        rango_presupuesto=lead_data.rango_presupuesto,
        plazo=lead_data.plazo,
        descripcion=lead_data.descripcion,
        contacto=lead_data.contacto,
        puntaje=puntaje,
        nivel_prioridad=nivel_prioridad,
        estado="Nuevo",
        borrador_respuesta=None,
        created_at=now,
        updated_at=now,
    )
    session.add(lead_orm)
    session.flush()
    session.refresh(lead_orm)
    return LeadRead.model_validate(lead_orm)


def get_lead_by_id(session: Session, lead_id: int) -> LeadRead | None:
    """Fetch a single lead by ID."""
    lead_orm = session.get(LeadORM, lead_id)
    return LeadRead.model_validate(lead_orm) if lead_orm is not None else None


def list_leads(session: Session, estado: str | None = None) -> list[LeadRead]:
    """List leads ordered from newest to oldest, optionally filtered by estado."""
    stmt = select(LeadORM).order_by(LeadORM.created_at.desc(), LeadORM.id.desc())
    if estado is not None:
        if estado not in VALID_STATUSES:
            raise ValueError(f"Estado inválido: {estado}")
        stmt = stmt.where(LeadORM.estado == estado)
    rows = session.scalars(stmt).all()
    return [LeadRead.model_validate(row) for row in rows]


def list_leads_with_history(
    session: Session, estado: str | None = None
) -> list[LeadListItem]:
    """List leads enriched with latest status change and history count."""
    leads = list_leads(session, estado=estado)
    if not leads:
        return []

    lead_ids = [lead.id for lead in leads]
    history_rows = session.scalars(
        select(LeadStatusHistoryORM)
        .where(LeadStatusHistoryORM.lead_id.in_(lead_ids))
        .order_by(
            LeadStatusHistoryORM.created_at.desc(),
            LeadStatusHistoryORM.id.desc(),
        )
    ).all()

    latest_by_lead: dict[int, LeadStatusHistoryRead] = {}
    counts_by_lead: dict[int, int] = {}
    for h in history_rows:
        counts_by_lead[h.lead_id] = counts_by_lead.get(h.lead_id, 0) + 1
        if h.lead_id not in latest_by_lead:
            latest_by_lead[h.lead_id] = LeadStatusHistoryRead.model_validate(h)

    return [
        LeadListItem(
            **lead.model_dump(),
            last_status_change=latest_by_lead.get(lead.id),
            status_history_count=counts_by_lead.get(lead.id, 0),
        )
        for lead in leads
    ]


def get_lead_detail(session: Session, lead_id: int) -> LeadDetailRead | None:
    """Fetch lead detail along with ordered status transition history."""
    lead_orm = session.get(LeadORM, lead_id)
    if lead_orm is None:
        return None

    history_rows = session.scalars(
        select(LeadStatusHistoryORM)
        .where(LeadStatusHistoryORM.lead_id == lead_id)
        .order_by(
            LeadStatusHistoryORM.created_at.desc(),
            LeadStatusHistoryORM.id.desc(),
        )
    ).all()
    lead_read = LeadRead.model_validate(lead_orm)
    return LeadDetailRead(
        **lead_read.model_dump(),
        status_history=[LeadStatusHistoryRead.model_validate(h) for h in history_rows],
    )


def update_lead_status(
    session: Session,
    lead_id: int,
    estado: str,
    justificacion: str | None = None,
) -> LeadRead | None:
    """Update a lead's commercial status and optionally record history."""
    if estado not in VALID_STATUSES:
        raise ValueError(f"Estado inválido: {estado}")

    lead_orm = session.get(LeadORM, lead_id)
    if lead_orm is None:
        return None

    now = _utc_now_iso()
    previous_status = lead_orm.estado
    lead_orm.estado = estado
    lead_orm.updated_at = now

    if justificacion is not None and justificacion.strip():
        history_orm = LeadStatusHistoryORM(
            lead_id=lead_id,
            estado_anterior=previous_status,
            estado_nuevo=estado,
            justificacion=justificacion.strip(),
            created_at=now,
        )
        session.add(history_orm)

    session.flush()
    session.refresh(lead_orm)
    return LeadRead.model_validate(lead_orm)


def change_lead_status_with_history(
    session: Session,
    lead_id: int,
    estado: str,
    justificacion: str,
) -> tuple[LeadRead, LeadStatusHistoryRead] | None:
    """Update lead status and persist a mandatory lead_status_history entry."""
    if estado not in VALID_STATUSES:
        raise ValueError(f"Estado inválido: {estado}")
    cleaned_just = justificacion.strip()
    if not cleaned_just:
        raise ValueError("La justificación es obligatoria.")

    lead_orm = session.get(LeadORM, lead_id)
    if lead_orm is None:
        return None

    now = _utc_now_iso()
    previous_status = lead_orm.estado
    lead_orm.estado = estado
    lead_orm.updated_at = now

    history_orm = LeadStatusHistoryORM(
        lead_id=lead_id,
        estado_anterior=previous_status,
        estado_nuevo=estado,
        justificacion=cleaned_just,
        created_at=now,
    )
    session.add(history_orm)
    session.flush()
    session.refresh(lead_orm)
    session.refresh(history_orm)
    return (
        LeadRead.model_validate(lead_orm),
        LeadStatusHistoryRead.model_validate(history_orm),
    )


def update_lead_draft(
    session: Session, lead_id: int, borrador: str
) -> LeadRead | None:
    """Persist a generated reply draft for a lead."""
    lead_orm = session.get(LeadORM, lead_id)
    if lead_orm is None:
        return None
    lead_orm.borrador_respuesta = borrador
    lead_orm.updated_at = _utc_now_iso()
    session.flush()
    session.refresh(lead_orm)
    return LeadRead.model_validate(lead_orm)


def slug_exists_in_db(session: Session, slug_cliente: str) -> bool:
    """Return True if slug_cliente is already stored in blueprint_runs."""
    row = session.scalar(
        select(BlueprintRunORM.id)
        .where(BlueprintRunORM.slug_cliente == slug_cliente)
        .limit(1)
    )
    return row is not None


def create_blueprint_run(
    session: Session, run_data: BlueprintRunCreate
) -> BlueprintRunRead:
    """Insert a blueprint generation run and return it."""
    now = _utc_now_iso()
    run_orm = BlueprintRunORM(
        slug_cliente=run_data.slug_cliente,
        lead_id=run_data.lead_id,
        fuente_tipo=run_data.fuente_tipo,
        archivo_origen=run_data.archivo_origen,
        output_dir=run_data.output_dir,
        mode=run_data.mode,
        reason=run_data.reason,
        created_at=now,
    )
    session.add(run_orm)
    session.flush()
    session.refresh(run_orm)
    return BlueprintRunRead.model_validate(run_orm)


def get_blueprint_run_by_slug(
    session: Session, slug_cliente: str
) -> BlueprintRunRead | None:
    """Fetch a blueprint run record by slug_cliente."""
    run_orm = session.scalar(
        select(BlueprintRunORM).where(BlueprintRunORM.slug_cliente == slug_cliente)
    )
    return BlueprintRunRead.model_validate(run_orm) if run_orm is not None else None


def list_blueprint_runs(session: Session) -> list[BlueprintRunRead]:
    """List blueprint runs ordered from newest to oldest."""
    rows = session.scalars(
        select(BlueprintRunORM).order_by(
            BlueprintRunORM.created_at.desc(),
            BlueprintRunORM.id.desc(),
        )
    ).all()
    return [BlueprintRunRead.model_validate(row) for row in rows]
