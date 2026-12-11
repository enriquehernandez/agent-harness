# Tareas Pendientes

> Inventario de funcionalidad pendiente. Las tareas en ejecución están en `tasks/actual.md`; las completadas, en `tasks/completadas.md`.
> La auditoría de los commits del 16–24 de noviembre de 2026 quedó cerrada. El inventario se amplía con la **revisión de arquitectura, SOLID y patrones de diseño del 11 de diciembre de 2026** y está ordenado por prioridad: **P0** (bloqueantes: seguridad e integridad de datos), **P1** (funcionales/estabilidad), **P2** (calidad, refactor y tooling).
> La Definition of Done (tests, cobertura, pasos en TUI y puerta de commit) está en `tasks/DEFINITION_OF_DONE.md`, con plantillas para pendiente, en curso y completada. Todas las tareas traen `Prueba en TUI prevista`; se confirma al pasar a `tasks/actual.md`.
> **SDD:** las tareas de nivel medio/alto enlazan su spec con `Spec: SPEC-NNNN`; el método, los niveles y las plantillas están en `specs/README.md`. Las tareas de nivel ligero indican `Spec: N/A` con el motivo.
> Las referencias son a archivos y símbolos, nunca a números de línea: el código cambia y esas referencias se quedan obsoletas.

## Siglas

| Sigla | Significado |
|---|---|
| **SDD** | Spec-Driven Development |
| **SPEC** | Identificador de spec (`SPEC-NNNN`) |
| **CA** | Criterio de Aceptación |
| **DoD** | Definition of Done |
| **TUI** | Terminal User Interface |
| **ADR** | Architecture Decision Record |
| **MCP** | Model Context Protocol |
| **A2A** | Agent-to-Agent |

## P0 — Bloqueantes (seguridad e integridad de datos)

### P0.2 `EditFileTool` reemplaza todas las ocurrencias

- **Objetivo:** garantizar que una edición solo se aplica cuando `old_text` aparece exactamente una vez, evitando corromper archivos con texto repetido.
- **Evidencia:** `app/tools/filesystem.py`, `EditFileTool.run` usa `content.replace(old_text, new_text)` sin comprobar el número de coincidencias; el contrato habla de una edición concreta pero la semántica es global.
- **Spec:** `SPEC-0002` (`specs/0002-edit-file-unica-ocurrencia/spec.md`).
- **Criterio de aceptación:** se exige `content.count(old_text) == 1` (o se usa reemplazo acotado con validación) y se devuelve `ToolResult(success=False)` con un mensaje claro si hay 0 o varias coincidencias; tests para una, cero y varias ocurrencias.
- **Prueba en TUI prevista:** editar un archivo temporal con texto repetido y verificar que la tool rechaza la edición en vez de reemplazar todo.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P0.3 Roles de permisos sin efecto real (`OPERATOR` y `VIEWER`)

- **Objetivo:** que `UserRole` aporte una restricción real o se elimine; hoy `OPERATOR` se comporta igual que `ADMIN` y `VIEWER` solo se limita cuando la política es `ASK`.
- **Evidencia:** `app/core/harness/permissions.py`, `PermissionGate._role_allows`: `ADMIN` y `OPERATOR` devuelven `True` en todos los casos; `VIEWER` solo excluye `_SENSITIVE_TOOLS` y un `ALLOW` explícito lo salta. El rol no protege de verdad.
- **Spec:** pendiente de crear (nivel completo: seguridad).
- **Criterio de aceptación:** se documenta la matriz de roles (por tool y por política) y se implementa de forma que `VIEWER`/`OPERATOR` no puedan ejecutar tools sensibles aunque exista `ALLOW`; tests de cada rol contra `bash`, `write_file`, `edit_file` y una tool no sensible.
- **Prueba en TUI prevista:** `/permissions` con cada rol y comprobar que un `VIEWER` recibe `deny` en tools sensibles en lugar de ejecutarlas.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

## P1 — Funcionales y estabilidad

### P1.1 `metadata={...}` roto en la observación de Langfuse

