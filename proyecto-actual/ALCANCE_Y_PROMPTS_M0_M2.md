# Alcance y Prompts Maestros — Proyecto Actual (Módulo 0 + Módulo 2)

> **Propósito:** Define exactamente qué construimos en este proyecto piloto de la agencia y entrega los prompts listos para ejecutar en orden desde el **Panel 1 (Orquestador)**.

---

## 1. Mapa de Alcance (Qué SÍ entra y qué queda FUERA)

- **Módulo 0 (COMPLETO — Feature Vertical 1):**
  - Formulario público web de captación y calificación de prospectos (nombre, empresa/negocio, tipo de proyecto [`landing` / `software`], rango de presupuesto, plazo, descripción y contacto WhatsApp/email).
  - Base de datos SQLite real (`data/agency.db`) con puntaje/calificación automática por reglas transparentes y estados comerciales (`Nuevo`, `Calificado`, `Propuesta`, `Cerrado`, `Descartado`).
  - Bandeja Comercial interna: listado filtrable por estado, cambio de estado en 1 clic, botón **"Generar borrador de respuesta"** (vía LLM configurado en `.env`, con fallback controlado si no hay API key) y botón **"Exportar `input_brief.md`"**.
  - Alerta opcional por webhook (`WEBHOOK_ALERT_URL`) cuando llega un nuevo lead.
- **Módulo 1 (EXCLUIDO):**
  - Analizador de reuniones/videos con resumen y Q&A citado: **ya fue desarrollado por otro compañero del equipo**. NO lo construimos; nos conectamos de forma desacoplada aceptando su texto/archivo descargado.
- **Módulo 2 (PARCIAL / DESACOPLADO — Feature Vertical 2 — `Brief-to-Blueprint`):**
  - Dos entradas hacia el mismo motor: (a) botón **"Generar Blueprint"** directo desde cualquier Lead de Módulo 0, o (b) pestaña **"Subir Brief / Resumen de Reunión"** aceptando texto pegado o carga de archivo `.md` / `.txt` / `.json`.
  - Genera determinísticamente en `output/<slug_cliente>/` exactamente **4 archivos**:
    1. `01_alcance_mvp.md` (alcance, exclusiones anti-scope-creep y criterios de aceptación).
    2. `02_sitemap_y_flujos.md` (Site Map y diagramas de flujo en sintaxis Mermaid válida).
    3. `03_design_tokens.json` (paleta, tipografía y espaciados editables en HITL).
    4. `04_engram_seed.md` (ADRs iniciales y contexto listo para inyectar en Engram).
  - Visor en interfaz para revisar los 4 archivos, editar `03_design_tokens.json` manualmente (HITL) y descargar todo en un `.zip`.
- **Exclusiones estrictas de esta versión:**
  - Cero bots de scraping de TikTok/Facebook/Instagram.
  - Cero login multi-empresa o sistemas complejos de permisos.
  - Cero transcripción o procesamiento de video/audio.

---

## 2. Arquitectura Objetivo de Carpetas del Código (A crear en Feature 1)

```text
agency-platform/
├── app/
│   ├── main.py                  # Punto de entrada FastAPI + montaje de rutas y estáticos
│   ├── config.py                # Carga segura de variables de entorno (sin hardcodear secretos)
│   ├── db/
│   │   ├── database.py          # Conexión SQLite e inicialización de esquema
│   │   └── models.py            # Modelos Pydantic y consultas SQL limpias
│   ├── services/
│   │   ├── lead_scoring.py      # Reglas deterministas de calificación de leads (Módulo 0)
│   │   ├── brief_exporter.py    # Exportador estándar a input_brief.md (Módulo 0)
│   │   ├── llm_client.py        # Cliente LLM unificado con manejo de errores y fallback
│   │   └── blueprint_engine.py  # Motor Brief-to-Blueprint de 4 archivos + ZIP (Módulo 2)
│   ├── routers/
│   │   ├── leads.py             # Endpoints y vistas de Módulo 0
│   │   └── blueprints.py        # Endpoints y vistas de Módulo 2
│   └── templates/               # Vistas HTML5 + Tailwind (4 estados UI + responsive)
├── tests/                       # Pruebas pytest (TDD obligatorio)
├── data/                        # SQLite local (ignorado en Git)
└── output/                      # Blueprints generados por cliente (ignorado en Git)
```

