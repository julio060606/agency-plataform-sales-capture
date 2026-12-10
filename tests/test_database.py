import sqlite3
from pathlib import Path

from app.db.database import (
    create_lead,
    get_connection,
    get_lead_by_id,
    init_db,
    list_leads,
    update_lead_draft,
    update_lead_status,
)
from app.db.models import LeadCreate


def test_init_db_creates_leads_schema(temp_db_path: Path):
    init_db(temp_db_path)
    assert temp_db_path.exists()

    with sqlite3.connect(temp_db_path) as conn:
        columns = {
            row[1]: row for row in conn.execute("PRAGMA table_info(leads)").fetchall()
        }

    expected_cols = {
        "id",
        "nombre",
        "empresa",
        "tipo_proyecto",
        "moneda",
        "rango_presupuesto",
        "plazo",
        "descripcion",
        "contacto",
        "puntaje",
        "nivel_prioridad",
        "estado",
        "borrador_respuesta",
        "created_at",
        "updated_at",
    }
    assert expected_cols.issubset(set(columns.keys()))


def test_crud_leads_sqlite_real(temp_db_path: Path):
    init_db(temp_db_path)

    with get_connection(temp_db_path) as conn:
        lead_in = LeadCreate(
            nombre="Ana Torres",
            empresa="Clinica Norte",
            tipo_proyecto="software",
            moneda="USD",
            rango_presupuesto="$1,350 - $4,000 USD",
            plazo="1-2 meses",
            descripcion="Sistema de reservas y portal de pacientes con historial y recordatorios automatizados por correo.",
            contacto="ana@clinicanorte.com",
        )
        created = create_lead(conn, lead_in, puntaje=90, nivel_prioridad="alta")
        assert created.id >= 1
        assert created.moneda == "USD"
        assert created.estado == "Nuevo"
        assert created.puntaje == 90
        assert created.nivel_prioridad == "alta"

        fetched = get_lead_by_id(conn, created.id)
        assert fetched is not None
        assert fetched.nombre == "Ana Torres"

        all_leads = list_leads(conn)
        assert len(all_leads) == 1

        updated = update_lead_status(conn, created.id, "Calificado")
        assert updated is not None
        assert updated.estado == "Calificado"

        filtered_calificado = list_leads(conn, estado="Calificado")
        assert len(filtered_calificado) == 1
        filtered_nuevo = list_leads(conn, estado="Nuevo")
        assert len(filtered_nuevo) == 0

        drafted = update_lead_draft(conn, created.id, "Hola Ana, gracias por escribirnos.")
        assert drafted is not None
        assert drafted.borrador_respuesta == "Hola Ana, gracias por escribirnos."

        assert get_lead_by_id(conn, 9999) is None
        assert update_lead_status(conn, 9999, "Cerrado") is None
