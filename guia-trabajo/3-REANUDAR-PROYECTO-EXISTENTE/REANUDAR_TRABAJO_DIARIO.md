# 3. Reanudar Proyecto Existente (Uso Diario o Tras Clonar el Repo)

Usa esta guía cada día que retomas el trabajo, después de reiniciar Windows o después de hacer `git clone` de un proyecto del equipo en otra PC.

---

## Paso 1: Si acabas de clonar el repo en otra PC (Solo la primera vez)
```powershell
git clone <url-del-repo>
cd <carpeta-del-repo>

# 1. Crear archivo .env local a partir de la plantilla (rellena tus claves reales)
Copy-Item .env.example .env

# 2. Vincular Engram si no existe .engram/config.json o importar memorias sincronizadas si aplica
engram init agency-platform
# Si el equipo sincronizó chunks de Engram en .engram/:
# engram sync --import
```

---

## Paso 2: Verificación y encendido en 1 comando (15 segundos)
Dentro de la carpeta raíz del proyecto, ejecuta:

```powershell
.\scripts\verificar-y-encender.ps1
```

Confirma que **Engram Daemon** aparece en verde (`running (pid N) on port 7437`) y que **`hc.exe`** fue detectado.

---

## Paso 3: Abrir Herdr Desktop (2 Ventanas)
Abre el `Space` del proyecto en **Herdr Desktop**:
- **Ventana 1 (Agentes):**
  - **Modo estándar (3 paneles):** `Ctrl+\` y `Ctrl+-` para abrir **2 paneles de Antigravity** (Panel 1 = Orquestador, Panel 2 = Worker) y **1 panel de OpenCode** (Panel 3 = Explorer/Verifier).
  - **Modo paralelo (4+ paneles):** Si trabajas con múltiples Workers en *worktrees*, escribe en cada panel secundario su etiqueta `READY <ROL>` (ver `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md`).
- **Ventana 2 (Servicios y Memoria):**
  - Panel izquierdo: terminal libre para `pytest` y servidor local.
  - Panel derecho: `engram tui` para vigilar memoria y ADRs.

*(Atajos útiles de Herdr: `Ctrl+\` dividir derecha | `Ctrl+-` dividir abajo | `Ctrl+W` cerrar panel | `Ctrl+Shift+Z` zoom | `Alt+Flechas` cambiar foco).*

---

## Paso 4: Despertar al Orquestador y reconectar todo (Copiar y pegar en Panel 1)

### Opción A — Reanudación estándar (3 paneles)
```text
Eres el ORQUESTADOR de este Space en Herdr.
Lee únicamente `AGENTS.md`, `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md` y recupera el contexto reciente y ADRs de este proyecto desde Engram.

Ejecuta ahora el arranque completo (modo 3 paneles):
1. Ubica `hc.exe` empezando por `Get-Command hc -ErrorAction SilentlyContinue` (y busca en rutas locales si no está en PATH).
2. Excluye tu propio `$env:HC_TERMINAL_ID`, identifica al Worker (Antigravity) y a OpenCode, y realiza el handshake de roles para que cada panel responda confirmando su rol.
3. Muéstrame: (a) tabla de IDs y roles confirmados, (b) ADRs activos en Engram, y (c) último hito completado + pendientes exactos para retomar hoy.

NO modifiques archivos ni envíes tareas de código hasta que yo te indique con qué continuar.
```

### Opción B — Reanudación escalada (4 o más paneles con Worktrees)
```text
Eres el ORQUESTADOR de este Space en Herdr.
Lee únicamente `AGENTS.md`, `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md` y recupera el contexto y ADRs desde Engram.

Ejecuta el arranque para 4+ paneles:
1. Ubica `hc.exe` empezando por `Get-Command hc -ErrorAction SilentlyContinue`.
2. Excluye tu `$env:HC_TERMINAL_ID`, lista todos los terminales con `hc.exe ls --json` y lee las etiquetas `READY <ROL>` de cada panel secundario.
3. Envía un ping de confirmación de rol a cada panel y muéstrame la tabla de IDs + Roles + Worktrees + estado pendiente en Engram. Espera mi orden antes de delegar trabajo.
```

---

## Paso 5: Rutina obligatoria antes de cerrar tu jornada
1. Dile al Panel 1 (Orquestador):
   > *"Antes de cerrar sesión, guarda en Engram el resumen de 4 líneas de lo avanzado hoy (Pedido, Qué se hizo, Qué se aprendió, Qué NO repetir) y cualquier pendiente exacto."*
2. Verifica en `engram tui` (o con `engram context agency-platform`) que el registro quedó guardado.
3. Haz `git status` / `git commit` en la Ventana 2 para no dejar trabajo sin respaldar.