---

## 3. Prompts Listos para Ejecutar en Orden (Pegar en Panel 1 — Orquestador)

### Prompt #0 — Sembrar los 3 ADRs Fundacionales en Engram
```text
Lee `guia-trabajo/_para-los-agentes/REGLAS_MEMORIA_ENGRAM.md` y guarda en Engram (`mem_save`) estos 3 ADRs iniciales para el proyecto `agency-platform`:

- ADR-001 | Desacoplamiento Módulo 1 -> Módulo 2: El motor Brief-to-Blueprint (Módulo 2) NO depende del código del analizador de videos; debe aceptar cualquier archivo `.md`, `.txt` o `.json` estándar como entrada (proveniente de Módulo 0 o subido manualmente).
- ADR-002 | Alcance Módulo 0 Completo: Captación con formulario web de calificación + SQLite + bandeja comercial (`Nuevo`, `Calificado`, `Propuesta`, `Cerrado`, `Descartado`) + borrador de respuesta IA + exportación a `input_brief.md` + webhook opcional. Sin scraping de redes sociales.
- ADR-003 | Salida Determinista Módulo 2: Cada ejecución de Brief-to-Blueprint genera exactamente 4 archivos en `output/<slug_cliente>/`: `01_alcance_mvp.md`, `02_sitemap_y_flujos.md` (Mermaid), `03_design_tokens.json` y `04_engram_seed.md`, más descarga `.zip`.

Confírmame cuando los 3 ADRs estén guardados en Engram.
```

### Prompt #1 — Ingeniería Previa al Código (Compuerta HITL Obligatoria)
```text
1. CONTEXTO E INVESTIGACIÓN:
Lee únicamente `AGENTS.md`, `.env.example`, `proyecto-actual/ALCANCE_Y_PROMPTS_M0_M2.md` y recupera los `ADR-001`, `ADR-002` y `ADR-003` desde Engram.

2. TAREA (SOLO PLANIFICACIÓN — SIN CÓDIGO TODAVÍA):
Diseña la ingeniería previa de la plataforma cubriendo Módulo 0 completo y Módulo 2 parcial/desacoplado:
a) Site Map de las pantallas mínimas necesarias.
b) Diagrama de flujo en Mermaid desde que entra un Lead hasta que se descargan los 4 archivos de Blueprint.
c) Esquema exacto de tablas SQLite y contrato Markdown de `input_brief.md`.
d) Plan de delegación en Herdr (qué encomendarás al Worker Antigravity y qué auditarás con OpenCode) para ejecutar primero la Feature Vertical 1 (Módulo 0) y luego la Feature Vertical 2 (Módulo 2).

3. VERIFICACIÓN:
Si necesitas que defina algún detalle de negocio (campos exactos del formulario, reglas de puntaje de leads o proveedor LLM inicial), hazme preguntas concretas antes de cerrar el plan.

4. EXCLUSIONES:
- NO escribas código ni crees carpetas de `app/` todavía.
- NO envíes órdenes al Worker ni a OpenCode hasta que yo apruebe este plan.
```

