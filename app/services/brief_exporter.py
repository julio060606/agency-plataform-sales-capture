from app.db.models import LeadRead


def export_lead_brief(lead: LeadRead) -> str:
    """Export a lead into a deterministic input_brief.md document."""
    currency_symbol = "S/" if lead.moneda == "PEN" else "$"
    lines = [
        f"# Input Brief — {lead.empresa}",
        "",
        "## 1. Datos del Cliente y Calificación",
        f"- **Lead ID:** {lead.id}",
        f"- **Nombre:** {lead.nombre}",
        f"- **Empresa / Negocio:** {lead.empresa}",
        f"- **Contacto:** {lead.contacto}",
        f"- **Tipo de proyecto:** {lead.tipo_proyecto}",
        f"- **Moneda:** {lead.moneda} ({currency_symbol})",
        f"- **Rango de presupuesto:** {lead.rango_presupuesto}",
        f"- **Plazo estimado:** {lead.plazo}",
        f"- **Puntaje automático:** {lead.puntaje}/100",
        f"- **Nivel de prioridad:** {lead.nivel_prioridad}",
        f"- **Estado comercial:** {lead.estado}",
        f"- **Fecha de registro:** {lead.created_at}",
        "",
        "## 2. Descripción del Proyecto",
        lead.descripcion.strip(),
        "",
    ]

    if lead.borrador_respuesta:
        lines.extend(
            [
                "## 3. Borrador de Respuesta Comercial",
                lead.borrador_respuesta.strip(),
                "",
            ]
        )

    return "\n".join(lines)