- **Objetivo:** eliminar el placeholder que envía un `set` con `Ellipsis` como `metadata` a Langfuse.
- **Evidencia:** `app/core/harness/loop.py`, `AgentLoop.stream` pasa `metadata={...}` a `start_as_current_observation`; no es un `dict` y rompe la traza de la generación `agent_stream`.
- **Criterio de aceptación:** se envía un `dict` real (p. ej. `provider`, `model`, `max_iterations` o `{}`) y se añade un test que verifique el tipo/valor recibido.
- **Prueba en TUI prevista:** `/trace` con `LLM_PROVIDER=fake` y Langfuse desactivado no debe romper; con claves configuradas, la generación muestra metadata válida.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.2 Doble registro de las tools de memoria

- **Objetivo:** que las tools `memory_save`/`memory_recall` tengan una única fuente de registro.
- **Evidencia:** `app/tui/app.py` vuelve a registrar `MemorySaveTool`/`MemoryRecallTool` después de que `register_core_tools` (`app/tools/__init__.py`) ya las haya añadido; se sobrescriben en el `ToolRegistry`.
- **Criterio de aceptación:** se elimina el registro duplicado y se añade un test que verifique que cada tool de memoria aparece exactamente una vez en el esquema enviado al LLM.
- **Prueba en TUI prevista:** `/tools` lista `memory_save`/`memory_recall` una sola vez y el arranque no duplica entradas.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.3 Fuga de clientes LLM y MCP en `/reload tools`

- **Objetivo:** cerrar los clientes previos antes de re-inicializar el agente para no dejar conexiones ni procesos MCP vivos.
- **Evidencia:** `app/tui/app.py`, el camino de `/reload tools` llama a `initialize_agent()` sin invocar `close_llm` ni cerrar los `MCPClient` anteriores, aunque `close_llm` ya existe.
- **Criterio de aceptación:** el reload cierra LLM y clientes MCP previos (tolerando fallos) y se añade un test que verifique que se llamó a los cierres y que el registry nuevo queda operativo.
- **Prueba en TUI prevista:** ejecutar `/reload tools` dos veces y comprobar que no se acumulan procesos MCP y que las tools siguen respondiendo.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.4 Contrato de `BaseLLM.stream_chat` (Liskov)

- **Objetivo:** alinear el tipo declarado con lo que realmente emiten los proveedores.
- **Evidencia:** `app/core/llm/base.py` anota `stream_chat` como `AsyncIterator[str]` y lo documenta como “text only”, pero `OpenAICompatibleProvider` y `FakeLLM` emiten también `{"type": "tool_call"}` y `{"type": "usage"}`; el loop ya contempla `dict`.
- **Criterio de aceptación:** el contrato usa un tipo unión explícito (o un dataclass de chunk) y todas las implementaciones y el loop lo respetan; test de contrato que recorra los proveedores registrados.
- **Prueba en TUI prevista:** `N/A` (contrato de backend); se valida con `uv run tom test`.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.5 Unificar `AgentLoop.run()` y `AgentLoop.stream()`

- **Objetivo:** que ambos caminos compartan timeout, hooks (`UserPromptSubmit`), observabilidad y acumulación de uso, en vez de divergir.
- **Evidencia:** `app/core/harness/loop.py`: `stream()` aplica timeout, Langfuse y algunos hooks; `run()` no emite `UserPromptSubmit` ni aplica timeout/observabilidad. Misma lógica con semántica distinta.
- **Criterio de aceptación:** un único camino interno parametrizado por streaming/no-streaming, con tests que comparen hooks, timeout y resultado entre `run()` y `stream()`.
- **Prueba en TUI prevista:** ejecutar una pregunta normal y comparar `/trace` y el resultado con el camino no-streaming.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.6 A2A no agrega coste ni uso de los subagentes

- **Objetivo:** reflejar en el `LoopResult` del padre el `usage`/coste consumido por los subagentes.
- **Evidencia:** las estrategias de `app/core/harness/a2a/strategies/` ejecutan sub-loops cuyo uso no se suma al resultado del `OrchestratorTool`/loop padre; el coste reportado subestima el gasto real.
- **Criterio de aceptación:** el resultado A2A agrega `usage` y coste de todos los agentes implicados y se expone en `/cost`; test con `FakeLLM` que compare la suma esperada.
- **Prueba en TUI prevista:** lanzar una tarea A2A con `LLM_PROVIDER=fake` y comprobar que `/cost` incluye los tokens de los subagentes.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.7 `MemoryStore` incompleto y semántica de `FanoutStore`

