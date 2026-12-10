from app.db.models import LeadRead
from app.services.brief_exporter import export_lead_brief


def test_export_lead_brief_contains_currency_and_lead_details():
    lead = LeadRead(
        id=7,
        nombre="Carlos Mendoza",
        empresa="Ferreteria Central",
        tipo_proyecto="landing",
        moneda="PEN",
        rango_presupuesto="S/ 1,500 - S/ 5,000",
        plazo="Urgente (< 2 semanas)",
        descripcion="Necesitamos una landing page rapida para captar pedidos mayoristas en Lima.",
        contacto="+51 999 888 777",
        puntaje=70,
        nivel_prioridad="alta",
        estado="Calificado",
        borrador_respuesta=None,
        created_at="2026-12-10T10:00:00+00:00",
        updated_at="2026-12-10T10:05:00+00:00",
    )

    markdown = export_lead_brief(lead)

    assert "Carlos Mendoza" in markdown
    assert "Ferreteria Central" in markdown
    assert "PEN" in markdown
    assert "S/ 1,500 - S/ 5,000" in markdown
    assert "landing" in markdown
    assert "70/100" in markdown
    assert "alta" in markdown
    assert "+51 999 888 777" in markdown
    assert "pedidos mayoristas" in markdown
