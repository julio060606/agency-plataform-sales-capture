# Skill: Frontend QA & Responsive Check

## Cuándo activar
Activar antes de cerrar cualquier feature que toque vistas HTML, CSS, JavaScript o formularios.

## Checklist de verificación obligatoria
1. **Responsive multi-dispositivo:** Verificar que no existan desbordamientos horizontales (`overflow-x`), textos cortados ni botones inaccesibles en:
   - Móvil (`390px`)
   - Tablet (`768px`)
   - Escritorio (`1440px`)
2. **Salud del navegador:** Cero errores en consola JS, cero peticiones HTTP 404/500 en recursos estáticos o endpoints al cargar la vista.
3. **Flujo real de usuario:** Probar el envío completo de formularios (campos vacíos -> validación; campos válidos -> guardado real en SQLite y reflejo inmediato en la Bandeja Comercial).
4. **Sin placeholders olvidados:** Confirmar cero texto `Lorem ipsum`, enlaces `#` muertos o botones sin acción conectada.
