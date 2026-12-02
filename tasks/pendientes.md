# Tareas Pendientes

> Inventario de funcionalidad pendiente. Las tareas en ejecución están en `tasks/actual.md`; las completadas, en `tasks/completadas.md`.
> La auditoría de los commits del 16–24 de noviembre de 2026 quedó cerrada. El inventario siguiente sale de la revisión completa del 27 de noviembre de 2026 y está ordenado por prioridad: **P0** (bloqueantes), **P1** (funcionales/estabilidad), **P2** (calidad y tooling).
> La Definition of Done (tests, cobertura, pasos en TUI y puerta de commit) está en `tasks/DEFINITION_OF_DONE.md`, con plantillas para pendiente, en curso y completada. Las tareas P0 ya traen `Prueba en TUI prevista`; el resto la añade al pasar a `tasks/actual.md`.
> Las referencias son a archivos y símbolos, nunca a números de línea: el código cambia y esas referencias se quedan obsoletas.

## P0 — Bloqueantes (seguridad e integridad de datos)

Sin tareas pendientes.

## P1 — Funcionales y estabilidad

### P1.1 `uv.lock` ignorado en `.gitignore` pero requerido para reproducibilidad
- **Objetivo:** resolver la contradicción en `.gitignore`: la línea 20 ignora `uv.lock`, pero las líneas 45-46 indican que debe subirse para asegurar versiones idénticas de dependencias en todos los entornos.
- **Criterio de aceptación:** `uv.lock` trackeado por git y `.gitignore` actualizado para no ignorarlo.
- **Prueba en TUI prevista:** `N/A` (cambio de configuración de repo, sin superficie TUI).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

## P2 — Calidad, tests y tooling

### P2.1 `observations.json` con nombres de tools obsoletos
- **Objetivo:** que `observations.json` use los nombres de tools reales del registry (`read_file`, `bash`, `edit_file`, etc.) en lugar de nombres MCP desfasados (`read_text_file`, `list_directory`, `read_text_file`).
- **Criterio de aceptación:** `export_observations`, `/tools` y `/skills` muestran nombres consistentes con el `ToolRegistry`.
- **Prueba en TUI prevista:** `N/A` (archivo de datos, sin superficie TUI directa).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.2 Versiones de futuro en `mcp_config.json`
- **Objetivo:** revisar que las versiones fijadas de servidores MCP (`mcp-server-git==2026.11.27`, `mcp-server-fetch==2026.11.27`) existan y sean correctas, para no romper el arranque con `uvx`.
- **Criterio de aceptación:** `uv run tom dev` arranca y registra las 35 tools MCP sin errores de versión no encontrada.
- **Prueba en TUI prevista:** `N/A` (cambio de configuración MCP, sin interacción TUI directa más allá del arranque).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.3 Atributos no inicializados en `AgentHarnessApp.__init__`
- **Objetivo:** inicializar `self.last_cost`, `self.last_usage` y `self.last_model` en `__init__` de `app/tui/app.py` para evitar `AttributeError` si se accede sin pasar antes por `stream_to_chat()`.
- **Criterio de aceptación:** los comandos `/cost` y `/trace` funcionan desde el arranque sin depender de un turno previo.
- **Prueba en TUI prevista:** arrancar TUI con `uv run python -m app.main`, ejecutar `/cost` y `/trace` sin enviar ningún mensaje previo → no lanza `AttributeError`.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.4 `prueba_textual.py` en la raíz del repositorio
- **Objetivo:** eliminar `prueba_textual.py` (archivo de prueba temporal de Textual en la raíz) que no forma parte del producto.
- **Criterio de aceptación:** `prueba_textual.py` eliminado del sistema de archivos y de git.
- **Prueba en TUI prevista:** `N/A` (limpieza de archivo suelto, sin superficie TUI).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.
