# 2. Proyecto Nuevo — Empezar Desde Cero

Usa esta guía cuando vas a crear un **repositorio nuevo** (una landing, un software de cliente o un módulo interno) en una PC que ya tiene las herramientas instaladas.

---

## Paso 1: Crear carpeta, Git y proyecto Engram (2 min)
En PowerShell:

```powershell
mkdir D:\Projects\<nombre-del-proyecto>
cd D:\Projects\<nombre-del-proyecto>
git init

# Inicializar Engram para este proyecto (crea .engram/config.json)
engram init <nombre-del-proyecto>

# Encender el daemon de Engram y validar
engram run -d
engram ps
```

---

## Paso 2: Copiar la plantilla base de la agencia
Copia a la raíz de tu nuevo proyecto:
1. `AGENTS.md` (edita únicamente la sección *Contexto y Stack Aprobado* con el proyecto nuevo; mantenlo en **máximo 1 página**).
2. `.env.example` y `.gitignore` (crea tu `.env` real aparte; nunca lo subas a Git).
3. La carpeta `guia-trabajo/` completa (reutilizable tal cual).
4. La carpeta `skills/` (activa solo las **2 skills mínimas** según el tipo de proyecto: `design-system-enforcer` + `frontend-qa-responsive` para landings; `stack-guardrails` + `backend-smoke-check` para software).
5. La carpeta `scripts/verificar-y-encender.ps1`.
6. Crea `proyecto-actual/ALCANCE.md` con el problema del cliente, criterios MVP y exclusiones.

---

## Paso 3: Verificar entorno y abrir Herdr Desktop (2 min)
1. Corre el verificador rápido:
   ```powershell
   .\scripts\verificar-y-encender.ps1
   ```
2. Abre **Herdr Desktop** y crea un `Space` apuntando a la carpeta del proyecto con **2 Ventanas**:
   - **Ventana 1 (Agentes):**
     - *Estándar (3 paneles):* Panel 1 `antigravity` (Orquestador) | Panel 2 `antigravity` (Worker) | Panel 3 `opencode` (Explorer/Verifier).
     - *Proyecto grande (4+ paneles):* Crea primero los `git worktree` según `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md`.
   - **Ventana 2 (Servicios y Memoria):**
     - Panel izquierdo libre (`pytest`, servidor local, Git).
     - Panel derecho corriendo `engram tui`.

---

## Paso 4: Conectar todo desde el Panel 1 (Orquestador)
Pega esta orden en el **Panel 1 (Antigravity Orquestador)**:

```text
Lee `AGENTS.md` y `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md`.
Ejecuta el protocolo completo de arranque para 3 paneles:
1. Valida `hc.exe` empezando por `Get-Command hc -ErrorAction SilentlyContinue`.
2. Excluye tu propio `$env:HC_TERMINAL_ID`, detecta los demás paneles y haz el handshake para que cada IA responda confirmando su rol asignado.
3. Confirma conexión a Engram y muéstrame la tabla final lista. NO modifiques archivos todavía.
```

---

## Paso 5: Sembrar ADRs y hacer Ingeniería Previa (Compuerta HITL)
1. Siembra los 3–5 **ADRs iniciales** en Engram (decisiones de arquitectura y alcance innegociables) y verifica que aparezcan en `engram tui`.
2. Pide primero **Ingeniería Previa sin código** (`Site Map` + `Diagramas de Flujo Mermaid` + `Esquema de BD` + `Design Tokens`).
3. **Compuerta HITL:** Aprueba tú el plan antes de autorizar al Orquestador a delegar código al Worker.
4. Para el día siguiente de trabajo, usa ya la guía `3-REANUDAR-PROYECTO-EXISTENTE/REANUDAR_TRABAJO_DIARIO.md`.
