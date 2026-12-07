# Tareas Pendientes

> Inventario de funcionalidad pendiente. Las tareas en ejecución están en `tasks/actual.md`; las completadas, en `tasks/completadas.md`.
> La auditoría de los commits del 16–24 de noviembre de 2026 quedó cerrada. El inventario siguiente sale de la revisión completa del 27 de noviembre de 2026 y está ordenado por prioridad: **P0** (bloqueantes), **P1** (funcionales/estabilidad), **P2** (calidad y tooling).
> La Definition of Done (tests, cobertura, pasos en TUI y puerta de commit) está en `tasks/DEFINITION_OF_DONE.md`, con plantillas para pendiente, en curso y completada. Las tareas P0 ya traen `Prueba en TUI prevista`; el resto la añade al pasar a `tasks/actual.md`.
> Las referencias son a archivos y símbolos, nunca a números de línea: el código cambia y esas referencias se quedan obsoletas.

## P0 — Bloqueantes (seguridad e integridad de datos)

Sin tareas pendientes.

## P1 — Funcionales y estabilidad

Sin tareas pendientes.

## P2 — Calidad, tests y tooling

### P2.7 Autenticación y roles de usuario en Permission Gate

- **Objetivo:** el Permission Gate controla herramientas pero no hay concepto de usuarios ni roles. Si varias personas comparten la TUI, no hay aislamiento ni auditoría de quién aprobó qué acción.
- **Criterio de aceptación:** el Permission Gate identifica al usuario que responde una petición de permiso; se registra en el log quién aprobó/denegó cada firma; existen roles con distintos niveles de acceso a herramientas sensibles.
- **Prueba en TUI prevista:** `N/A` (cambio de seguridad y permisos, sin superficie TUI directa más allá del modal de permisos).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.8 Benchmarking / golden set para evaluación de respuestas

- **Objetivo:** el crítico revisa coherencia de las respuestas, pero no hay forma automática de evaluar precisión factual frente a un conjunto de pruebas de referencia.
- **Criterio de aceptación:** existe un conjunto de preguntas de referencia (golden set) con respuestas esperadas; un script de evaluación compara las respuestas del agente contra el golden set y reporta aciertos/fallos.
- **Prueba en TUI prevista:** `N/A` (script de evaluación offline, sin superficie TUI).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.9 ADRs (Architecture Decision Records)

- **Objetivo:** el `PRODUCT_BLUEPRint` documenta decisiones, pero no hay ADRs formales para decisiones importantes (por ejemplo, por qué `cryptography==48.0.0`, por qué el crítico usa `A2A_REVIEWER_MODEL`, por qué `context_window` se separó de `max_output_tokens`).
- **Criterio de aceptación:** existe un directorio `docs/adr/` con documentos numerados que registran decisiones de arquitectura, contexto, alternativas consideradas y consecuencias.
- **Prueba en TUI prevista:** `N/A` (documentación, sin superficie TUI).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.
### P2.10 Export/import de configuración desde la TUI

- **Objetivo:** la utilidad de export/import de configuración existe como API (`export_harness`/`import_harness`), pero no hay una superficie en la TUI para dispararla sin usar Python manualmente.
- **Criterio de aceptación:** la TUI expone un comando para exportar la configuración a un archivo `.tar.gz` y otro flujo/comando para importarla desde un archivo, con confirmación antes de sobrescribir y mensajes claros de éxito/error; no expone secretos en el chat.
- **Prueba en TUI prevista:** 1) arrancar con `uv run python -m app.main`; 2) ejecutar el comando de exportación con una ruta de destino; 3) verificar que confirma el archivo creado; 4) ejecutar el comando de importación sobre un backup de prueba y confirmar la restauración/mensaje.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.
