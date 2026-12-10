# Skill: Design System Enforcer (Consistencia UI y 4 Estados)

## Cuándo activar
Activar al diseñar o implementar cualquier vista HTML/Tailwind (formulario público de Fase 0, bandeja comercial o visor de Blueprints de Fase 2).

## Reglas obligatorias
1. **Consistencia visual:** Usar una paleta sobria y coherente (variables CSS o tokens de Tailwind consistentes), jerarquía tipográfica clara y espaciado uniforme.
2. **4 Estados UI obligatorios en toda acción interactiva (formularios, botones IA, carga de archivos):**
   - **Disponible:** Estado inicial claro con etiquetas y ayudas visibles.
   - **Cargando:** Indicador visual de progreso y botón deshabilitado para evitar doble envío.
   - **Éxito / Ocupado:** Confirmación explícita al usuario con el resultado o descarga lista.
   - **Error:** Mensaje humano comprensible con opción de reintentar (nunca fallos silenciosos).
3. **Prototipado previo cuando haya dudas visuales:** Si una pantalla principal requiere diseño visual más trabajado, generar 2 propuestas ligeras (o usar `/gentle-design`) para aprobación HITL antes de fijar el HTML final.
