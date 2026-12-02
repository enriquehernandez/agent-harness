# Tareas Pendientes

> Inventario de funcionalidad pendiente. Las tareas en ejecución están en `tasks/actual.md`; las completadas, en `tasks/completadas.md`.
> La auditoría de los commits del 16–24 de noviembre de 2026 quedó cerrada. El inventario siguiente sale de la revisión completa del 27 de noviembre de 2026 y está ordenado por prioridad: **P0** (bloqueantes), **P1** (funcionales/estabilidad), **P2** (calidad y tooling).
> La Definition of Done (tests, cobertura, pasos en TUI y puerta de commit) está en `tasks/DEFINITION_OF_DONE.md`, con plantillas para pendiente, en curso y completada. Las tareas P0 ya traen `Prueba en TUI prevista`; el resto la añade al pasar a `tasks/actual.md`.
> Las referencias son a archivos y símbolos, nunca a números de línea: el código cambia y esas referencias se quedan obsoletas.

## P0 — Bloqueantes (seguridad e integridad de datos)

Sin tareas pendientes.

## P1 — Funcionales y estabilidad

### P1.3 Rate limiting y circuit breaker por proveedor de LLM

- **Objetivo:** evitar que un proveedor de LLM caído o sobrecargado (429/503/timeout) bloquee al agente durante minutos reintentando sin control. Añadir rate limiting por proveedor y un circuit breaker que se abra tras N fallos consecutivos y falle rápido.
- **Criterio de aceptación:** tras N errores consecutivos de un proveedor, las siguientes llamadas fallan inmediatamente con un mensaje claro sin consultar al proveedor; el circuit breaker se cierra automáticamente tras un tiempo de espera; el comportamiento es configurable por proveedor.
- **Prueba en TUI prevista:** arrancar TUI con `uv run python -m app.main`, `LLM_PROVIDER=fake`, inyectar fallos repetidos en el proveedor y verificar que el circuit breaker se abre y el agente responde sin bloquearse.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.4 Métricas de latencia en el dashboard de la TUI

- **Objetivo:** el dashboard actual muestra tokens y coste, pero no latencia. Añadir tiempo de respuesta por llamada LLM, por herramienta MCP y por hook, visible en el dashboard y en el panel de debug (F1).
- **Criterio de aceptación:** el dashboard muestra la latencia media de la última llamada LLM y de la última herramienta ejecutada; el panel F1 muestra duración por evento de hook y herramienta; los datos se registran en el log diario sin secretos.
- **Prueba en TUI prevista:** arrancar TUI con `uv run python -m app.main`, enviar un mensaje y verificar que el dashboard muestra latencia; pulsar F1 y verificar que hay eventos con duración en ms.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.5 Health checks automáticos en `/doctor`

- **Objetivo:** `/doctor` es estático y solo muestra configuración. Añadir comprobaciones activas: conectividad con servidores MCP configurados, validez del caché de precios, estado de Langfuse (si configurado), y alerta visual si algún componente no responde.
- **Criterio de aceptación:** `/doctor` ejecuta comprobaciones reales (no solo lee configuración) y muestra estado ✅/❌ por cada componente crítico; si un servidor MCP no responde, se reporta como problema crítico.
- **Prueba en TUI prevista:** arrancar TUI con `uv run python -m app.main`, ejecutar `/doctor` y verificar que muestra estado de componentes reales (no solo configuración estática).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

## P2 — Calidad, tests y tooling

### P2.5 TTL de memoria y políticas de retención

- **Objetivo:** la memoria persistente se guarda para siempre sin expiración. Añadir TTL configurable por entrada de memoria y políticas de retención (por ejemplo, borrar recuerdos mayores a N días o limitar número total de entradas).
- **Criterio de aceptación:** las entradas de memoria tienen timestamp de creación; existe un comando o configuración para establecer TTL; las entradas expiradas no se devuelven en `recall` y se limpian periódicamente.
- **Prueba en TUI prevista:** `N/A` (cambio en backend de memoria, sin superficie TUI directa más allá de `/memory`).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.6 Export/import de configuración del Harness

- **Objetivo:** se puede exportar el transcript de conversación, pero no empaquetar toda la configuración (permisos, hooks, sesiones, memoria, settings) para moverla a otro entorno o hacer backup.
- **Criterio de aceptación:** existe un comando o script que exporta toda la configuración y datos del Harness a un archivo comprimido, y otro que lo importa en un directorio limpio sin perder datos.
- **Prueba en TUI prevista:** `N/A` (cambio de utilidad de configuración, sin superficie TUI directa).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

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