- **Objetivo:** que el ABC declare todo lo que los consumidores usan y que `FanoutStore` cumpla lo que promete.
- **Evidencia:** `app/core/harness/memory/base.py` no declara `expire_expired` (ni `get_all`), pero `FanoutStore` los invoca sobre stores arbitrarios; además `recall`/`preamble` solo leen del `primary`, así que el `secondary` es escritura muerta para lectura.
- **Criterio de aceptación:** el ABC incluye `expire_expired` y `get_all` (o un método explícito de mantenimiento) y `FanoutStore` define y documenta su política de lectura (combinar o solo primario); tests de contrato para todos los backends.
- **Prueba en TUI prevista:** `/memory` con backend `fanout` y comprobar que guardar y recuperar es coherente con la política documentada.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.8 IO bloqueante dentro de métodos `async`

- **Objetivo:** evitar que SQLite y el modelo de embeddings bloqueen el event loop y, con él, el streaming y la TUI.
- **Evidencia:** `app/core/harness/memory/backends/sqlite.py` usa `sqlite3` síncrono y `vector.py` llama a `fastembed` de forma bloqueante dentro de métodos `async`.
- **Criterio de aceptación:** las operaciones bloqueantes se ejecutan con `asyncio.to_thread` (o un executor) y hay un test que verifique que el loop no se bloquea (latencia concurrente acotada).
- **Prueba en TUI prevista:** guardar/recuperar memoria mientras se hace streaming y comprobar que el texto sigue fluyendo sin tirones.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P1.9 El inventario de observaciones usa el comando MCP en vez del nombre

- **Objetivo:** que `mcp_servers` en `observations.json` liste los nombres de servidor, no el comando de arranque.
- **Evidencia:** `app/tools/observations.py`, `ExportObservationsTool.run` usa `client.server_params.command` para poblar `mcp_servers`.
- **Criterio de aceptación:** se registra el nombre del servidor (el mismo usado en `mcp_config.json`) y se actualiza el test del inventario.
- **Prueba en TUI prevista:** ejecutar `export_observations` y comprobar que `observations.json` muestra nombres como `git`/`fetch`.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

## P2 — Calidad, refactor y tooling

### P2.11 Tooling de calidad y seguridad en CI

- **Objetivo:** añadir análisis estático y de seguridad además de `pytest`, para cazar errores como `metadata={...}`, contratos rotos o acceso a atributos privados.
- **Evidencia:** `.github/workflows/ci.yml` solo ejecuta `uv run tom test`; no hay `ruff`, `mypy`/`pyright`, `pre-commit`, ni escaneo (`bandit`, `pip-audit`).
- **Criterio de aceptación:** `ruff` (lint+format), `mypy` o `pyright` y un escaneo de dependencias/seguridad corren en CI y en `pre-commit`; se documentan las excepciones justificadas.
- **Prueba en TUI prevista:** `N/A` (tooling); se valida con CI en verde y ejecución local de `pre-commit`.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.12 Patrón Command para los slash commands de la TUI

- **Objetivo:** sustituir el despachador `if/elif` por un `CommandRegistry` con un objeto por comando, eliminando la violación de Open/Closed.
- **Evidencia:** `app/tui/commands.py` concentra ~40 comandos en una cadena de 1.113 líneas y accede a atributos privados como `pricing._prices`.
- **Criterio de aceptación:** cada comando implementa una interfaz común (`name`, `execute(ctx)`) y se registra; añadir un comando no requiere editar el despachador. Tests por comando.
- **Prueba en TUI prevista:** recorrer los comandos principales (`/help`, `/tools`, `/cost`, `/session`, `/reload tools`) y comprobar que responden igual que antes.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.13 Dividir `PermissionGate` por responsabilidades

- **Objetivo:** separar evaluación de política, cola/broker, auditoría, persistencia y generación de diffs para cumplir SRP e ISP.
- **Evidencia:** `app/core/harness/permissions.py` mezcla en una clase de ~517 líneas seis responsabilidades y expone una interfaz ancha a TUI y subagentes.
- **Criterio de aceptación:** la lógica se reparte en componentes con interfaces estrechas (`PolicyEvaluator`, `PermissionBroker`, `AuditLog`, `DiffBuilder`) sin cambiar el comportamiento observable; tests existentes siguen en verde.
- **Prueba en TUI prevista:** flujo de permiso completo: pedir `bash`, ver diff, responder `y`/`a`/`n`, y comprobar auditoría y persistencia.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.14 Consolidar A2A: registry de estrategias y ejecución común

