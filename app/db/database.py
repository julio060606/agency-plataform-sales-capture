from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Iterator

from app.db.models import LeadCreate, LeadRead, VALID_STATUSES

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    empresa TEXT NOT NULL,
    tipo_proyecto TEXT NOT NULL CHECK (tipo_proyecto IN ('landing', 'software')),
    moneda TEXT NOT NULL DEFAULT 'PEN' CHECK (moneda IN ('PEN', 'USD')),
    rango_presupuesto TEXT NOT NULL,
    plazo TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    contacto TEXT NOT NULL,
    puntaje INTEGER NOT NULL,
    nivel_prioridad TEXT NOT NULL CHECK (nivel_prioridad IN ('alta', 'media', 'baja')),
    estado TEXT NOT NULL DEFAULT 'Nuevo' CHECK (estado IN ('Nuevo', 'Calificado', 'Propuesta', 'Cerrado', 'Descartado')),
    borrador_respuesta TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _prepare_db_target(db_path: Path | str) -> str:
    if isinstance(db_path, str) and db_path == ":memory:":
        return ":memory:"
    path_obj = Path(db_path)
    path_obj.parent.mkdir(parents=True, exist_ok=True)
    return str(path_obj)


@contextmanager
def get_connection(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured with Row factory."""
    target = _prepare_db_target(db_path)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str) -> None:
    """Create database tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)


def _row_to_lead(row: sqlite3.Row) -> LeadRead:
    return LeadRead(**dict(row))


def create_lead(
    conn: sqlite3.Connection,
    lead_data: LeadCreate,
    puntaje: int,
    nivel_prioridad: str,
) -> LeadRead:
    """Insert a new lead into SQLite and return the persisted record."""
    now = _utc_now_iso()
    cursor = conn.execute(
        """
        INSERT INTO leads (
            nombre, empresa, tipo_proyecto, moneda, rango_presupuesto,
            plazo, descripcion, contacto, puntaje, nivel_prioridad,
            estado, borrador_respuesta, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Nuevo', NULL, ?, ?)
        """,
        (
            lead_data.nombre,
            lead_data.empresa,
            lead_data.tipo_proyecto,
            lead_data.moneda,
            lead_data.rango_presupuesto,
            lead_data.plazo,
            lead_data.descripcion,
            lead_data.contacto,
            puntaje,
            nivel_prioridad,
            now,
            now,
        ),
    )
    lead_id = cursor.lastrowid
    row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    assert row is not None
    return _row_to_lead(row)


def get_lead_by_id(conn: sqlite3.Connection, lead_id: int) -> LeadRead | None:
    """Fetch a single lead by ID."""
    row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    return _row_to_lead(row) if row is not None else None


def list_leads(conn: sqlite3.Connection, estado: str | None = None) -> list[LeadRead]:
    """List leads ordered from newest to oldest, optionally filtered by estado."""
    if estado is not None:
        if estado not in VALID_STATUSES:
            raise ValueError(f"Estado inválido: {estado}")
        rows = conn.execute(
            "SELECT * FROM leads WHERE estado = ? ORDER BY created_at DESC, id DESC",
            (estado,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM leads ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return [_row_to_lead(row) for row in rows]


def update_lead_status(
    conn: sqlite3.Connection, lead_id: int, estado: str
) -> LeadRead | None:
    """Update a lead's commercial status and updated_at timestamp."""
    if estado not in VALID_STATUSES:
        raise ValueError(f"Estado inválido: {estado}")
    now = _utc_now_iso()
    cursor = conn.execute(
        "UPDATE leads SET estado = ?, updated_at = ? WHERE id = ?",
        (estado, now, lead_id),
    )
    if cursor.rowcount == 0:
        return None
    return get_lead_by_id(conn, lead_id)


def update_lead_draft(
    conn: sqlite3.Connection, lead_id: int, borrador: str
) -> LeadRead | None:
    """Persist a generated reply draft for a lead."""
    now = _utc_now_iso()
    cursor = conn.execute(
        "UPDATE leads SET borrador_respuesta = ?, updated_at = ? WHERE id = ?",
        (borrador, now, lead_id),
    )
    if cursor.rowcount == 0:
        return None
    return get_lead_by_id(conn, lead_id)
