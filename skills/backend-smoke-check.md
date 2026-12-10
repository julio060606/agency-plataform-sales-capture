# Skill: Backend Smoke Check (TDD y Cero Mocks)

## Cuándo activar
Activar obligatoriamente cada vez que se modifique lógica backend, esquemas de SQLite, pipelines LLM o endpoints de FastAPI.

## Checklist de verificación obligatoria
1. **Ciclo TDD (`Red -> Green -> Refactor`):**
   - Escribe primero las pruebas en `tests/` cubriendo casos felices y errores (campos faltantes, JSON mal formado, timeout LLM, BD vacía).
   - Confirma que fallan antes de implementar (`RED`) y pasan con el código mínimo limpio (`GREEN`).
2. **Conectividad real a SQLite:**
   - Verifica creación de tablas, inserción, lectura y actualización sobre SQLite real (o BD temporal de `pytest`), nunca con listas falsas en memoria en rutas de producción.
3. **Cero mocks ocultos:**
   - Audita que no queden `TODO`, `FIXME`, datos ficticios hardcodeados ni respuestas falsas silenciosas en los endpoints de producción.
   - Si falta `LLM_API_KEY`, el sistema debe informar explícitamente el modo degradado/fallback controlado, sin fingir una respuesta IA real.
4. **Evidencia ejecutable:**
   - Ejecuta `pytest -v` y reporta la salida real al Orquestador antes de marcar la tarea como completada.
