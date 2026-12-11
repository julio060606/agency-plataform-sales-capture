# AGENTS.md — Agency Platform (Módulo 0 + Módulo 2)

## Contexto y Stack Aprobado
Plataforma interna de agencia operada con Human-in-the-Loop (HITL) para producir landings y software en volumen:
- **Módulo 0 (Completo):** Captación comercial, calificación automática de leads (`PEN`/`USD`), PostgreSQL (Neon), bandeja comercial con historial de estado (`lead_status_history`), borrador de respuesta IA y exportación a `input_brief.md`.
- **Módulo 1 (EXCLUIDO):** Analizador de reuniones/videos (ya existe como herramienta externa del equipo). NO construirlo.
- **Módulo 2 (Parcial / Desacoplado):** Motor `Brief-to-Blueprint` que recibe cualquier `.md`, `.txt` o `.json` (desde Módulo 0 o subido manualmente) y genera 4 archivos deterministas en `output/<slug_cliente>/`.

Stack permitido:
- **Backend / Pipeline IA:** Python 3.11+, FastAPI REST JSON (`/api/v1/*`), SQLAlchemy 2.0 + `psycopg` v3 sobre PostgreSQL (Neon), Pydantic v2.
- **Frontend:** SPA en `frontend/` con React + TypeScript + Vite + Tailwind CSS.
- **Pruebas:** `pytest` (TDD obligatorio sobre BD aislada, nunca contra Neon productivo) + Playwright (UI y responsive).

## Tabla Enrutadora de Documentación (Leer SOLO el archivo pedido)
- Conectar paneles de Herdr, descubrir `hc.exe` y asignar roles -> `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md`
- Reglas de guardado, ADRs y cierre en 4 líneas en Engram -> `guia-trabajo/_para-los-agentes/REGLAS_MEMORIA_ENGRAM.md`
- Alcance detallado, ADRs semilla y prompts de este proyecto -> `proyecto-actual/ALCANCE_Y_PROMPTS_M0_M2.md`

## Mapa de Skills (Activar solo cuando corresponda)
- Cambios en arquitectura, dependencias o configuración -> leer `skills/stack-guardrails.md`
- Cambios en backend, SQLite o endpoints -> leer `skills/backend-smoke-check.md`
- Cambios en UI, estilos o componentes -> leer `skills/design-system-enforcer.md`
- Validación visual, formularios o entrega frontend -> leer `skills/frontend-qa-responsive.md`

## Reglas Innegociables (Seguridad, Contexto y Orquestación)
1. **Anti-saturación de contexto:** NO escanees ni leas de golpe carpetas completas de `.md` (`guia-trabajo/`, `skills/`, `proyecto-actual/`). Lee únicamente el archivo indicado en el prompt actual o en la tabla de arriba.
2. **Protección de secretos:** PROHIBIDO leer, imprimir, registrar en Engram o solicitar archivos `.env` reales o contraseñas. Trabaja exclusivamente con `.env.example` y nombres de variables.
3. **Orquestación en Herdr (`hc.exe`):**
   - Descubre `hc` con `Get-Command hc -ErrorAction SilentlyContinue` (o busca `hc.exe` en `AppData\Local\Programs\herdr-core\`).
   - Usa siempre `$env:HC_TERMINAL_ID` para excluirte de envíos y nunca guardes IDs efímeros (`tXX`) en archivos ni en Engram.
   - En esta versión los subcomandos son `ls`, `get`, `send`, `read` (NO `session`).
   - **Solo el Orquestador usa `hc.exe send`.** Workers y Verificadores nunca conversan entre sí (regla anti-bucle).
   - `Antigravity` reporta estado OSC 7501 (`send --wait`); `OpenCode` devuelve `status: null` y requiere siempre `hc.exe read --lines 0 <id>`.
4. **Calidad y Memoria:** Cero mocks o datos hardcodeados en rutas de producción. Consulta `Context7` antes de usar sintaxis moderna de frameworks. Al cerrar cada feature, guarda en Engram el resumen de 4 líneas (Pedido, Qué se hizo, Qué se aprendió, Qué NO repetir).