- **Objetivo:** eliminar el `if/elif` de selección y la duplicación de ejecución de agente entre estrategias.
- **Evidencia:** `app/core/harness/a2a/orchestrator.py` elige estrategia por cadena de condiciones; las cuatro estrategias repiten `AgentLoop`, fork de contexto y gate hijo.
- **Criterio de aceptación:** la selección usa un registry `nombre → factory` (como los proveedores LLM) y un `_run_agent` común en `A2AStrategy`; tests para cada estrategia siguen en verde.
- **Prueba en TUI prevista:** delegar con cada estrategia (`supervisor`, `sequential`, `parallel`, `swarm`) y comprobar que el resultado y los agentes son los esperados.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.15 `AppContext` / inyección de dependencias explícita

- **Objetivo:** reducir los singletons de import-time y el acoplamiento global para mejorar testabilidad y arranque.
- **Evidencia:** `app/core/config.py` (`settings` + `ensure_dirs()` al importar), `app/core/harness/hooks.py` (`hook_manager`), `app/core/harness/loop.py` (`langfuse`), `app/core/llm/circuit_breaker.py` (`circuit_breaker_registry`) y `app/core/logger.py` (`debug_collector`) son globales.
- **Criterio de aceptación:** un contexto explícito (o contenedor ligero) provee LLM, registry, memoria, permisos, pricing, hooks y sesión; sin efectos secundarios al importar; tests sin parches de módulo.
- **Prueba en TUI prevista:** arranque en un `DATA_DIR` temporal y comprobación de que se crean las carpetas sin depender del estado global.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.16 Eliminar código muerto y el camino de permisos heredado

- **Objetivo:** quitar piezas sin uso y dejar un único sistema de permisos.
- **Evidencia:** `app/tui/dashboard.py` no se importa en ningún sitio; `PermissionModal` y `App.request_permission` conviven con `PermissionBroker`/barra interactiva como camino heredado.
- **Criterio de aceptación:** se elimina `dashboard.py`, se decide y ejecuta la retirada (o justificación) de `request_permission`/`PermissionModal`, y la suite sigue en verde.
- **Prueba en TUI prevista:** flujo de permisos por la barra interactiva y `/permissions` sin usar el modal heredado.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.17 Tests de contrato de interfaces y validación de argumentos

- **Objetivo:** blindar los puertos (`BaseLLM`, `MemoryStore`, `BaseTool`, `PricingSource`) y validar tipos de argumentos de tools.
- **Evidencia:** el 100% de cobertura no detectó que `expire_expired` falta en el ABC ni que `stream_chat` incumple su tipo; los `parameters_schema` son dicts a mano sin validación en `run(**kwargs)`.
- **Criterio de aceptación:** tests de contrato que verifiquen que cada implementación cumple el ABC; validación con Pydantic (ya disponible vía `pydantic-settings`) de los argumentos de tools con errores consistentes.
- **Prueba en TUI prevista:** enviar argumentos inválidos a una tool y comprobar que devuelve `ToolResult(success=False)` con un mensaje claro.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.18 Documentar el estado real de SOLID y patrones en el blueprint

- **Objetivo:** que `PRODUCT_BLUEPRINT` refleje también las desviaciones, no solo las virtudes.
- **Evidencia:** `PRODUCT_BLUEPRINT/01_DESIGN_SYSTEM/02_patrones_diseno.md` y `01_arquitectura.md` afirman Hexagonal/SOLID sin registrar las excepciones (`commands.py`, selección A2A, roles a medias, contrato de `stream_chat`).
- **Criterio de aceptación:** se documenta qué principios se cumplen, cuáles no y por qué, con enlaces a las tareas P0/P1/P2 correspondientes.
- **Prueba en TUI prevista:** `N/A` (documentación).
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.19 Limpieza menor y DRY

