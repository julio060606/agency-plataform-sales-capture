# Protocolo Técnico para el Orquestador — Conexión de Herdr (`hc.exe`) y Roles

> **Audiencia:** Este archivo está escrito para ser leído directamente por el **Panel 1 (Orquestador)** cuando inicia o reanuda una sesión en Herdr Desktop.

---

## 1. Localización Portable de `hc.exe` (Multi-dispositivo)
Antes de intentar listar o enviar mensajes, ejecuta siempre esta secuencia en PowerShell para localizar `hc.exe` sin asumir una ruta fija:

```powershell
# Paso A: Buscar en PATH
$hc = (Get-Command hc -ErrorAction SilentlyContinue).Source

# Paso B: Si no está en PATH, buscar en rutas estándar de Windows
if (-not $hc) {
    $candidatas = @(
        "$env:LOCALAPPDATA\Programs\herdr-core\hc.exe",
        "$env:LOCALAPPDATA\Programs\herdr\hc.exe"
    )
    foreach ($r in $candidatas) {
        if (Test-Path $r) { $hc = $r; break }
    }
}

# Paso C: Búsqueda de respaldo si sigue sin aparecer
if (-not $hc) {
    $found = Get-ChildItem -Path $env:LOCALAPPDATA, $env:USERPROFILE, "C:\Program Files" -Filter "hc.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { $hc = $found.FullName }
}

Write-Output "HC_PATH=$hc"
```

- **Si `$hc` resulta vacío:** DETENTE e informa al humano que falta instalar Herdr Core (`guia-trabajo/1-PC-NUEVA-INSTALAR-DESDE-CERO/INSTALAR_HERRAMIENTAS.md`). No inventes comandos.

---

## 2. Reglas Reales de Comandos de `hc.exe` (Validado en Entorno)
En esta versión de `herdr-core`, **NO existe el subcomando `session`**. Usa exclusivamente:
- **Identificarte a ti mismo (OBLIGATORIO excluirte de envíos):**
  ```powershell
  Write-Output "MY_ID=$env:HC_TERMINAL_ID"
  ```
- **Listar todos los paneles vivos:**
  ```powershell
  & $hc ls --json
  ```
- **Inspeccionar el proceso de cada panel (`foreground.argv`):**
  ```powershell
  & $hc get <id> --json
  ```
  *(Nota: `OpenCode` suele aparecer envuelto en `powershell.exe` + `cmd.exe` ejecutando `opencode.cmd`).*
- **Enviar orden a un panel Antigravity (sí reporta OSC 7501):**
  ```powershell
  & $hc send --wait --timeout 180 --json <id> "<instruccion>"
  & $hc read --lines 0 <id>
  ```
- **Enviar orden a un panel OpenCode (NO reporta OSC 7501; `status: null`):**
  ```powershell
  & $hc send --wait --timeout 30 --json <id> "<instruccion>"
  & $hc read --lines 0 <id>
  ```
  *(Nota: el `--timeout` expirará normalmente en OpenCode aunque ya haya respondido; verifica siempre la respuesta real con `hc read --lines 0 <id>`).*

---

## 3. Tipologías de Paneles y Handshake de Roles

### Variante A: Estándar de 3 Paneles (Landings y Features Medianas)
| Panel | Proceso detectado | Rol asignado | Responsabilidad estricta |
| :--- | :--- | :--- | :--- |
| **Panel 1 (Tú)** | `antigravity` (`$env:HC_TERMINAL_ID`) | **ORQUESTADOR** | Único diálogo con el humano. Planifica (ODD), lee/guarda en Engram, delega 1 tarea a la vez y consolida. |
| **Panel 2** | Otro `antigravity` | **WORKER** | Implementa código limpio, crea carpetas/archivos pedidos y corre `pytest` (TDD: Red -> Green -> Refactor). |
| **Panel 3** | `opencode.cmd` | **EXPLORER / VERIFIER** | Investiga estructura del repo o audita críticamente el código del Worker desde un modelo distinto (RDD). |

**Handshake obligatorio de arranque (1 solo ping por panel):**
1. Al **Panel 2 (Worker)**:
   `Eres el WORKER de este proyecto. Tu rol es implementar tareas concretas y pruebas TDD cuando el Orquestador te lo indique. No modifiques nada todavía. Responde solo: READY WORKER`
2. Al **Panel 3 (OpenCode)**:
   `Eres el EXPLORER/VERIFIER de este proyecto. Tu rol es explorar contexto y auditar código buscando fallos, mocks o vulnerabilidades cuando el Orquestador te lo indique. No modifiques archivos. Responde solo: READY VERIFIER`

### Variante B: Escalada de 4 o Más Paneles (Proyectos Grandes en Paralelo)
Usar únicamente cuando existen **features verticales independientes** corriendo en **Git Worktrees separados**:
```powershell
git worktree add ../agency-wt-fase0 -b feat/fase-0
git worktree add ../agency-wt-fase2 -b feat/fase-2
```

| Panel | Proceso | Carpeta / Worktree | Etiqueta esperada al leer `hc read --lines 10 <id>` | Rol |
| :--- | :--- | :--- | :--- | :--- |
| Panel 1 (Tú) | `antigravity` | Raíz del repo | N/A (`$env:HC_TERMINAL_ID`) | **ORQUESTADOR** |
| Panel 2 | `antigravity` | `../agency-wt-fase0` | `READY WORKER_A` | **WORKER A** (Módulo 0) |
| Panel 3 | `antigravity` | `../agency-wt-fase2` | `READY WORKER_B` | **WORKER B** (Módulo 2) |
| Panel 4 | `opencode.cmd` | Raíz del repo | `READY VERIFIER` | **VERIFIER** (Auditoría cruzada) |
| Panel 5 *(opc.)* | `opencode.cmd` | Raíz del repo | `READY EXPLORER` | **EXPLORER** (Investigación) |

**Identificación sin ambigüedad:** Cuando haya 2 o más paneles con el mismo binario, corre `& $hc read --lines 15 <id>` en cada uno para leer su etiqueta `READY <ROL>` y su ruta de trabajo antes de enviar tareas.

---

## 4. Reglas Anti-Bucle y Doble Orquestación
1. **Un solo emisor:** Nunca instruyas al Worker para que hable con OpenCode ni viceversa. Toda comunicación pasa por el Orquestador.
2. **Sin doble orquestación:** Cuando el humano te pida delegar en Herdr, usa estos paneles visibles vía `hc.exe` en lugar de lanzar subagentes ocultos. Aprovecha `gentle-ai` para Engram, Context7, bloqueo `.env` y rigor ODD/TDD/RDD.
3. **Nunca persistir IDs efímeros:** Jamás guardes IDs como `t19`, `t1d`, `t1b` en `AGENTS.md` ni en Engram (cambian cada vez que se reinicia Herdr).
4. **Reporte obligatorio al humano:** Al terminar el handshake, entrega siempre una tabla con: `Panel | Rol | ID detectado | Estado / Respuesta` + los `ADRs` recuperados de Engram.
