# 1. PC Nueva — Instalar Herramientas Desde Cero (Windows)

Sigue esta guía solo si la computadora no tiene instalado el stack de la agencia (**Herdr Desktop + Go + Gentle AI + Engram + agentes CLI**).

---

## Paso 1: Instalar Herdr Desktop (Obligatorio versión Desktop)
1. Descarga e instala **`Herdr-Setup-x64.exe`** desde `https://herdr.dev/download` (usa la versión Desktop, no solo terminal pura, para poder previsualizar imágenes/diseños con ~46 MB de RAM).
2. Alternativa CLI en PowerShell si falta `herdr-core` (`hc.exe`):
   ```powershell
   powershell -c "irm https://releases.herdr.dev/app/install.ps1 | iex"
   ```
3. Verifica dónde quedó `hc.exe` y agrégalo al `PATH` de usuario (recomendado):
   ```powershell
   Get-Command hc -ErrorAction SilentlyContinue
   # Si no sale nada, búscalo:
   Get-ChildItem -Path $env:LOCALAPPDATA, $env:USERPROFILE -Filter "hc.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName
   ```
   *(Ruta habitual: `C:\Users\<tu_usuario>\AppData\Local\Programs\herdr-core\hc.exe`).*

---

## Paso 2: Instalar Go (`1.24+`) y `Gentle AI`
Abre **PowerShell** y ejecuta:

```powershell
# 1. Instalar Go vía WinGet
winget install GoLang.Go --source winget

# 2. (Cierra y reabre PowerShell si `go` no responde aún) Verificar Go
go version

# 3. Instalar Gentle AI oficial
go install github.com/gentleman-programming/gentle-ai/cmd/gentle-ai@latest

# 4. Inyectar Gentle AI en tus agentes CLI (ajusta según los que tengas instalados)
gentle-ai install --agent antigravity,opencode
# Si también usas Claude Code:
# gentle-ai install --agent claude-code,opencode,antigravity --preset full-gentleman
```

> **ADVERTENCIA CRÍTICA DE CUENTAS (ANTI-BANEO):**
> - **NUNCA** conectes una cuenta de **Google / Gemini** dentro de `Gentle Shell` ni dentro de `OpenCode` (Google detecta harnesses de terceros y banea la cuenta).
> - Usa **Google / Gemini** exclusivamente en **Antigravity oficial** (con `gentle-ai` instalado).
> - Usa **OpenCode** exclusivamente con sus modelos nativos/abiertos (tampoco metas suscripciones de Claude Code en OpenCode).

---

## Paso 3: Reiniciar Windows (Obligatorio)
**Reinicia la computadora por completo** tras instalar Go y `gentle-ai` para que Windows registre correctamente el `PATH`, binarios y hooks de entorno.

---

## Paso 4: Validar la instalación tras el reinicio
Abre una nueva ventana de PowerShell y ejecuta:

```powershell
gentle-ai version
engram version
engram doctor
```

Si alguno de tus agentes CLI no detecta las herramientas MCP de Engram, vincúlalos manualmente:

```powershell
engram setup antigravity-cli
engram setup opencode
```

---

## Paso 5: Elige tu siguiente paso
Con las herramientas ya instaladas en esta PC:
- **¿Vas a crear un proyecto o cliente nuevo desde cero?** -> Ve a `guia-trabajo/2-PROYECTO-NUEVO-EMPEZAR-DE-CERO/ARRANCAR_PROYECTO_NUEVO.md`.
- **¿Clonaste un proyecto existente del equipo para continuar trabajando?** -> Ve a `guia-trabajo/3-REANUDAR-PROYECTO-EXISTENTE/REANUDAR_TRABAJO_DIARIO.md`.
