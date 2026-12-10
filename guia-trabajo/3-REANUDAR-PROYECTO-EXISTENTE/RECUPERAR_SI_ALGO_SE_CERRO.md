# Plan de Recuperación — Si Accidentalmente Cierras una Terminal o Algo Falla

No entres en pánico si cierras un panel por error: **tu código está en Git**, **tus reglas fijas están en `AGENTS.md`** y **tus decisiones/ADRs están en Engram (SQLite)**. Lo único que muere al cerrar una terminal son los IDs temporales de Herdr (`t19`, `t1d`, `t1b`) y el texto que solo vivió en el chat.

Ubica tu caso exacto abajo y sigue los pasos:

---

## Caso 1: Cerraste por accidente al Worker (Panel 2) o a OpenCode (Panel 3)
1. En la Ventana 1 de Herdr, divide un panel nuevo (`Ctrl+\` o `Ctrl+-`) en la misma carpeta del proyecto (o en el mismo `worktree` si estabas en modo 4+ paneles).
2. Vuelve a ejecutar `antigravity` (para Worker) u `opencode` (para Verificador/Explorador).
3. **NO le expliques el proyecto al panel nuevo.**
4. Pega esto en tu **Panel 1 (Orquestador)**:
   ```text
   El panel de [Worker Antigravity / OpenCode Verificador] se cerró por accidente y acabo de abrir uno nuevo en su lugar.
   1. Usa `hc.exe ls --json` (excluyendo tu `$env:HC_TERMINAL_ID`) para detectar su nuevo ID.
   2. Envíale un ping breve asignándole su rol para que confirme que está listo.
   3. Reenvíale únicamente la última subtarea pendiente que quedó incompleta, indicando qué archivos revisar en disco para no repetir trabajo ya hecho.
   ```

---

## Caso 2: Cerraste por accidente al Orquestador (Panel 1)
1. Abre un panel nuevo en la Ventana 1 de Herdr en la raíz del proyecto y ejecuta `antigravity`.
2. Pega este prompt de rescate en el nuevo Panel 1:
   ```text
   El Orquestador anterior se cerró por accidente; tú asumes ahora el rol de ORQUESTADOR.
   1. Lee `AGENTS.md` y `guia-trabajo/_para-los-agentes/CONECTAR_HERDR_Y_ROLES.md`.
   2. Consulta Engram para recuperar todos los ADRs y el último estado registrado del proyecto, y corre `git status` / `git diff --stat` para ver qué se modificó en disco.
   3. Usa `Get-Command hc -ErrorAction SilentlyContinue` (o busca `hc.exe`), excluye tu `$env:HC_TERMINAL_ID` y reconecta los paneles que siguen abiertos (`hc.exe ls --json` + `hc.exe read --lines 15 <id>` para ver en qué estaban).
   4. Entrégame un resumen del estado actual y la tabla de paneles activos. Espera mi confirmación antes de enviar nuevas órdenes.
   ```

---

## Caso 3: Un panel llegó al ~70% de ventana de contexto (Prevención de degradación)
Cuando un agente supera el ~70% de su ventana de contexto, la compactación automática puede borrar reglas clave. **Recicla el panel antes de que compacte:**
1. Envíale este cierre al panel lleno:
   > *"Detente aquí. Guarda en Engram un resumen de 4 líneas (Pedido, Qué se hizo, Qué se aprendió, Qué NO repetir) y la lista exacta de lo que falta por hacer."*
2. Verifica en `engram tui` (Ventana 2) o con `engram context agency-platform` que la llamada `mem_save` realmente se guardó.
3. Cierra ese panel (`Ctrl+W`), abre uno limpio y aplica **Caso 1** (si era Worker/OpenCode) o **Caso 2** (si era Orquestador).

---

## Caso 4: Se cerró Herdr completo o se reinició Windows de golpe
1. Abre PowerShell en la raíz del proyecto y corre:
   ```powershell
   .\scripts\verificar-y-encender.ps1
   ```
   *(Esto vuelve a levantar `engram run -d` si se cayó con el reinicio).*
2. Abre Herdr Desktop y levanta tus paneles nuevamente (todos los IDs `tXX` serán nuevos).
3. Ejecuta el prompt de **Paso 4** en `REANUDAR_TRABAJO_DIARIO.md`.

---

## Caso 5: OpenCode se quedó "colgado" esperando respuesta en `hc.exe send`
Es comportamiento normal en esta versión: `OpenCode` no reporta señal `OSC 7501` (`status: null`), así que `hc.exe send --wait` agota el `--timeout`.
- **Solución:** Dile al Orquestador que lea la salida real de pantalla con:
  ```powershell
  & "<ruta_hc.exe>" read --lines 0 <id_opencode>
  ```
- Si en el panel visual ves que OpenCode todavía está generando texto, espera 15–20 segundos y vuelve a ejecutar `hc.exe read --lines 0 <id_opencode>`.

---

## Caso 6: Engram no responde o da error de daemon
Ejecuta en Ventana 2 (PowerShell):
```powershell
engram ps
engram restart
engram doctor
```
Si un agente no encuentra las herramientas MCP de Engram, revisa si ejecutaste `engram setup antigravity-cli` / `engram setup opencode` o `gentle-ai install --agent antigravity,opencode`.

---

## Caso 7: Engram dice `unmanaged Engram listener on port 7437 (observed owning pid N)`
Significa que otro proceso (normalmente un agente CLI anterior) ya levantó Engram sin *pidfile*. Para pasarlo a modo daemon limpio:

```powershell
# 1. Confirmar que el PID que reportó el error realmente es `engram`
Get-Process -Id <PID>

# 2. Detener ese proceso suelto (o buscarlo si cambió con: Get-Process engram)
Stop-Process -Id <PID>

# 3. Levantarlo gestionado y confirmar
engram run -d
engram ps


