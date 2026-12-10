# Reglas Operativas de Memoria Persistente — Engram (`v3.7.2`)

## 1. Filtro de Oro (Qué SÍ vs. Qué NO guardar)
Pregúntate antes de llamar a `mem_save`:
> *"Si mañana se cierra esta terminal y abre un agente nuevo desde cero, ¿cometería un error o perdería tiempo si NO sabe esto?"*

| SÍ guardar en Engram | NO guardar en Engram |
| :--- | :--- |
| **ADRs** (decisiones de negocio o arquitectura invariantes). | Reglas estáticas del repo (ya viven en `AGENTS.md`). |
| **Cierre de feature en 4 líneas** al terminar cada hito. | Código fuente completo o planes extensos (viven en Git / `proyecto-actual/`). |
| **Trampas del entorno** descubiertas (ej. comportamiento de `OpenCode` con OSC 7501). | **IDs efímeros de Herdr** (`t19`, `t1d`, `t1b`). |
| **Errores graves a no repetir** y pendientes concretos dejados a propósito. | **Secretos, contraseñas, API Keys o archivos `.env`.** |

---

## 2. Formatos Obligatorios

### Formato de ADR
`ADR-[NNN] | [Dominio/Módulo]: [Regla clara e innegociable].`

Ejemplo:
`ADR-001 | Desacoplamiento Fase 1 -> Fase 2: El módulo Brief-to-Blueprint NO depende del analizador de videos; acepta cualquier archivo .md, .txt o .json estándar.`

### Formato de Cierre de Feature / Fin de Sesión (4 Líneas)
1. **Pedido:** Qué tarea o feature se solicitó.
2. **Hecho:** Qué se implementó concretamente (1–2 líneas).
3. **Aprendido:** Hallazgo técnico relevante.
4. **NO repetir:** Error, enfoque o trampa que debe evitarse en futuras sesiones.

---

## 3. Verificación y Comandos CLI (`engram v3.7.2`)
El agente debe confirmar explícitamente la ejecución real de la herramienta MCP (`mem_save`), no solo responder con texto. Comandos útiles para el humano en PowerShell:

```powershell
# Encender / revisar / reiniciar daemon
engram run -d
engram ps
engram restart
engram doctor

# Interfaz visual en tiempo real (abrir en Ventana 2 de Herdr)
engram tui

# Ver qué contexto heredarán las sesiones nuevas
engram context agency-platform

# Buscar un registro específico
engram search "ADR" --project agency-platform

# Guardar manualmente sin gastar tokens del agente
engram save "ADR-004" "Descripción concreta de la decisión" --project agency-platform

# Podar una observación ruidosa o errónea
engram delete <obs_id>
```