### Prompt #2 — Ejecutar Feature Vertical 1 (Módulo 0 Completo)
*(Enviar solo después de aprobar el Prompt #1)*
```text
1. CONTEXTO E INVESTIGACIÓN:
Plan aprobado. Lee `skills/stack-guardrails.md`, `skills/backend-smoke-check.md` y `skills/design-system-enforcer.md`. Consulta `Context7` si requieres validar sintaxis moderna de FastAPI/Pydantic v2.

2. TAREA (DELEGACIÓN EN HERDR — FEATURE VERTICAL 1: MÓDULO 0 COMPLETO):
Coordina vía `hc.exe` siguiendo `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md`:
a) Encomienda al **Worker (Antigravity)** crear la arquitectura de carpetas (`app/`, `tests/`, `data/`, `output/`, `requirements.txt`) e implementar de extremo a extremo el Módulo 0 aplicando **TDD** (`pytest` primero en RED, luego implementación mínima en GREEN):
   - SQLite real + reglas de puntaje automático + estados comerciales.
   - Formulario público responsive (4 estados UI: Disponible, Cargando, Éxito, Error).
   - Bandeja comercial interna con filtro, cambio de estado, borrador de respuesta IA (con fallback limpio si falta API key) y exportación a `input_brief.md`.
   - Webhook opcional si `WEBHOOK_ALERT_URL` está definida.
b) Cuando el Worker reporte `pytest -v` en verde, encomienda a **OpenCode (Verifier)** auditar los archivos creados buscando: mocks ocultos, lecturas inseguras de `.env`, errores de SQLite o quiebres de responsive (recuerda leer su respuesta con `hc.exe read --lines 0 <id>`).
c) Si OpenCode detecta fallos reales, envíalos al Worker para corregir y re-ejecutar `pytest`.

3. VERIFICACIÓN Y CIERRE:
- Entrégame resumen de archivos creados, salida real de `pytest` y comando para levantar el servidor local (`uvicorn app.main:app --reload`).
- Guarda en Engram el resumen de 4 líneas de cierre de la Feature Vertical 1.

4. EXCLUSIONES:
- NO implementes todavía el motor Brief-to-Blueprint (Módulo 2).
- NO toques ni leas mi archivo `.env` real.
```

### Prompt #3 — Ejecutar Feature Vertical 2 (Módulo 2 Parcial / Desacoplado)
*(Recomendación: abrir sesión limpia del Orquestador tras validar Módulo 0 en navegador)*
```text
1. CONTEXTO E INVESTIGACIÓN:
Lee `AGENTS.md`, `proyecto-actual/ALCANCE_Y_PROMPTS_M0_M2.md`, `skills/backend-smoke-check.md` y `skills/frontend-qa-responsive.md`. Recupera desde Engram los `ADR-001`, `ADR-003` y el resumen de cierre de la Feature Vertical 1.

2. TAREA (DELEGACIÓN EN HERDR — FEATURE VERTICAL 2: MÓDULO 2 DESACOPLADO):
Coordina vía `hc.exe`:
a) Encomienda al **Worker (Antigravity)** implementar el módulo `Brief-to-Blueprint` con TDD:
   - Dos vías de entrada al mismo pipeline: botón "Generar Blueprint" desde cualquier Lead de Módulo 0 y formulario "Subir Brief / Resumen de Reunión" (texto pegado o archivo `.md`/`.txt`/`.json`).
   - Generación determinista de los 4 archivos en `output/<slug_cliente>/`: `01_alcance_mvp.md`, `02_sitemap_y_flujos.md` (Mermaid), `03_design_tokens.json` (JSON válido) y `04_engram_seed.md`.
   - Visor simple en interfaz para revisar los 4 archivos, editar `03_design_tokens.json` en HITL y descargar todo en `.zip`.
b) Encomienda a **OpenCode (Verifier)** auditar el manejo de errores del LLM (JSON inválido, timeouts, entradas vacías), ausencia de mocks y cumplimiento del `ADR-001` y `ADR-003`.

3. VERIFICACIÓN Y CIERRE:
- Ejecuta toda la suite `pytest -v` (Módulo 0 + Módulo 2) sin regresiones.
- Guarda en Engram el resumen de 4 líneas de cierre de la Feature Vertical 2.

4. EXCLUSIONES:
- NO construyas transcripción ni análisis de video (Módulo 1 externo).
- NO alteres el esquema de captación de Módulo 0 salvo el botón de conexión hacia Módulo 2.
