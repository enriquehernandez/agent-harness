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

### P2.10 Export/import de configuración desde la TUI

- **Objetivo:** la utilidad de export/import de configuración existe como API (`export_harness`/`import_harness`), pero no hay una superficie en la TUI para dispararla sin usar Python manualmente.
- **Criterio de aceptación:** la TUI expone un comando para exportar la configuración a un archivo `.tar.gz` y otro flujo/comando para importarla desde un archivo, con confirmación antes de sobrescribir y mensajes claros de éxito/error; no expone secretos en el chat.
- **Prueba en TUI prevista:** 1) arrancar con `uv run python -m app.main`; 2) ejecutar el comando de exportación con una ruta de destino; 3) verificar que confirma el archivo creado; 4) ejecutar el comando de importación sobre un backup de prueba y confirmar la restauración/mensaje.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.