- **Objetivo:** corregir defectos pequeños y duplicaciones detectadas en la revisión.
- **Evidencia:** `app/tools/shell.py` asigna `self.timeout_seconds` dos veces; `app/tui/prompt.py` usa `console.print` (contra la regla de `logger`); `BaseLLM.count_tokens` no se usa en producción; `_is_within_base_dir` está duplicado en `filesystem.py` y `documents.py`; hay ~103 cláusulas `except` que conviene auditar (silencios peligrosos); `_clean_path` hace `replace("\\", "")` de forma frágil.
- **Criterio de aceptación:** se corrigen los defectos, se extrae el helper de rutas a un único módulo, se elimina o usa `count_tokens`, y se auditan los `except` que ocultan errores (con tests donde aplique).
- **Prueba en TUI prevista:** `N/A` (limpieza de backend); se valida con `uv run tom test` y revisión de logs.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.20 Unificar la duplicación de ejecución y el reporte entre `run()`/A2A

- **Objetivo:** consolidar la lógica repetida de ejecución de agentes y reporte de resultados en un único punto, como seguimiento de P1.5 y P2.14.
- **Evidencia:** `app/core/harness/loop.py` y las estrategias A2A repiten construcción de contexto, acumulación de uso y formato de resultado.
- **Criterio de aceptación:** una sola abstracción de ejecución reutilizada por el loop y las estrategias, con tests que confirmen equivalencia de resultados y uso.
- **Prueba en TUI prevista:** comparar respuesta y coste de una misma petición por el loop y por A2A.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.22 Automatizar la validación de specs y dogfooding de SDD

- **Objetivo:** cerrar la adopción de SDD con validación automática y una skill que guíe al agente dentro del propio harness.
- **Evidencia:** la estructura (`specs/`, plantillas, constitución, ADR y blueprint) y los pilotos P0.1/P0.2 ya existen, pero no hay `spec-check` en CI/pre-commit ni skill `spec-driven-development`/comando `/spec`.
- **Spec:** pendiente de crear (nivel estándar).
- **Criterio de aceptación:** existe un test/script que valida front-matter, secciones mínimas, estado y enlace con `tasks/pendientes.md`; `uv run tom spec-check` (o equivalente) puede correr en CI; la skill `spec-driven-development` existe, está documentada y carga con `@spec-driven-development`; `/spec` crea un spec válido si se decide implementarlo.
- **Prueba en TUI prevista:** `@spec-driven-development` carga las instrucciones y `/spec` (si se implementa) genera un `spec.md` con las secciones obligatorias.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.

### P2.23 Ayuda por comando en la TUI (`/help <comando>`)

- **Objetivo:** convertir `/help` en un índice breve y añadir fichas por comando y por tema (sintaxis, opciones, efectos, ejemplo y advertencias); en particular, explicar las estrategias de `/compact`.
- **Evidencia:** `app/tui/commands.py` concentra toda la ayuda en un string único; `/compact [estrategia]` solo nombra `sliding/summarize/none` sin explicar qué conserva cada una ni que el cambio es temporal; no hay ayuda por comando ni test que impida que un comando o tema nuevo quede sin ficha.
- **Spec:** pendiente de crear (nivel estándar).
- **Diseño acordado:** índice y fichas en un módulo dedicado `app/tui/help.py` (constantes, sin IO); `handle_command` solo enruta. `/help` muestra una línea por comando y la pista `Usa /help <comando> para el detalle`.
- **Criterio de aceptación:** `/help` muestra el índice breve con todos los comandos y la pista de detalle; `/help compact` explica `summarize` (resumen con LLM, conserva `system` + últimos 4 y el safe split no corta pares `assistant`/`tool`), `sliding` (conserva `system` + últimos 6) y `none`, además de que la estrategia se restaura en `finally` y de su relación con `/verbose`; existen fichas para todos los comandos de `AVAILABLE_COMMANDS` y para los temas `skills`, `pricing`, `modes` y `shortcuts`, con un test que falla si falta alguna; `/help <desconocido>` responde con error claro y sugiere `/help`; la ayuda no vive incrustada en `handle_command`.
- **Prueba en TUI prevista:** `/help` muestra el índice; `/help compact` muestra las tres estrategias y sus diferencias; `/help skills`, `/help pricing`, `/help modes` y `/help shortcuts` muestran su tema; `/help inventado` devuelve error.
- **DoD:** ⛔ pendiente — se marca ✅ al cerrar en `tasks/completadas.md`.
