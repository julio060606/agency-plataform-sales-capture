# Skill: Stack Guardrails (Arquitectura y Estándares)

## Cuándo activar
Activar antes de diseñar arquitectura, crear estructura de carpetas, agregar dependencias o integrar APIs externas.

## Reglas obligatorias
1. **Respetar el stack aprobado en `AGENTS.md`:** Python 3.11+, FastAPI, SQLite, Pydantic v2, HTML5 + Tailwind CSS + HTMX/JS modular, `pytest`. No introducir frameworks adicionales sin aprobación HITL.
2. **Consultar `Context7`:** Antes de usar APIs de FastAPI, Pydantic v2, SQLAlchemy o proveedores LLM, consulta `Context7` para evitar métodos obsoletos o deprecados.
3. **Principios KISS y YAGNI:** Prohibida la sobre-ingeniería (capas vacías, patrones complejos innecesarios, microservicios o autenticación multi-tenant no solicitada).
4. **Seguridad:** Jamás leer `.env` real ni hardcodear credenciales. Usar siempre variables de entorno con validación limpia al arranque.
5. **Desacoplamiento:** Mantener separada la lógica de negocio/pipelines (`app/services/`) de las rutas HTTP (`app/routers/`) y de la persistencia (`app/db/`).
