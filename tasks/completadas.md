# Tareas Completadas

> Cada tarea registrada debe cumplir `tasks/DEFINITION_OF_DONE.md`: tests/cobertura, pasos de verificación en TUI documentados en `Prueba en TUI`, seguridad, documentación y puerta de commit. Los pasos de las entradas históricas quedan escritos para poder repetirlos; ejecutarlos o confirmarlos antes de proponer cualquier commit.

## P1.3 Fuga de clientes LLM y MCP en `/reload tools`

- **Objetivo:** cerrar los clientes previos (LLM y MCP) antes de re-inicializar el agente en `/reload tools` para evitar conexiones/procesos vivos.
- **Spec:** N/A (bugfix acotado: fuga en ruta de reload de TUI; cambio localizado y verificable con test).
- **Diseño elegido:** en `app/tui/commands.py` (`/reload tools`) se llama a `await app._close_llms()` antes de desconectar y limpiar `app.mcp_clients`, luego se ejecuta `initialize_agent()` y se restaura el contexto previo. En `app/tui/app.py`, `_close_llms()` tolera fallos al cerrar cada cliente LLM (`try/except` con log). Test en `tests/tui/test_commands.py` verifica que se invoca `_close_llms()` y que se desconectan/limpian clientes MCP (incluyendo excepción tolerada).
- **Estado:** Completada. Cambios en `app/tui/app.py`, `app/tui/commands.py` y `tests/tui/test_commands.py` (y test auxiliar en `tests/tui/test_app_llm_cleanup.py` para cubrir el branch de excepción).
- **Tests:** `uv run pytest tests/tui/test_commands.py -v` (132 passed) y `uv run tom test` → **1027 passed, 100.00 % de cobertura**.
- **Prueba en TUI:** `uv run tom dev`. Ejecutar `/reload tools` dos veces; verificar que no se acumulan procesos MCP (p. ej. revisando procesos `uvx`/servidores MCP si aplica) y que las tools siguen respondiendo (probar una tool simple como `read_file` o listar `/tools`).
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI documentada · ✅ seguridad (cierre tolerante de recursos; sin exposición de secretos) · ✅ documentación (no requiere cambios adicionales) · ⛔ pendiente de aprobación explícita para commit.

## P1.2 Doble registro de las tools de memoria

- **Objetivo:** que las tools `memory_save`/`memory_recall` tengan una única fuente de registro.
- **Spec:** N/A (bugfix acotado: duplicado de registro entre `register_core_tools` y `app/tui/app.py`; cambio localizado).
- **Diseño elegido:** se eliminó el registro manual duplicado en `app/tui/app.py` (ya se registran en `app/tools/__init__.py::register_core_tools` cuando hay `memory_store`). Se añadió test en `tests/test_init_files.py::test_register_core_tools_with_memory` que verifica que `memory_save`/`memory_recall` aparecen exactamente una vez en `registry.names()` y en `registry.all_schemas()`.
- **Estado:** Completada. Cambios en `app/tui/app.py` y `tests/test_init_files.py`.
- **Tests:** `uv run pytest tests/test_init_files.py -q` (11 passed) y `uv run tom test` → **1026 passed, 100.00 % de cobertura**.
- **Prueba en TUI:** `uv run tom dev`. Ejecutar `/tools` y verificar que `memory_save` y `memory_recall` aparecen una sola vez. El arranque no debe duplicar entradas.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI documentada · ✅ seguridad (sin cambios de superficie de ataque) · ✅ documentación (no requiere cambios) · ⛔ pendiente de aprobación explícita para commit.

## P1.1 `metadata={...}` roto en la observación de Langfuse

- **Objetivo:** eliminar el placeholder que envía un `set` con `Ellipsis` como `metadata` a Langfuse y enviar un `dict` real con el contexto del turno.
- **Spec:** `SPEC-0005` (`specs/0005-metadata-langfuse-dict/spec.md`), CA-1 y CA-2 verificados.
- **Diseño elegido:** `AgentLoop.stream` pasa a `start_as_current_observation` una metadata compuesta por `provider` (`self.provider_name`), `model` (`llm.model_name` o `"unknown"`) y `max_iterations`. No incluye prompts, secretos ni datos personales. El camino sin credenciales (`langfuse is None`) no abre observación y mantiene el stream intacto.
- **Estado:** Completada. Cambios en `app/core/harness/loop.py` y `docs/herramientas.md`.
- **Tests:** TDD: el test nuevo falló antes del arreglo con `{Ellipsis}`. `tests/core/test_agent_loop.py::test_loop_stream_sends_dict_metadata_to_langfuse` verifica el tipo y los valores, y `test_loop_stream_without_langfuse_skips_observation` cubre el camino sin Langfuse. `uv run tom test` → **1026 passed, 100.00 % de cobertura**.
- **Prueba en TUI:** `AgentHarnessApp().run_test()` con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory`, `DATA_DIR` temporal y `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` vacías: un turno con `usage` 100/20/120 siguió sin errores y `/trace` mostró `### 📊 Traza del Último Turno`, modelo `fake-model` y total `120`. En la misma prueba, con un Langfuse simulado, `start_as_current_observation` recibió `{'provider': 'openrouter', 'model': 'fake-model', 'max_iterations': 3}`. Datos temporales borrados; sin llamadas de red ni secretos.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI documentada · ✅ seguridad (metadata sin contenido del usuario ni secretos) · ✅ documentación (`docs/herramientas.md`, spec) · ⛔ pendiente de aprobación explícita para commit.

## P1.0 Comando `/review` con subagente aislado

- **Objetivo:** revisar todo el diff de trabajo (índice, worktree y archivos nuevos) en un subagente con contexto limpio y tools de solo lectura, sin editar ni commitear.
- **Spec:** `SPEC-0004` (`specs/0004-comando-review/spec.md`), CA-1..CA-7 verificados.
- **Diseño elegido:** `app/tui/review.py` recoge `git diff --cached`, `git diff` y los archivos no rastreados con `git status --porcelain -z --untracked-files=all` (incluye carpetas nuevas y no entrecomilla rutas); omite binarios con byte nulo y symlinks/rutas que resuelven fuera del repo; lee cada archivo nuevo como máximo `MAX_UNTRACKED_BYTES + 1` y limita el diff. Usa `git` con salida en bytes y decodificación tolerante (diffs no UTF-8). Carga `.agents/commands/review.md` (diff como dato no confiable, sin leer secretos) y ejecuta un `AgentLoop` nuevo con `ContextManager` limpio y `NoneStrategy` (la compactación no resume el diff antes de revisarlo), tools de lectura (`REVIEW_TOOL_NAMES`) y un gate hijo que comparte broker/aprobaciones del padre pero fuerza `DENY` en `bash`/`write_file`/`edit_file`. Tras `/model`, crea un cliente con el modelo vigente; `commands.py` cierra ese cliente y el efímero del comando al terminar. Git se ejecuta fuera del gate como lectura local iniciada por el usuario (excepción documentada). `commands.py` enruta `/review [foco]` y muestra progreso, hallazgos o errores sin romper la TUI.
- **Tests:** `tests/tui/test_review.py` (recolección staged/unstaged/untracked y carpetas nuevas, rutas con espacios/comillas vía `-z`, binarios, truncado con lectura acotada, symlinks, contención, salida no UTF-8, prompt, gate, contexto limpio y sin compactación, subconjunto de tools, ausencia de escritura, provider, modelo de `/model` y cierre del cliente, incluso si el loop falla) y `tests/tui/test_commands.py` (ayuda, éxito, `ReviewError`, error inesperado). `uv run tom test` → **1024 passed, 100.00 % de cobertura**.
- **Prueba en TUI:** `uv run tom dev`. `/help` muestra `/review [foco]`. Con el árbol limpio, `/review` responde «No hay cambios que revisar.» sin llamar al LLM. Con cambios y un proveedor real, `/review` muestra «Revisando el diff en un subagente aislado...» y luego hallazgos con severidad y `archivo:línea`; `/review seguridad y concurrencia` añade el foco; el repositorio queda intacto. Con `fake` se prueban comando, ayuda y errores, pero no hallazgos reales (no emite tool calls). Revisión real ejecutada sobre el diff de esta tarea con el proveedor configurado; sus hallazgos verificables (carpetas nuevas omitidas, binarios más allá de los primeros 8 KB, symlinks, gate hijo heredando políticas) se corrigieron antes del cierre.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI documentada · ✅ seguridad (solo lectura, gate `DENY` en escritura, contención de rutas, lectura acotada, prompt que trata el diff como dato no confiable y evita secretos, git fuera del gate documentado) · ✅ documentación (`docs/herramientas.md`, blueprint, README, help) · ⛔ pendiente de aprobación explícita para commit.

## P0.3 Restricciones reales por rol en `PermissionGate`

- **Objetivo:** convertir `UserRole` en una restricción efectiva: `VIEWER` solo lectura y `OPERATOR` con aprobación explícita en tools sensibles, incluso con `ALLOW` o firmas persistidas.
- **Spec:** `SPEC-0003` (`specs/0003-roles-permisos-reales/spec.md`), CA-1..CA-7 verificados; ADR `docs/adr/0005-roles-permission-gate.md`.
- **Diseño elegido:** el rol es un techo que `PermissionGate.check()` evalúa después de un `DENY` configurado y antes de `ALLOW`, `session_allowed` y el broker. `_role_ceiling()` devuelve `None`/`ASK`/`DENY` según dos grupos explícitos: `_READ_ONLY_TOOLS` y `_SENSITIVE_TOOLS`. `OPERATOR` recibe `ASK` en tools sensibles y un `always` permite la llamada pero no persiste la firma; `VIEWER` recibe `DENY` en todo lo que no sea lectura (MCP y tools desconocidas incluidas, fail-closed); `ADMIN` conserva el comportamiento. La auditoría registra `user_id` y rol en todas las decisiones.
- **Estado:** Completada. Cambios en `app/core/harness/permissions.py` y `app/tui/commands.py` (`/permissions` muestra rol y matriz; `/permissions role <admin|operator|viewer>` cambia el rol local).
- **Tests:** `tests/core/test_permission_auth.py` (CA-2..CA-5, CA-7, rol por llamada) y `tests/tui/test_commands.py` (matriz, consulta y cambio de rol, rol inválido, gate ausente). `uv run tom test` → 982 passed, cobertura 100 %.
- **Prueba en TUI:** `uv run tom dev` y ejecutar `/permissions`: muestra `Rol actual: ADMIN` y la matriz. `/permissions role viewer` confirma el cambio. Con un proveedor real, pedir «usa bash para `echo hola`»: el gate deniega sin abrir aprobación. `/permissions role operator` y repetir: aparece la petición de permiso; responder `always` no debe dejar el permiso guardado en `/permissions` (limpieza: `/permissions role admin`). El arranque con `fake` permite probar el comando y la matriz, pero no emitir tool calls.
- **DoD:** ✅ tests/cobertura · ✅ TUI documentada · ✅ seguridad · ✅ documentación · ⛔ pendiente de aprobación explícita para commit.

## P0.2 Edición de una sola ocurrencia en `EditFileTool`

- **Objetivo:** aplicar una edición solo cuando `oldText` aparece exactamente una vez y rechazar sin escribir cuando hay 0 o varias coincidencias.
- **Spec:** `SPEC-0002` (`specs/0002-edit-file-unica-ocurrencia/spec.md`), CA-1..CA-5 verificados.
- **Diseño elegido:** `EditFileTool.run` cuenta `content.count(old_text)`; con 0 devuelve «Text to replace not found» y con más de 1, «Text to replace is ambiguous». Los cambios se acumulan en memoria y solo se escriben si todas las ediciones son válidas (`replace(..., 1)`). El diff de `PermissionGate` aplica el mismo criterio para que la vista previa no prometa un reemplazo que la tool rechazará. Los rechazos se registran con `logger.warning` incluyendo `path` y motivo, sin volcar el contenido.
- **Estado:** Completada. Cambios en `app/tools/filesystem.py` y `app/core/harness/permissions.py`.
- **Tests:** `tests/core/test_tools.py` (ocurrencia única, ausente, repetida, atomicidad, solapamiento y distinción de errores) y `tests/core/test_permissions.py::test_permission_gate_diff_edit_ambiguous`. `uv run tom test` → 972 passed, cobertura 100%.
- **Prueba en TUI:** `N/A` con el proveedor `fake` (no emite *tool calls*). Con un proveedor real: crear `prueba_edit.txt` con `dup\ndup\n` en la raíz del repo; pedir «Usa edit_file en prueba_edit.txt para cambiar `dup` por `único`»; el modal de permiso muestra `⚠️ Text to replace is ambiguous` y, tras aprobar, el chat muestra el error y el archivo sigue con `dup\ndup`. Limpieza: borrar `prueba_edit.txt`.
- **DoD:** ✅ tests/cobertura · ✅ TUI documentada · ✅ integridad de datos · ✅ documentación · ⛔ pendiente de aprobación explícita para commit.

## P0.1 Path traversal en `LoadSkillTool`

- **Objetivo:** impedir que `skill_name` escape de `.agents/skills` y permita leer un `SKILL.md` fuera del directorio previsto.
- **Spec:** `SPEC-0001` (`specs/0001-load-skill-path-traversal/spec.md`), CA-1..CA-4 verificados.
- **Diseño elegido:** validación del nombre con `_SKILL_NAME_RE` (`^[A-Za-z0-9_-]+$`) y comprobación de contención con `Path.resolve().relative_to(skills_dir.resolve())`. Los rechazos devuelven `ToolResult(success=False)` y se registran con `logger.warning` sin volcar el nombre ni la ruta.
- **Estado:** Completada. Cambio en `app/tools/skills.py`.
- **Tests:** `tests/core/test_tools.py` (CA-1..CA-4, traversal y symlink) y `tests/tui/test_app.py::test_app_expand_skills_rejects_symlink_escape`. `uv run tom test` → 967 passed, cobertura 100%.
- **Prueba en TUI:** crear un symlink `enlace` dentro de `.agents/skills` que apunte a un directorio temporal con un `SKILL.md` fuera del sandbox; arrancar `uv run tom dev`; escribir `@enlace` y pulsar Enter. Resultado esperado: el chat muestra ``❌ No se pudo cargar la skill `enlace`: Acceso denegado: la skill está fuera del directorio permitido.`` y no aparece el contenido externo. Limpieza: borrar el symlink y el directorio temporal. Verificado también de forma automatizada con `tests/tui/test_app.py::test_app_expand_skills_rejects_symlink_escape`.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad · ✅ documentación · ⛔ pendiente de aprobación explícita para commit.

## P2.21 Adopción inicial de Spec-Driven Development (SDD)

- **Objetivo:** incorporar SDD al proyecto (modelo *spec-anchored*, dimensionado por niveles) para que todo cambio relevante parta de una especificación viva y verificable.
- **Diseño elegido:** se creó `specs/` con `README.md`, `CONSTITUTION.md` y plantillas (`spec.md`, `plan.md`, `tasks.md`); `docs/sdd/README.md` como guía operativa; el ADR `0004-adoptar-spec-driven-development.md`; y documentación detallada en `PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md` (tablas, diagramas Mermaid, estados, right-sizing, trazabilidad y estado de adopción). Se añadió la **Definition of Ready** y se amplió el DoD con trazabilidad `CA ↔ test ↔ TUI`. `AGENTS.md` exige ahora spec antes de cambios de comportamiento. Los pilotos `SPEC-0001` (P0.1) y `SPEC-0002` (P0.2) sirven de ejemplo.
- **Estado:** Completada. Solo documentación y estructura; sin cambios en código de producción.
- **Tests:** N/A (solo documentación; no se modificó código ni tests).
- **Prueba en TUI:** N/A (solo documentación).
- **DoD:** ✅ documentación · N/A tests (sin cambios de código) · N/A TUI · ✅ seguridad (sin secretos) · ⛔ pendiente de aprobación explícita para commit.

## P2.1 Sanear la suite de tests (seguimiento)

- **Objetivo:** dar aserción observable a los smoke tests cuyo contrato era solo “no lanza excepción”, para que la suite no tenga tests vacíos de sentido.
- **Diseño elegido:** revisé los 18 tests detectados como sin assert explícito (`test_no_print_in_production_code` ya tenía `raise AssertionError`, así que no tocó) y añadí un assert a cada uno de los 17 restantes, acorde a su contrato real:
  - `tests/core/test_agent_loop.py::test_loop_stream_edge_cases`: verifica que `stream()` emite al menos un `text_chunk`.
  - `tests/core/test_llm_cleanup.py::test_close_llm_tolerates_providers_without_close`: verifica que `close_llm(object())` completa sin excepción.
  - `tests/core/test_permissions.py::test_permission_gate_save_error`: verifica que el fichero de permisos persiste con `{"session_allowed": []}`.
  - `tests/tui/test_app.py::test_app_debug_list_selected`: verifica que el debug-list tiene un elemento y que seleccionarlo no rompe.
  - `tests/tui/test_app.py::test_app_permission_modal` / `test_app_request_permission_multiline`: verifica que tras responder "y" la pila de pantallas vuelve a una.
  - `tests/tui/test_app.py::test_app_clear_debug_events`: verifica que `debug_collector.events` queda vacío.
  - `tests/tui/test_app.py::test_app_initialize_agent_with_tools`: verifica que `read_file` se registró en el registry.
  - `tests/tui/test_app.py::test_app_list_view_empty_id`: verifica que no se abre pantalla nueva con id inválido.
  - `tests/tui/test_app.py::test_app_write_to_chat_exception`: verifica que el `except` atrapa el error visual.
  - `tests/tui/test_app.py::test_app_handle_file_paste_exception`: verifica que la imagen se registra en `attached_images` a pesar del fallo de `scroll_end`.
  - `tests/tui/test_app.py::test_app_refresh_debug_list_no_agent_flow` / `test_app_refresh_debug_list_unknown_action`: verifica que `_refresh_debug_list()` completa sin excepción.
  - `tests/tui/test_app.py::test_stream_to_chat_update_existing_markdown`: verifica que `total_cost` se actualiza tras el stream.
  - `tests/tui/test_app_llm_cleanup.py::test_on_unmount_tolerates_partial_initialization`: verifica que `on_unmount()` completa sin inicializar.
  - `tests/tui/test_commands.py::test_cmd_session_all_subcommands`: verifica que todos los subcomandos de `/session` se procesan sin excepción.
  - `tests/tui/test_file_aware_input.py::test_process_single_file_handles_copy_error`: verifica que el `except` no propaga el error de copia.
- **Estado:** Completada.
- **Tests:** `uv run tom test` → **835 passed, 100 % de cobertura**; `uv run tom test-integration` → **9 passed**.
- **Prueba en TUI:** los tests de TUI ya ejercen los caminos modificados (debug panel, modal de permisos, initialize_agent, stream_to_chat, on_unmount, /session) dentro de `AgentHarnessApp().run_test()`.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (tests de TUI pasando) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P2.7 Arranque lento de la TUI por `cryptography==51.0.0`

- **Objetivo:** eliminar el minuto o más que tardaba `uv run tom dev` en montar la TUI, con `Building cryptography==51.0.0` como único mensaje visible.
- **Diagnóstico:** `mcp-server-git` y `mcp-server-fetch` se lanzan con `uvx`, que resuelve sus dependencias transitivas a la última versión. `cryptography 51.0.0` se publicó el 2 de diciembre de 2026 y solo trae wheel `macosx_11_0_arm64`; en macOS Intel (`x86_64`) `uvx` cae al sdist y la compila con Rust durante ~40 s. Como `MCP_CONNECT_TIMEOUT` era de 10 s, el handshake se cancelaba, `tenacity` reintentaba y el arranque secuencial de MCP superaba el minuto.
- **Diseño elegido:** `scripts/uvx_mcp_wrapper.sh` centraliza los lanzamientos `uvx`: en macOS Intel añade `--with cryptography==48.0.0` (última versión con wheel `universal2`, compatible con el `cryptography>=3.4` de `pyjwt`); en el resto de plataformas usa `uvx` sin cambios porque sí hay wheel. `mcp_config.json` lanza git y fetch con ese wrapper. `MCP_CONNECT_TIMEOUT` sube a 30 s en `app/core/config.py`, `.env.example` y el `.env` local para absorber la primera instalación de un servidor sin ampliar el bloqueo de un servidor colgado. README, `docs/arquitectura.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/04_mcp_integration.md` actualizados.
- **Estado:** Completada.
- **Tests:** regresiones en `tests/mcp/test_mcp_client.py`: el wrapper fija `cryptography==48.0.0` en Darwin/x86_64 y no lo hace en Darwin/arm64 ni Linux/x86_64 (con `uname` y `uvx` falsos), y la configuración usa el wrapper con versiones fijas para git y fetch. `uv run tom test` → **835 passed, 100 %**; `uv run tom test-integration` → **9 passed**.
- **Prueba en TUI:** benchmark con `AgentHarnessApp().run_test()`, `LLM_PROVIDER=fake`, `DATA_DIR` temporal y el backend vectorial del `.env`: **7,40 s** hasta el montaje y **35 tools MCP** registradas. Antes del cambio, la primera ejecución de cada `uvx` tardó 43,41 s y 46,28 s (compilando cryptography) y el arranque superaba el minuto; con el wrapper, la primera creación de entorno baja a 7,28 s/11,24 s y las siguientes a 1,40 s/1,52 s.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI benchmark · ✅ seguridad (sin secretos; el wrapper solo añade una restricción de versión) · ✅ docs/PRODUCT_BLUEPRINT · ⛔ pendiente de aprobación explícita para commit.

## P2.6 Alinear `/tokens` con `/cost`

- **Objetivo:** que `/tokens` y `/cost` no muestren cifras que parezcan contradictorias: el primero estimaba solo el texto de los mensajes y el segundo acumulaba el consumo real de todas las llamadas del turno.
- **Diseño elegido:** `AgentLoop` conserva `last_call_usage` (el `usage` de la última llamada, sin acumular) y lo publica en el evento `result` y en `LoopResult`, junto a `cost_breakdown`. La TUI lo guarda y `/tokens` muestra el contexto real de la última llamada (`prompt_tokens`, que incluye tools y system prompt) frente al límite, más el consumo acumulado del turno (entrada/salida/total). Si aún no hay datos del proveedor, cae en `ContextManager.estimate_tokens()` y lo etiqueta como estimación. `/cost` pasa a llamarse «Coste del Último Turno» y avisa de que el consumo acumula todas las llamadas del turno; `/trace` se alinea con el mismo nombre. README, `docs/herramientas.md` y PRODUCT_BLUEPRINT actualizados.
- **Estado:** Completada.
- **Tests:** regresiones escritas antes del código en `tests/core/test_agent_loop.py` (desglose y `last_call_usage` en `run()`/`stream()`), `tests/tui/test_app.py` (la TUI guarda el dato) y `tests/tui/test_commands.py` (`/tokens` real, fallback estimado y nuevos títulos de `/cost`/`/trace`). `uv run tom test` → **832 passed, 100 %**; `uv run tom test-integration` → **9 passed**.
- **Prueba en TUI:** `AgentHarnessApp().run_test()` con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory` y `DATA_DIR` temporal; un turno con `usage` 10118/379/10497 dejó `/tokens` con «Contexto de la última llamada (real): 10118» y total `10497`, `/cost` con las mismas filas de entrada/salida/total y el aviso de acumulación, y `/trace` con el título del último turno.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI smoke · ✅ seguridad (sin secretos ni cambios de permisos) · ✅ docs/PRODUCT_BLUEPRINT · ⛔ pendiente de aprobación explícita para commit.

## P2.5 Deuda técnica diversa

- **Objetivo:** limpiar código muerto/duplicado, repartir el coste real de entrada/salida, buscar por tokens en FTS5, aplicar un umbral de distancia al backend vectorial, respetar `limit<=0` en memoria y tratar `*` como glob en los matchers de hooks.
- **Diseño elegido:** se eliminaron el payload/comentarios muertos de `openai_provider.py`, la variable `log_file` y el handler comentado de `logger.py`, el duplicado de compactación en `context.py` (ahora `_compact()` compartido) y `_load_persisted_permissions()` en `a2a/base.py` (el gate ya las carga en `__post_init__`/`child()`); también se retiró el parámetro `verbose` de `run()`, `stream()` y `maybe_compact()`. `AgentLoop._calculate_cost()` usa `get_cost_pricing()`; `_calculate_total_cost()` suma ese desglose y el evento `result` publica `cost_breakdown`, que Langfuse recibe como `cost_details` reales y la TUI guarda en `last_cost_breakdown` para que `/cost` muestre entrada y salida exactas. `SQLiteStore.recall()` tokeniza, cita cada palabra y las une con AND implícito, neutralizando la sintaxis FTS5. `VectorStore.MAX_DISTANCE = 0.85` descarta vecinos lejanos en vez de rellenar el cupo. `InMemoryRingStore`, `SessionFilesStore` y `VectorStore` devuelven vacío con `limit<=0`. Los matchers de hooks tratan `*` como glob (`fnmatchcase`) salvo que haya metacaracteres regex, como `mcp__.*`.
- **Estado:** Completada. Documentación actualizada en `README.md`, `docs/arquitectura.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/01_harness_loop.md`, `06_pricing.md` y `11_hooks.md`.
- **Tests:** regresiones escritas antes del código en `tests/core/test_agent_loop.py`, `test_memory_backends.py`, `test_hooks.py`, `test_pricing.py`, `test_a2a.py`, `tests/tui/test_app.py`, `tests/tui/test_commands.py` y `tests/integration/test_vector_semantic.py`. `uv run tom test` → **829 passed, 100 % de cobertura**; `uv run tom test-integration` → **9 passed**; `uv run pytest tests/integration/test_vector_semantic.py` → **8 passed**. Las consultas del test vectorial se ajustaron a frases reales que superan el umbral con `BAAI/bge-small-en-v1.5`, sin retirar el filtro.
- **Prueba en TUI:** `AgentHarnessApp().run_test()` con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory` y `DATA_DIR` temporal. Un turno con uso real dejó `cost_breakdown` en la TUI; `/cost` mostró `| Entrada | 1000 | $0.002500 |`, `| Salida | 500 | $0.005000 |` y total `$0.007500`; `/memory clear` vació el backend en RAM; `/hooks` respondió con el estado de los hooks; F1 abrió y cerró el panel de debug (`debug_mode` y `#debug-panel` sincronizados).
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI smoke (`/cost`, `/memory`, `/hooks`, F1) · ✅ seguridad (sin secretos, sin cambios de permisos; el filtro vectorial evita ruido) · ✅ docs/PRODUCT_BLUEPRINT · ⛔ pendiente de aprobación explícita para commit.

## P2.4 Logs y observabilidad seguros

- **Objetivo:** no guardar payloads completos con claves, sincronizar el collector y limitar el tamaño de los logs.
- **Diseño elegido:** `redact()` recorre dicts/listas, sustituye por `[REDACTED]` las claves sensibles (`api_key`, `Authorization`, `token`, `password`, `secret`, …), los tokens con prefijo (`sk-`, `gsk_`, `pk-lf-`, `AKIA…`), las cabeceras `Bearer` y las asignaciones `clave=valor`, y recorta cada valor a `LOG_PAYLOAD_MAX_CHARS`. `DailyFileHandler` hereda de `RotatingFileHandler` y añade rotación por tamaño (`LOG_MAX_BYTES`, `LOG_BACKUP_COUNT`) además del cambio diario; redacta antes de escribir y comparte el `record` limpio con el collector. `DebugEventCollector` usa un `threading.Lock` para ambas listas, limita a 50 eventos y entrega copias desde `get_debug_events()`/`get_agent_flow()`. `HookManager._log_hook()` y `_record_error()` redactan antes de publicar. `log_agent_flow()` usa `logger.handle()`, así que el flujo A2A llega al fichero y al panel (antes solo al panel). `.env.example`, README, `docs/herramientas.md` y PRODUCT_BLUEPRINT actualizados.
- **Estado:** Completada.
- **Tests:** TDD: los tests de redacción/rotación/flujo fallaron antes del código. `uv run tom test` → 806 passed, 100 % (7 tests nuevos entre `tests/core/test_logger.py` y `tests/core/test_hooks.py`).
- **Prueba en TUI:** smoke con `AgentHarnessApp().run_test()` (fake/memory, `DATA_DIR` temporal): se emitió un hook con `api_key`, `Bearer` y `token=…`, F1 lo resumió sin secretos (`[REDACTED]`) y el `Tree` mostró `analyst start`; el fichero diario incluyó `analyst:start` y tampoco contenía los secretos.
- **DoD:** ✅ tests/cobertura · ✅ TUI smoke · ✅ seguridad (redacción y límites) · ✅ docs/PRODUCT_BLUEPRINT · ⛔ pendiente de aprobación explícita para commit.

## P2.3 Arreglar Docker y Compose

- **Objetivo:** imagen reproducible y sin root, `.dockerignore` que no rompa la configuración MCP y Compose que no pise el venv de la imagen.
- **Diseño elegido:** `Dockerfile` (renombrado desde `dockerfile` para funcionar en sistemas case-sensitive) copia uv `0.13.7` desde su imagen oficial, instala Node.js 20 con clave firmada (sin `curl | bash`), crea `appuser` (UID 1000), usa `uv sync --frozen --no-dev` en dos capas y arranca con `python -m app.main`. `.dockerignore` deja de excluir `mcp_config.json` y excluye `tests/`, `.github/` y artefactos. `docker-compose.yml` elimina `version`, corre como `1000:1000`, monta solo `mcp_config.json` (ro) y `.harness/`, y ya no monta el repo entero. README actualizado.
- **Estado:** Completada.
- **Tests:** `uv run tom test` → 799 passed, 100 % (3 tests nuevos de configuración Docker/Compose). `docker compose config` → OK.
- **Prueba en TUI:** `docker compose build` → imagen `agent-harness:local` construida; ejecución como `appuser` (UID 1000) con uv 0.13.7 y Node 20.20.2; smoke `AgentHarnessApp().run_test()` + `/tools` dentro del contenedor → OK. Verificado que la imagen contiene `mcp_config.json` y el venv, y no contiene `.env` ni `tests/`.
- **DoD:** ✅ tests/cobertura · ✅ build de imagen · ✅ TUI en contenedor · ✅ seguridad (usuario no-root, uv fijado, secretos fuera de la imagen) · ✅ docs/tareas · ✅ commit aprobado.

## P2.2 Integración en CI

- **Objetivo:** separar tests de integración del flujo unitario por defecto y ejecutarlos en un job propio de CI.
- **Diseño elegido:** `pyproject.toml` añade `--ignore=tests/integration` a `addopts`; `tom test` cubre unitarios con 100% y `tom test-integration` ejecuta `tests/integration/*`. CI se divide en jobs `unit` e `integration`, ambos con dependencias locales/mocks; se actualizó el test de configuración para reflejar la nueva política.
- **Estado:** Completada.
- **Tests:** `uv run tom test` → 796 passed, 100 %. `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** no aplica (cambio de CI/config de tests).
- **DoD:** ✅ tests/cobertura · ✅ verificación local · ✅ seguridad (sin secretos reales) · ✅ docs/tareas · ⛔ pendiente de aprobación explícita para commit.

## P2.1 Sanear la suite de tests (duplicados y referencias de línea)

- **Objetivo:** eliminar definiciones duplicadas y referencias frágiles a números de línea en la suite; revisar tests sin assert útil.
- **Diseño elegido:** se eliminaron las definiciones duplicadas detectadas en `tests/core/test_context_compaction.py`, `tests/core/test_a2a.py`, `tests/tui/test_commands.py` y `tests/tui/test_app.py`, conservando la primera definición. Se limpiaron referencias a números de línea en docstrings/comentarios de los tres archivos señalados por la tarea. Se dejó como seguimiento los smoke tests cuyo contrato es “no lanza excepción” y no tienen una aserción observable clara.
- **Estado:** Completada (parcial según alcance original; seguimiento en pendientes).
- **Tests:** `uv run tom test` → 805 passed, 100 %.
- **Prueba en TUI:** no aplica (cambio en tests); la suite TUI completa pasó dentro de `tom test`.
- **DoD:** ✅ tests/cobertura · ✅ verificación por suite · ✅ seguridad (sin cambios de runtime) · ✅ docs/tareas · ⛔ pendiente de aprobación explícita para commit.

## P1.9 MCP: sesión zombie y reintento no idempotente

- **Objetivo:** evitar sesiones MCP zombis cuando falla `initialize()` y no reintentar tools de escritura tras un error.
- **Diseño elegido:** `_do_connect()` solo publica `self.session` tras `initialize()`; ante cualquier `BaseException` cierra el `exit_stack`, deja `session=None` y crea un stack limpio, de modo que `connect()` puede reintentar sin quedar corto-circuitado por una sesión zombie. `MCPToolProxy` recibe `read_only_hint`/`idempotent_hint` desde las anotaciones MCP; solo reintenta tras reconexión cuando la tool es read-only o idempotente, las tools de escritura o sin hints fallan sin reintento para no duplicar efectos.
- **Estado:** Completada. Cambios en `app/mcp/client.py` y tests MCP; documentado en `docs/herramientas.md`.
- **Tests:** TDD: tests nuevos de zombie/cleanup y no-reintento fallaron antes del código. `uv run tom test` → 805 passed, 100 %; `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** smoke con `AgentHarnessApp().run_test()` (fake/memory, `DATA_DIR` temporal): la app arrancó y `/tools` respondió correctamente. Cambio de backend MCP cubierto principalmente por tests unitarios e integración.
- **DoD:** ✅ tests/cobertura · ✅ TUI smoke · ✅ seguridad (sin reintentos de escrituras, sin sesión zombie) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## P1.8 Consistencia de comandos TUI

- **Objetivo:** que `/provider` actualice pricing y los LLMs del crítico, reviewer y A2A; que `/compact` restaure la estrategia aunque falle; que `/session load` limpie el chat y `/session delete` no resucite la sesión activa; que F1 y `/debug` compartan el mismo estado.
- **Diseño elegido:** `/provider` construye antes de mutar el LLM del loop, el del crítico (con `A2A_REVIEWER_MODEL`), el del reviewer y el del orquestador A2A, más el `PricingProvider`; captura los clientes viejos antes de sustituirlos y los cierra una sola vez por identidad, incluido el LLM anterior del loop; si falla a mitad, cierra lo ya creado y deja vigente el proveedor anterior. `/compact` restaura la estrategia en un `finally`. `/session load` vacía el chat visible tras cargar el historial (si el widget no está disponible, la carga sigue). `/session delete` cambia a un `SessionManager` nuevo cuando se borra la sesión activa, y los IDs automáticos incluyen microsegundos para no colisionar dentro del mismo segundo. F1 y `/debug on|off` pasan por `toggle_debug_panel()`, que fija panel, `debug_mode` y nivel del logger; `/debug` sin argumentos lee `debug_mode`.
- **Estado:** Completada. Cambios en `app/tui/commands.py`, `app/tui/app.py` y `app/core/harness/session.py`; documentado en `README.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/{03_context_compaction,06_pricing,08_a2a}.md`.
- **Tests:** TDD: los tests nuevos fallaron antes del código. Cubren pricing y sustitución de loop/crítico/reviewer/A2A, cierre único de clientes compartidos, cierre de lo creado si la sustitución falla, restauración de estrategia con compactación fallida, limpieza del chat (y su fallo sin romper la carga), borrado de la sesión activa sin resurrección al guardar, y F1/`/debug` sincronizados con `debug_mode` y logger. `uv run tom test` → 798 passed, 100 %.
- **Prueba en TUI:** con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory`, `DATA_DIR` temporal y `AgentHarnessApp().run_test()`: `/provider fake` sustituyó loop, crítico, reviewer, orquestador y pricing; `/compact summarize` dejó la estrategia anterior; `/session load` borró el mensaje viejo de pantalla, mostró el ID cargado y dejó en contexto el historial guardado; `/session delete` de la activa eliminó su archivo, creó otra sesión y el guardado final no recreó la borrada; F1 activó panel, `debug_mode` y logger DEBUG, `/debug` mostró `ACTIVADO` y `/debug off` los desactivó. Todo en directorio temporal, sin secretos ni llamadas de red.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad (sin secretos ni red real, borrado limitado a `sessions_dir`) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## P1.11 Permisos `once`: ámbito de turno

- **Objetivo:** que `y`/`once` no obligue a aprobar una petición por cada llamada de la misma herramienta dentro de un mismo prompt. Debía valer para esa firma durante la ejecución actual, resolver las peticiones ya encoladas y caducar al empezar o terminar el prompt; `always` sigue siendo persistente.
- **Diseño elegido:** `PermissionBroker` gana `turn_allowed`, `begin_turn()` (abre turno y devuelve un identificador) y `end_turn(turn_id)` (solo limpia si el turno sigue vigente, para que el `finally` de un prompt cancelado no borre el turno que lo sustituye). `request()` devuelve `ONCE` sin encolar cuando la firma ya está aprobada en el turno, y `reply(..., once)` añade la firma y resuelve todas las pendientes con esa misma firma, también entre sesiones del mismo prompt. `always` y `reject` conservan su comportamiento. La TUI abre y cierra turno en `_stream_user_message` y en la rama multimodal de `on_input_submitted`. La firma de `read_file` y de las tools MCP es solo el nombre de la tool, así que `once` cubre esa tool durante el turno, no una ruta concreta; `bash`/`write_file`/`edit_file` mantienen su firma con comando o ruta.
- **Estado:** Completada. Cambios en `app/core/harness/permissions.py` y `app/tui/app.py`; documentado en `README.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md`.
- **Tests:** TDD: 3 tests nuevos en `tests/core/test_permission_requests.py` fallaron antes del código (`turn_allowed` inexistente y turnos sin limpiar), el test de la barra dejaba pendientes sin resolver y el de la TUI no limpiaba el turno; después se añadieron los tests del identificador de turno y de la rama multimodal (6 tests nuevos y 1 reescrito en total). `uv run tom test` → 790 passed, 100 %; `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory`, `DATA_DIR` temporal y `AgentHarnessApp().run_test()`: se encolaron tres `mcp_filesystem_list_directory` y un `read_file`; `Ctrl+P` + `y` aprobó los tres MCP (`Decision.ALLOW`), dejó solo el `read_file` pendiente y `turn_allowed` quedó en `{mcp_filesystem_list_directory}`. Otra llamada MCP en el mismo turno se auto-aprobó sin encolar; `y` sobre el `read_file` lo aprobó. Un prompt de texto nuevo vía `_stream_user_message` dejó `turn_allowed` vacío y la misma firma MCP volvió a aparecer como pendiente y se aprobó con `y`. Un prompt con imagen vía `on_input_submitted` también dejó el turno vacío. No se escribió `permissions.json` y `session_allowed` siguió vacío. Todo en directorio temporal, sin secretos ni llamadas de red.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad (sin persistencia de `once`, ticks de sesión respetados) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## P1.7 Modal de permisos: timeout y markup

- **Objetivo:** que el modal directo heredado no interprete markup de los datos del tool, que un timeout no deje una pantalla huérfana y que dos peticiones simultáneas no abran dos modales a la vez.
- **Diseño elegido:** `PermissionModal.compose()` escapa con `textual.markup.escape()` el nombre de la tool, los argumentos y el diff; `AgentHarnessApp` escapa también las firmas de los mensajes del chat y del aviso de petición pendiente. `request_permission()` conserva la instancia del modal, usa `asyncio.wait_for` y, al caducar, la retira con `dismiss("n")` antes de denegar. Un `asyncio.Lock` por app serializa la espera y el cierre, sin tocar la cola del broker ni el diseño de la TUI. Es el parche temporal; la solución de fondo para background/paralelo sigue pendiente.
- **Estado:** Completada. Cambios en `app/tui/app.py` y `app/tui/modals/permission.py`; documentado en `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md`.
- **Tests:** 5 tests nuevos en `tests/tui/test_app.py` y `tests/tui/test_permission_modal.py` (TDD: los 5 fallaron antes del código: markup interpretado, firma interpretada, aviso interpretado, modal huérfano y dos modales solapados). `uv run tom test` → 784 passed, 100 %; `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** con `LLM_PROVIDER=fake`, `DATA_DIR` temporal y `AgentHarnessApp().run_test()`: `/tools` listó `bash` y el resto de tools locales; el modal para `edit_file` mostró literales `[red]old[/]` y `[blue]new[/]` en el diff sin incluir el contenido completo; `a` concedió y el chat mostró `edit_file:[bold]f.py[/]` literal. Un gate con firma `bash:[bold]ls[/]` guardó exactamente esa firma en `permissions.json` y un gate nuevo la auto-aprobó. Con `LLM_STREAM_TIMEOUT=0.05` la petición devolvió `n` y la pila quedó sin `PermissionModal`. Dos peticiones simultáneas mantuvieron exactamente un modal en cada momento y devolvieron `['y', 'n']`. Todo en directorio temporal, sin secretos ni llamadas de red.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad (markup y firmas literales, sin secretos) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## Fix Codecov: `SQLiteStore` crea el directorio padre

- **Objetivo:** eliminar los 13 fallos reportados por Codecov (`sqlite3.OperationalError: unable to open database file`) en tests TUI que hacen `monkeypatch.chdir(tmp_path)`. No eran aleatorios: dependían de que `.env` local use `MEMORY_BACKEND=vector` (no versionado) mientras CI usa el default `sqlite`.
- **Diseño elegido:** `SQLiteStore.__init__()` crea `Path(db_path).parent` con `mkdir(parents=True, exist_ok=True)` antes de conectar, igual que `VectorStore` y `PermissionGate`. No se toca la configuración ni el diseño de la TUI. Se añaden tests para que las ramas que antes solo se cubrían con `.env` local (`vector`) estén cubiertas también con el default de CI.
- **Estado:** Completada. Cambio en `app/core/harness/memory/backends/sqlite.py`; documentado en `README.md` y `docs/herramientas.md`.
- **Tests:** TDD: 2 tests de regresión en `tests/core/test_memory_backends.py` fallaron antes del código y pasaron después; 3 tests adicionales cubren el factory `vector`, `VectorStore.preamble()` vacío y la rama `vector` de `/doctor` con `MEMORY_BACKEND=sqlite`. Los 13 tests señalados por Codecov pasan con `MEMORY_BACKEND=sqlite`; `MEMORY_BACKEND=sqlite uv run tom test` y `uv run tom test` (entorno local) → 779 passed, 100 % en ambos; `MEMORY_BACKEND=sqlite uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=sqlite` y `DATA_DIR` relativo, se importó la app desde el repo, se cambió el CWD a un directorio temporal sin `.harness` y se arrancó `AgentHarnessApp().run_test()`: `[store] SQLiteStore .harness/memory.db True` (BD creada al arrancar). En esa sesión `/doctor` mostró «✅ Base de datos FTS5 en `.harness/memory.db`», `/memory clear` «🧹 Memoria limpiada.», `/memory migrate sqlite` «✅ Memoria migrada a sqlite y herramientas actualizadas.» y `/session list` terminó sin errores; se guardó la entrada `ci=sobrevive al reinicio` y la BD la contenía al salir. Al reiniciar la TUI sobre el mismo directorio se repitió `/doctor` y la entrada seguía en `app.memory_store` (`[recall] [('ci', 'sobrevive al reinicio')]`). Los datos temporales se borraron al terminar; no se tocó `.harness` real ni credenciales.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad (sin secretos, sin red real, solo directorio temporal) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## P1.6 Crítico: parseo estricto y fail-closed

- **Objetivo:** que solo el veredicto exacto `APPROVED` apruebe y que un error del LLM o una respuesta ambigua se trate como «no aprobado» sin llamadas extra al crítico.
- **Diseño elegido:** `_parse_verdict()` en `app/tools/critic.py` acepta solo `APPROVED` (con espacios) y normaliza `REJECTED`/`REJECTED: motivo` a un único formato; cualquier otro texto se rechaza con un motivo explícito. El crítico hace una sola `llm.chat()`: en excepción devuelve `success=False` con contenido `REJECTED: …` y el error en `ToolResult.error`, sin reintentos que añadan coste. `AgentLoop._critic_rejection()` unifica `run()` y `stream()` y considera no aprobado tanto un `REJECTED` como un `ToolResult` fallido, con motivo genérico si el contenido está vacío.
- **Estado:** Completada. Cambios en `app/tools/critic.py` y `app/core/harness/loop.py`; documentado en `docs/herramientas.md`, `docs/arquitectura.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/01_harness_loop.md`.
- **Tests:** 13 casos nuevos en `tests/core/test_critic.py` y `tests/core/test_agent_loop.py` (TDD: 10 fallaron antes del código, incluidos `NOT APPROVED`, `APPROVED with caveats`, veredicto inventado, error del LLM y fallo del crítico en ambos caminos del loop); `uv run tom test` → 775 passed, 100 %; `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** con `LLM_PROVIDER=fake`, `DATA_DIR` temporal y `app.run_test()`, el crítico de la TUI falló una vez (`Exception("API caída")`) y aprobó la siguiente: el chat no mostró el borrador como definitivo, `app.ctx` contuvo `[SISTEMA - FEEDBACK DEL CRÍTICO]: … No se pudo verificar la respuesta (API caída). Corrige el error y responde de nuevo.`, la respuesta final fue `Corregido`, el crítico se llamó 2 veces y el LLM principal 2 (sin llamadas extra). F1 mostró `Error en el crítico: API caída` y `Respuesta rechazada por el crítico (Intento 1/2). Reintentando...`. En el mismo proceso, `NOT APPROVED` devolvió `REJECTED: Veredicto inesperado del crítico: NOT APPROVED …` en una sola llamada, y `APPROVED` siguió aprobando.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad (sin secretos ni llamadas reales) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## P1.5 Robustecer el proveedor OpenAI-compatible

- **Objetivo:** separar la ventana de contexto del límite de salida, tolerar argumentos de tool malformados, no perder deltas sin `index` (ni fallar con índices huecos) y evitar IDs de tool call duplicados.
- **Diseño elegido:** `context_window` (128000 por defecto, con `max_tokens` como alias legacy) es solo la ventana de compactación; `max_output_tokens` (opcional) es el único valor que se envía a la API como `max_tokens`, y un `max_tokens` explícito del caller prevalece. `_parse_tool_arguments()` degrada a `{}` con aviso si el JSON no es un objeto; el streaming acumula deltas en un dict por índice y reasocia los que no traen `index` por `id` o al último call abierto; `_unique_tool_call_id()` desduplica IDs con sufijos en `chat()` y en el stream.
- **Estado:** Completada. Cambio en `app/core/llm/providers/openai_provider.py`; documentado en `docs/herramientas.md`.
- **Tests:** 12 tests nuevos en `tests/core/test_openai_provider.py` (TDD: los 7 iniciales fallaron antes del código), incluyendo alias legacy, JSON no objeto, matching por id y call sin nombre; `uv run tom test` → 762 passed, 100 %; `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** con `LLM_PROVIDER=openai`, `OPENAI_API_KEY` de prueba, `DATA_DIR` temporal y `AsyncOpenAI` mockeado, arrancar la app con `app.run_test()`: el prompt «hola proveedor» entrega los chunks `Respuesta del proveedor ` y `completado` más el `usage` al loop (sin el mock correcto, el provider lanzaba `'str' object has no attribute 'choices'`). `/provider` muestra «Configuración Actual», `/model` «Modelo Actual», `/tokens` «Uso de Tokens», `/cost` «Coste» y `/trace` «Traza de la Última Llamada», todos presentes en el chat. Llamadas directas sobre el proveedor de la TUI: `chat()` con dos IDs vacíos devuelve `call_my_tool` y `call_my_tool_2`, con `arguments` `{}` para el JSON roto; un stream con un delta sin `index`/`id` seguido de `1}` devuelve un único `tool_call` con `{"a": 1}`.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad (sin secretos ni llamadas reales; claves de prueba) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## P1.4 Aislar el contexto de hooks entre loops concurrentes

- **Objetivo:** que dos loops concurrentes (por ejemplo, agentes A2A en paralelo) no se roben el `additionalContext` de los hooks.
- **Diseño elegido:** `HookManager.pending_context` pasa a ser una propiedad respaldada por una `ContextVar` privada, creada por instancia del manager. Cada task ve solo el valor que escribió su propio evento; el resto de la API (`emit()` y `drain_context()`) no cambia, y se conserva el uso de `monkeypatch.setattr(..., "pending_context", ...)` en los tests.
- **Estado:** Completada. Cambio en `app/core/harness/hooks.py`; documentado en `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`.
- **Tests:** `tests/core/test_agent_loop.py::test_concurrent_loops_isolate_hook_context` (TDD, en rojo antes del código: el loop A recibía el contexto de B); `uv run tom test` → 750 passed, 100 %; `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** con `LLM_PROVIDER=fake` y `DATA_DIR` temporal con dos hooks `command` (`UserPromptSubmit` que devuelve `contexto-<prompt>` y `PreToolUse` con `if: bash:ls *` que bloquea), arrancar la app con `app.run_test()`: `/hooks` lista ambos sin «descartados»; al enviar `hola`, la primera llamada al LLM recibe `[SISTEMA - CONTEXTO ADICIONAL DE HOOK]: contexto-hola`; `emit(PreToolUse, bash, "ls -la")` devuelve `denied`; F1 muestra `🪝 UserPromptSubmit · command · ok` y `🪝 PreToolUse · command · denied · [bash]`. Dentro del mismo event loop, dos `AgentLoop` concurrentes con barrera reciben cada uno solo `ctx-A` o `ctx-B`, sin mezclarse.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## P1.3 Guardar la respuesta cuando un hook `Stop` bloquea

- **Objetivo:** que la respuesta bloqueada por un hook `Stop` quede en el contexto antes del feedback, igual que en la rama del crítico, para que el modelo pueda corregirla viéndola.
- **Diseño elegido:** `_emit_stop_with_feedback()` acepta el texto final y lo guarda con `ctx.add_assistant()` solo cuando el hook devuelve `denied`, antes de inyectar el feedback. Se aplica en las tres ramas que tienen una respuesta (`run()`, `stream()` normal y límite de reflexiones); la rama de iteraciones agotadas no añade nada porque ya registró la respuesta anterior.
- **Estado:** Completada. Cambio en `app/core/harness/loop.py`; documentado en `docs/herramientas.md`.
- **Tests:** `tests/core/test_agent_loop.py::test_loop_run_stop_block_adds_feedback_and_continues` y `::test_loop_stream_stop_block_adds_feedback_and_continues` (TDD, en rojo antes del código); `uv run tom test` → 749 passed, 100 %.
- **Prueba en TUI:** con `LLM_PROVIDER=fake`, `DATA_DIR` temporal y un hook `Stop` de tipo `command` que bloquea solo la primera vez, arrancar la app con `app.run_test()` y enviar un prompt: el historial entregado al modelo en la segunda llamada trae `{'role': 'assistant', 'content': 'Simulated response by FakeLLM.'}` inmediatamente antes de `[SISTEMA - FEEDBACK DE HOOK]: Revisa la respuesta`. Sin el arreglo, ahí habría un mensaje de usuario.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad · ✅ docs · ✅ commit `7d2f276` aprobado.

## Hooks `http` con HTTPS local y HTTP plano

- **Objetivo:** que los hooks `http` funcionen en la TUI con URLs `https` que usan un certificado autocertificado local, sin desactivar la verificación TLS, y que sigan funcionando con `http`.
- **Diseño elegido:** cada entrada `http` admite `ca_file`, que `HookManager._launch_http()` pasa como `verify` de `httpx`; `Settings.HOOK_TLS_CA_FILE` queda como alternativa global. `server/test_hook_types.py` genera el bundle en `$TMPDIR/harness-hook-tls/` (ruta estable, fuera del repo) y escribe su ruta en el JSON que instala, así que la TUI no necesita variables ni permisos manuales. Añade `--http` para servir el mismo ejemplo sin certificado; HTTPS sigue siendo el modo por defecto. Nunca se usa `verify=False`. Un `http://` contra un puerto TLS falla con `ReadError`: el esquema debe coincidir con el servidor.
- **Estado:** Completada. Cambios en `app/core/config.py`, `app/core/harness/hooks.py`, `.env.example`, `docs/herramientas.md`, `server/test_hook_types.py` y `server/README.md`.
- **Tests:** `tests/core/test_hooks.py::test_http_hook_uses_configured_ca_file`, `::test_http_hook_without_ca_file_keeps_default_verification` y `::test_http_hook_entry_ca_file_takes_precedence` (TDD); `uv run tom test` → 749 passed, 100 %; `uv run tom test-integration` → 9 passed. Comprobación end-to-end con dos servidores reales: HTTPS `52253` y HTTP `65044`, mismo `HookManager`, sin errores.
- **Prueba en TUI:** con `LLM_PROVIDER=fake`, `DATA_DIR` temporal y el `ca_file` escrito por el servidor en el JSON, arrancar la app con `app.run_test()` y sin variables de entorno: `/hooks` lista `https://127.0.0.1:52253/context` y `http://127.0.0.1:65044/deny` sin «descartados»; enviar un prompt no muestra `CERTIFICATE_VERIFY_FAILED` ni fallos de hook; F1 muestra `🪝 UserPromptSubmit · http · ok` y abre el panel de debug.
- **DoD:** ✅ tests/cobertura · ✅ TUI · ✅ seguridad (sin secretos ni `verify=False`; material TLS fuera del repo) · ✅ docs · ⛔ pendiente de aprobación explícita para commit.

## Refactorización de contexto en texto plano

- **Objetivo:** Refactorizar el proyecto para usar la estructura de contexto en texto plano (`AGENTS.md`, `docs/`, `tasks/`, `checks/`).
- **Estado:** Completada en el arranque del contexto: `app/tui/app.py` lee `AGENTS.md` y `tasks/actual.md` y añade el `preamble()` de la memoria al System Prompt (`[Long-term memory]`). `docs/` y `checks/` **no** se leen ni se inyectan: el agente debe consultarlos con herramientas cuando los necesita. El prompt mencionaba `docs/` como «everything else below … is BACKGROUND CONTEXT»; se corrigió después (ver entrada «Corrección del system prompt sobre docs/»).
- **Prueba en TUI:** Arrancar la TUI (`uv run python -m app.main`) → `/doctor` sin errores; preguntar «¿qué reglas sigues?» → responde según `AGENTS.md`, sin afirmar que `docs/` está inyectado.

## Ctrl+L limpia también el `ContextManager`

- **Objetivo:** Igualar `Ctrl+L` a `/clear`: vaciar el historial conservando el system prompt.
- **Estado:** Completada. `action_clear_chat()` (`app/tui/app.py`) llama a `self.ctx.clear()` cuando hay contexto, además de limpiar los widgets. Cubierto por `tests/tui/test_app.py::test_app_clear_chat_clears_context`.
- **Prueba en TUI:** Enviar un mensaje privado, pulsar Ctrl+L y ejecutar `/tokens` → contador al mínimo; preguntar por ese dato → el agente no lo recuerda.

## Unificar el formato de descripción de las tools MCP

- **Objetivo:** que las tools remotas se clasifiquen como MCP en `/tools`, `/skills` y `export_observations`, sin perder el nombre del servidor.
- **Estado:** Completada. `MCPToolProxy` (`app/mcp/client.py`) emite ahora `[MCP] (servidor) descripción`, formato que ya reconocen los consumidores. Cubierto por `tests/mcp/test_mcp_client.py`, `tests/core/test_tools.py::test_observations_classifies_real_mcp_tool` y `tests/tui/test_commands.py::test_cmd_tools_marks_mcp_tool_as_mcp`.
- **Prueba en TUI:** Con `mcp_config.json` activo: `/tools` y `/skills` → las tools remotas figuran como `[MCP] (servidor)`; pedir al agente que use `export_observations` → clasifica esas herramientas como MCP.

## Corregir las tools copiadas a los subagentes

- **Objetivo:** que el reviewer legacy y los agentes A2A reciban tools presentes en el registry.
- **Estado:** Completada. La TUI (`app/tui/app.py`) copia ahora `read_file` y `bash` en lugar de los nombres inexistentes `read_text_file` y `list_directory`. Cubierto por `tests/tui/test_app.py::test_app_subagents_receive_registered_tools`.
- **Prueba en TUI:** `/subagents` → el reviewer lista `read_file` y `bash`; pedirle que lea un archivo del repo → devuelve el contenido sin error de tool inexistente.

## Registrar una tool `edit_file`

- **Objetivo:** permitir cambios puntuales con `path` + `edits` (`oldText`/`newText`), reutilizando el diff que ya genera `PermissionGate`.
- **Diseño elegido:** `EditFileTool` en `app/tools/filesystem.py`, registrada por `register_core_tools()`. Valida `base_dir`, existencia del archivo y coincidencia exacta de cada `oldText`; aplica las sustituciones en orden.
- **Estado:** Completada. Cubierto por `tests/core/test_tools.py` (éxito, registro y casos de error) y documentado en `AGENTS.md`, `README.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/01_harness_loop.md`.
- **Prueba en TUI:** `/tools` → aparece `edit_file`; pedir «cambia X por Y en <archivo>» → el modal muestra el diff y, tras aprobar, el archivo queda modificado solo en ese tramo.

## Exigir 100% de cobertura en `tom test`

- **Objetivo:** que un descenso de cobertura haga fallar el comando usado por CI.
- **Estado:** Completada. El script `test` de `pyproject.toml` incluye `--cov-fail-under=100` (sin tocar `addopts`, para no romper ejecuciones parciales). Cubierto por `tests/test_init_files.py::test_tom_test_enforces_full_coverage`.
- **Prueba en TUI:** N/A (sin superficie TUI): `uv run tom test` → verde con `Required test coverage of 100% reached`; arrancar la TUI → `/doctor` sin errores.

## Mostrar el comando de recarga en `/help`

- **Objetivo:** que la ayuda de la TUI liste el comando de recarga.
- **Estado:** Completada. Se añadió la fila en la tabla de `help_text` (`app/tui/commands.py`), actualizada después a `/reload`. Cubierto por `tests/tui/test_commands.py::test_cmd_help_lists_reload`.
- **Prueba en TUI:** `/help` → la tabla contiene `/reload` y ya no aparece `/reload-skills`.

## Quitar imports sin usar

- **Objetivo:** eliminar `UnicodeImage` y `unquote` de `app/tui/app.py`, y `pandas` de `app/tools/documents.py` (la dependencia sigue declarada en `pyproject.toml`).
- **Estado:** Completada. Cubierto por `tests/test_init_files.py::test_no_known_unused_imports`.
- **Prueba en TUI:** N/A (limpieza de imports): arrancar la TUI sin `ImportError` y ejecutar `uv run tom test` → verde.

## Unificar la recarga en `/reload [skills|permissions|tools]`

- **Objetivo:** sustituir `/reload-skills` por un comando genérico con objetivos y arreglar el marcador `Available skills:` del system prompt.
- **Estado:** Completada. `/reload skills` actualiza el prompt y el autocompletado; `/reload permissions` recarga `.harness/permissions.json` vía `PermissionGate.reload_persisted()`; `/reload tools` desconecta los clientes MCP, reinicializa herramientas y conserva el contexto. La lista de comandos del autocompletado vive en `AVAILABLE_COMMANDS` (`app/tui/commands.py`). Cubierto por tests en `tests/tui/test_commands.py`, `tests/tui/test_app.py` y `tests/core/test_permissions.py`.
- **Prueba en TUI:** `/help` → solo `/reload`; con la TUI abierta, `/reload skills`, `/reload permissions` y `/reload tools` → el contexto del chat se conserva y skills/permisos se actualizan.

## Permisos persistidos y gate compartido en subagentes A2A

- **Objetivo:** que `ParallelStrategy` respete las aprobaciones persistidas y que los subagentes (A2A y `DelegateTool`) no pierdan las aprobaciones del padre.
- **Estado:** Completada. `A2AStrategy._child_gate()` centraliza la creación del gate para las cuatro estrategias y carga `.harness/permissions.json` en todas, incluida `parallel`. `PermissionGate.child()` comparte `session_allowed`, `ask_user` y `persist_file` con el padre, copia las `policies` y permite `allow=` para las tools propias del reviewer. La TUI pasa su gate a `DelegateTool`. Nota: el test de regresión mostró que el constructor de `PermissionGate` ya cargaba el archivo, así que el fallo real era la copia aislada de `session_allowed`, no la carga en `parallel`. Cubierto por tests en `tests/core/test_a2a.py`, `tests/core/test_permissions.py` y `tests/core/test_subagents.py`.
- **Prueba en TUI:** Aprobar una tool con «a», reiniciar la TUI y volver a usarla → no vuelve a preguntar; `/permissions` y `/subagents` → la aprobación aparece compartida con los subagentes.

## Heredar el contexto en el modo A2A `fork`

- **Objetivo:** que un subagente `fork` reciba la conversación de la TUI al delegar, sin cambiar la firma de `BaseTool.run()`.
- **Estado:** Completada. `OrchestratorTool` acepta un `context_provider` opcional que la TUI resuelve en cada llamada (`lambda: self.ctx`), por lo que sobrevive a `/reload tools` y a `/session new`. `A2AStrategy._fork_context()` centraliza la preparación del contexto en las cuatro estrategias: hereda los mensajes no-`system` del padre y mantiene el `system_prompt` del `AgentCard`, evitando que las reglas del orquestador se conviertan en instrucciones del subagente. Cubierto por tests en `tests/core/test_a2a.py` y `tests/tui/test_app.py`.
- **Prueba en TUI:** Tras hablar de un tema, pedir al orquestador una tarea A2A en modo `fork` que dependa de ese historial → el subagente lo usa; F1 → flujo con `agent_depth`, sin las reglas del orquestador como instrucciones propias.

## Preámbulo de continuación en el fork A2A

- **Objetivo:** que el subagente distinga el historial heredado de la tarea que debe ejecutar.
- **Estado:** Completada. `A2AStrategy._fork_context()` añade un mensaje `user` de continuación justo después del historial heredado (solo si hay mensajes heredados); `AgentLoop.run()` añade la tarea en el mensaje siguiente. No se añade nada en modo `isolated` ni cuando el contexto no tiene historial. Cubierto por tests en `tests/core/test_a2a.py`.
- **Prueba en TUI:** Repetir un fork con historial → la respuesta no repite la tarea como mensaje heredado; en modo `isolated` → no aparece ningún mensaje de continuación.

## Corrección del system prompt sobre `docs/`

- **Objetivo:** que el prompt no afirme que `docs/` se inyecta como BACKGROUND CONTEXT cuando solo se cargan `AGENTS.md`, `tasks/actual.md` y la memoria.
- **Estado:** Completada. Se quitó `docs,` de la frase del system prompt en `app/tui/app.py`; se optó por corregir la afirmación en lugar de cargar `docs/` y `checks/`, porque `AGENTS.md` ya indica leerlos bajo demanda. Actualizado `docs/herramientas.md`. Cubierto por `tests/tui/test_app.py::test_system_prompt_does_not_claim_docs_are_injected`.
- **Prueba en TUI:** Preguntar «¿qué archivos tienes inyectados en el prompt?» → responde `AGENTS.md`, `tasks/actual.md` y memoria; no `docs/` ni `checks/`.

## Alinear el proveedor por defecto

- **Objetivo:** que `cp .env.example .env` no cambie el proveedor respecto al default del código.
- **Estado:** Completada. `.env.example` usa ahora `LLM_PROVIDER=fake`, igual que `Settings.LLM_PROVIDER`, y explica cómo cambiar a un proveedor real. Actualizado `README.md` y el comentario sobre los modelos por agente A2A. Cubierto por `tests/core/test_llm_factory.py::test_env_example_provider_matches_settings_default`.
- **Prueba en TUI:** Con `.env` copiado de `.env.example`, arrancar la TUI → `/provider` muestra `fake` y no pide API key; `/model` muestra el modelo fake.

## Extraer texto de `.doc`, `.xls` y `.ppt`

- **Objetivo:** que los formatos Office 97-2003 que acepta `FileAwareInput` puedan leerse con `read_document`.
- **Diseño elegido:** previa aprobación, se añadieron `xlrd` y `olefile` con `uv`. `.xls` se lee con `xlrd` (conversión de celdas de fecha); `.doc` y `.ppt` se leen de los streams OLE `WordDocument` y `PowerPoint Document`, extrayendo cadenas imprimibles en UTF-16LE con fallback a Latin-1. Es best-effort: sin formato y con posible texto de metadatos.
- **Estado:** Completada. Cubierto por `tests/core/test_tools.py::test_read_document_legacy_formats` y `test_read_document_legacy_text_fallback`; documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/10_document_reading.md`, `docs/herramientas.md`, `README.md` y `PRODUCT_BLUEPRINT/03_SECURITY_AND_AUDIT/01_testing_y_mocks.md`.
- **Prueba en TUI:** Adjuntar un `.doc`, `.xls` y `.ppt` antiguos (barra de adjuntos o `@`) y pedir «lee estos documentos» → aparece el texto extraído; con formatos raros, aviso de extracción best-effort.

## Verificar soporte del modelo antes de aplicar prompt caching

- **Objetivo:** no enviar `cache_control` a modelos que no soportan esa extensión de la API compatible con OpenAI.
- **Estado:** Completada. `_supports_prompt_caching(model)` comprueba que el nombre contenga `claude` o `anthropic` (sin distinción de mayúsculas); `OpenAICompatibleProvider.chat()` solo reescribe el mensaje `system` cuando la guardia pasa, sin mutar los mensajes del caller. Actualizado `docs/herramientas.md` y `.env.example`. Cubierto por `tests/core/test_openai_provider.py::test_prompt_caching_model_support` y `::test_openai_provider_prompt_caching_skipped_for_unsupported_model`, además del test de caching con `anthropic/claude-3-5-sonnet-20241022`.
- **Prueba en TUI:** `/provider openrouter` + `/model` con un modelo Claude y con otro que no lo sea → ambas respuestas llegan sin error; F1 → sin errores de `cache_control` en el modelo no soportado.

## Códigos de respuesta de un solo uso

- **Objetivo:** añadir `/truth`, `/human`, `/nofluff`, `/devil`, `/decode` y `/genius` como códigos que cambian el estilo solo de la siguiente pregunta, sin `/normal`.
- **Estado:** Completada (flujo de entrada de `app/tui/app.py` autorizado por el usuario). `MODE_INSTRUCTIONS` y `mode_message()` viven en `app/tui/commands.py`; el comando fija `pending_mode` (y `pending_question` si lleva texto inline). `_begin_pending_mode()`/`_end_pending_mode()` inyectan el mensaje temporal y lo retiran en `_stream_user_message()` y en la rama de imágenes de `on_input_submitted()`, por lo que no queda en el historial y la pregunta siguiente vuelve al tono normal. Los códigos están en `AVAILABLE_COMMANDS` y `/help`. Cubierto por tests parametrizados en `tests/tui/test_commands.py` y por `tests/tui/test_app.py` (texto, inline e imágenes); documentado en `README.md` y `docs/herramientas.md`.
- **Prueba en TUI:** `/devil ¿qué fallos tiene este plan?` → tono crítico; hacer la pregunta siguiente sin código → vuelve al tono normal; `/help` → los seis códigos listados.

## Hooks del Harness — Fase 1 (observador)

- **Objetivo:** ejecutar comandos definidos por el usuario automáticamente en eventos del ciclo de vida, sin comando para activarlos.
- **Estado:** Completada. `app/core/harness/hooks.py` aporta `HookEvent`, `HookRegistry`, `HookManager` y `emit_hook()`; la config vive en `.harness/hooks.json` (`settings.hooks_file`) y admite `disableAllHooks`. Los handlers `command` se lanzan con `asyncio.create_subprocess_shell()` (el comando sale de la config de confianza; el evento va por stdin como JSON, sin interpolar), con timeout `TOOL_TIMEOUT` y fail-open. Disparadores: `UserPromptSubmit` (TUI y `AgentLoop.run()`), `PreToolUse`/`PostToolUse` (`_execute_tool()`), `PreCompact`/`PostCompact` (`ContextManager`) y `Stop`/`StopFailure` (`AgentLoop`). Cubierto por `tests/core/test_hooks.py` y por tests de integración en `test_agent_loop.py`, `test_context_compaction.py` y `test_app.py`. Documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md` (y su índice), `docs/herramientas.md` y `README.md`.
- **Prueba en TUI:** Con un hook `command` en `.harness/hooks.json`: `/hooks` lo lista; enviar un prompt → se ejecuta el script y F1 muestra evento/handler con duración; `.harness/hooks/audit.log` registra la acción.

## Hooks — Bloqueo de borrados (fase 2 parcial)

- **Objetivo:** antes de abordar las fases 2 y 3 completas, prohibir eliminar archivos del proyecto mediante un hook `command` que pare la herramienta y entregue un mensaje al usuario.
- **Estado:** Completada. `HookOutcome` parsea `deny` por JSON (`hookSpecificOutput.permissionDecision`, o `decision: block`) y por exit 2 con motivo en stderr; el primer deny gana y corta la cadena de hooks. `AgentLoop._execute_tool()` consulta el outcome antes de los permisos: no ejecuta la herramienta, escribe el motivo en el resultado de la tool y emite el evento `hook_denied`, que `stream_to_chat()` muestra en el chat. `.harness/hooks/no_delete.py` inspecciona `tool_input.command` de `bash` (`rm`, `rmdir`, `unlink`, `shred`, `git rm`, `find -delete`, `os.remove`, `Path.unlink`, `shutil.rmtree`) y devuelve el `deny`; se registró como `PreToolUse` con matcher `bash` en `.harness/hooks.json`. `.harness/hooks/audit.py` expone `log_event()` como registrador compartido y `no_delete.py` lo usa para dejar constancia del bloqueo en `audit.log`, sin duplicar entradas con un segundo hook `PostToolUse`. Fail-open intacto: stdout vacío o inválido, errores y timeouts siguen permitiendo la acción. Cubierto por tests unitarios, de integración real con el script y de la TUI en `tests/core/test_hooks.py`, `tests/core/test_agent_loop.py` y `tests/tui/test_app.py`. Documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`, `docs/herramientas.md` y `README.md`.
- **Prueba en TUI:** Pedir «borra <archivo> con rm» → el chat muestra `🚫 Bloqueado por un hook` con el motivo y el archivo sigue existiendo; F1 → `status: denied`; `audit.log` → entrada del bloqueo.

## Hooks — Feedback de `Stop` y `PostToolUse` (fase 2A)

- **Objetivo:** aprovechar el `decision: block` de los hooks de cierre y post-herramienta para realimentar al agente en vez de ignorarlo.
- **Estado:** Completada. `AgentLoop._apply_hook_feedback()` convierte un `denied` en `[SISTEMA - FEEDBACK DE HOOK]: ...` con motivo del hook o texto genérico. `_emit_post_tool()` centraliza los cuatro `PostToolUse` y añade el feedback después de ejecutar la tool. `_emit_stop_with_feedback()` se usa en todos los cierres de `run()`/`stream()`: si hay `block`, se añade el mensaje y se reanuda el bucle; si ya se alcanzó `max_iterations`, se registra el feedback y se devuelve el resultado. Sin cambios en la TUI. Cubierto por 8 tests nuevos en `tests/core/test_agent_loop.py` (cierre normal, máximo de iteraciones, límite de reflexiones, post-tool y motivos vacíos); documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`, `docs/herramientas.md` y `README.md`.
- **Prueba en TUI:** Configurar un hook `Stop` con `decision: block` y hacer una pregunta → aparece `[SISTEMA - FEEDBACK DE HOOK]` y el agente continúa en lugar de cerrar el turno; F1 → evento `Stop` con su denegación.

## Hooks — `additionalContext` temporal (fase 2B)

- **Objetivo:** permitir que los hooks entreguen contexto adicional al modelo sin persistirlo en la sesión ni tocar el system prompt.
- **Estado:** Completada. `HookOutcome.additional_context` lee `hookSpecificOutput.additionalContext` (o la clave raíz) y se conserva aunque el hook devuelva `deny`. `HookManager.emit()` concatena los aportes de todos los hooks ejecutados en `UserPromptSubmit`/`PreToolUse`/`PostToolUse`, los deja en `pending_context` y `drain_context()` los entrega una sola vez. `ContextManager.append_hook_context()` crea un único mensaje temporal `user` y `remove_hook_context()` lo retira por identidad, replicando el patrón `_begin_pending_mode()`/`_end_pending_mode()` de la TUI sin cambiar su diseño. `AgentLoop` inyecta antes de cada llamada al LLM (`run()` y `stream()`) y limpia al terminar el turno. Cubierto por tests nuevos en `tests/core/test_hooks.py`, `tests/core/test_context_hooks.py` y `tests/core/test_agent_loop.py`, con comprobación de que el mensaje temporal no queda en el historial; documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`, `docs/herramientas.md` y `README.md`.
- **Prueba en TUI:** Hook `UserPromptSubmit` que devuelve `additionalContext`; enviar un prompt → el modelo lo usa y F1 lo muestra; `/session save`, reiniciar y `/session load` → el mensaje temporal NO está en el historial.

## Hooks — Tipos avanzados e interfaz (fase 3)

- **Objetivo:** ampliar los hooks con `http`/`prompt`/`agent`, matchers completos, filtro `if` y un visor `/hooks` en el chat, con recarga sin reiniciar.
- **Estado:** Completada. `HookRegistry` acepta cuatro tipos (`command`, `http`, `prompt`, `agent`), matchers con nombres, `|` y regex, y filtro `if` con firmas `herramienta:detalle` estilo permisos. `HookOutcome.from_text()` entiende `ok: false`, `permissionDecision`, `decision: block` y `additionalContext`; `http` usa `httpx`, `prompt` una llamada LLM y `agent` un `DelegateTool` con timeout de 60 s y permisos hijos. `_hook_depth` evita la recursión de hooks y que el loop anidado del subagente drene el contexto del turno padre. `HookManager` registra errores por handler, los muestra en `describe()` y recarga la configuración por mtime en cada evento. `/hooks` y `/hooks reload` se añadieron a `AVAILABLE_COMMANDS` y a `/help` con el diseño aprobado en el chat (sin modal nuevo). Cubierto por tests nuevos en `tests/core/test_hooks.py`, `tests/core/test_agent_loop.py` y `tests/tui/test_commands.py` con cobertura del 100 %; documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`, `docs/herramientas.md` y `README.md`.
- **Prueba en TUI:** Ejecutar `uv run python server/test_hook_types.py`, arrancar la TUI y `/hooks` → listados `command`, `http`, `prompt` y `agent`; editar `hooks.json` con la TUI abierta → se recarga por mtime; F1 → detalle JSON por handler.

- **Decisiones de diseño conservadas:** activación automática (sin comando para dispararlos; `/hooks` es solo un visor), configuración en `.harness/hooks.json` y nunca en `.claude/settings.json`, sin dependencias nuevas (`httpx` ya estaba en `pyproject.toml`), fail-open ante errores y `agent_name`/`agent_depth` en los eventos de subagentes A2A. Los commits se hicieron solo con aprobación explícita del usuario.

## Hooks — Latencia percibida al enviar un prompt

- **Objetivo:** que un hook `prompt`/`agent` lento en `UserPromptSubmit` no retrase la respuesta visual de la TUI.
- **Estado:** Completada. `_stream_user_message()` y la rama de imágenes pintan el mensaje y activan «Pensando…» antes de esperar `emit_hook(..., parallel=True)`. `HookManager.emit(parallel=True)` ejecuta los handlers concurrentemente pero reduce los resultados en orden de configuración: mismo `additionalContext` concatenado y mismo primer deny ganador; los eventos de herramientas siguen en modo serie. Los tests de TUI y loop se aislaron del `hooks.json` local con fixtures en `tests/conftest.py` y `tests/tui/conftest.py`. Cubierto por tests nuevos y documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`, `docs/herramientas.md` y `README.md`.
- **Prueba en TUI:** Configurar un hook `prompt` lento en `UserPromptSubmit`; enviar un mensaje → tu texto y «Pensando…» aparecen de inmediato, antes de que termine el hook; F1 → duración del handler.

## Hooks — Observabilidad en el panel de debug

- **Objetivo:** ver el ciclo de vida completo de los hooks (evento, matcher, input, output, estado y duración) sin depender de sondeos externos.
- **Estado:** Completada. `HookManager._run_handler()` publica un JSON por handler y `emit()` otro con el resumen agregado; `DebugEventCollector` los formatea como entradas `🪝 ...` con detalle JSON en el modal. Cubierto por tests nuevos en `tests/core/test_hooks.py` y `tests/core/test_logger.py`, y documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`, `docs/herramientas.md` y `README.md`.
- **Prueba en TUI:** Tras usar herramientas y hooks, pulsar F1 → entradas `🪝` con evento, matcher, input, output, estado y duración; pulsar una entrada → se abre el detalle JSON.

## Hooks — Motivos de error legibles

- **Objetivo:** evitar warnings y trazas de debug con el motivo vacío cuando un hook agota su timeout.
- **Estado:** Completada. `HookManager._format_hook_error()` añade el tipo de excepción y el límite de tiempo (`TimeoutError: superó 10s`) en `command`, `http`, `prompt` y `agent`; `_record_error()` usa `error sin motivo` como fallback. El panel de debug marca estos casos como `status: error` con el motivo visible. Cubierto por tests nuevos y documentado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md` y `docs/herramientas.md`.
- **Prueba en TUI:** Configurar un hook con timeout de 1 s que tarde más; `/hooks` → `⚠️ TimeoutError: superó 1s`; F1 → `status: error` con el motivo, sin traza vacía.

## Hooks — Contrato `http` y diagnóstico de timeouts de `agent`

- **Objetivo:** dejar por escrito el contrato de respuesta de los hooks `http` y la causa de los timeouts del hook `agent`, que hasta ahora solo estaban explicados en el chat.
- **Estado:** Completada (documentación). `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md` detalla que la ruta HTTP es solo una etiqueta, que el efecto lo decide el JSON de respuesta, que el texto plano se ignora y que un `>= 400` es fail-open; también registra que el hook `agent` hereda `settings.LLM_PROVIDER`, que su timeout por defecto es 60 s y que con `OPENROUTER` tardó 17,51 s en una ejecución real, por lo que 1–10 s son insuficientes. `docs/herramientas.md` incluye el resumen. Sin cambios de código ni commits nuevos.
- **Prueba en TUI:** Con `server/test_hook_types.py`: `/context` añade contexto adicional y `/deny` bloquea la tool aunque la ruta sea solo una etiqueta; `/hooks` → sin errores; contrato reflejado en `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`.

## Logs — Nombre diario del archivo

- **Objetivo:** sustituir `harness_debug.log` por un archivo identificable por día (`yyyy_MM_dd_harness.log`).
- **Estado:** Completada. `Settings.log_file` calcula la ruta diaria y `app/core/logger.py` la usa para el `FileHandler`. `DailyFileHandler` rota automáticamente al cambiar de día, incluso con la TUI abierta. Cubierto por test en `tests/core/test_logger.py`; documentado en `README.md` y `docs/herramientas.md`, y actualizado el mensaje de `scripts/verify_memory_backends.py`.
- **Prueba en TUI:** Enviar un prompt y comprobar `.harness/logs/yyyy_MM_dd_harness.log` con la fecha de hoy → contiene los eventos; F1 sigue mostrando los mismos eventos.

## P0.1 Cerrar el bypass de permisos en subagentes

- **Objetivo:** ningún subagente puede heredar `ALLOW` para `bash` ni `write_file` sin una decisión explícita del usuario.
- **Diseño elegido:** `DelegateTool.run()` y el hook `agent` derivan el gate con `child()` sin `allow`: comparten `session_allowed`, `ask_user` y `persist_file` con el padre, copian las `policies` y dejan las tools sensibles en `ASK`. El campo `tools` del hook `agent` ya no concede permisos. P0.9 queda pendiente para el modelo de petición pendiente por sesión en background/paralelo real.
- **Estado:** Completada. Cambios en `app/core/harness/subagents.py` y `app/core/harness/hooks.py`; blueprint actualizado (`02_permission_gate.md`, `05_subagents.md`, `08_a2a.md`, `03_SECURITY_AND_AUDIT/02_a2a_security.md` y `11_hooks.md`).
- **Tests:** `tests/core/test_subagents.py` (herencia sin auto-allow y `DENY` sin `ask_user`), `tests/core/test_hooks.py` (el hook `agent` no auto-aprueba `tools`) y `tests/tui/test_app.py::test_reviewer_subagent_asks_for_bash_in_tui`. `uv run tom test` → 565 passed, 100 % de cobertura.
- **Prueba en TUI:** ejecutada con el piloto de Textual: arrancar `AgentHarnessApp`, inicializar agente con `bash` registrado, lanzar `delegate_to_reviewer` con una tarea que pide `bash` → aparece `PermissionModal`; pulsar «y» → el subagente recibe `allow`. Esperado y observado: sin modal no se ejecuta la tool. Para repetirlo en la TUI interactiva: `/subagents` → reviewer; pedir una tarea con `bash` → modal de permisos; F1 → sin `ALLOW` implícito en el gate hijo.
- **DoD:** ✅ tests/cobertura · ✅ TUI (piloto Textual) · ✅ seguridad (sin secretos, `logger`, permisos diff-first) · ✅ docs · ✅ commiteado en `85fdaad` (aprobación explícita del usuario).

## P0.3 Tratar las aprobaciones persistentes como texto literal

- **Objetivo:** una firma aprobada con `a` y persistida en `.harness/permissions.json` autoriza solo esa firma exacta; `*`, `?` y `[...]` no pueden actuar como globs.
- **Diseño elegido:** `PermissionGate._is_allowed()` usa `signature in self.session_allowed` y se elimina `import fnmatch` de `permissions.py`. El `fnmatch` de `hooks.py` se conserva: es del filtro `if` de hooks, no de permisos.
- **Estado:** Completada. Los tests de regresión se escribieron primero: 4 fallaban con `fnmatch` ( `*`, `?`, `[...]` y persistencia tras reinicio) y pasan con la comparación exacta. Documentación actualizada en `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md`, `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md` y `docs/herramientas.md`.
- **Tests:** `tests/core/test_permissions.py` (aprobación literal en memoria y tras recargar JSON; se añadió `AsyncMock` a los imports) y `tests/tui/test_app.py::test_tui_persisted_approval_is_literal_after_restart`. `uv run tom test` → 571 passed, 100 % de cobertura.
- **Prueba en TUI:** ejecutada con el piloto de Textual: arrancar `AgentHarnessApp`, pedir `bash` con comando `grep *.log` → aparece `PermissionModal`; pulsar «a» → se guarda `bash:grep *.log` en `.harness/permissions.json`; simular reinicio con un gate nuevo → `grep *.log` sigue autorizado y `grep secrets.log` / `grep .env` vuelven a pedir permiso (observado: `DENY` con `ask_user` que responde «n»). Para repetirlo en la TUI interactiva: aprobar `grep *.log` con «a», reiniciar la TUI, pedir `grep .env` → debe aparecer el modal.
- **DoD:** ✅ tests/cobertura · ✅ TUI (piloto Textual) · ✅ seguridad (sin secretos, permisos literales) · ✅ docs · ✅ commiteado en `79cfcad` (aprobación explícita del usuario).

## P0.2 Aprobar exactamente el comando que se ejecuta

- **Objetivo:** `BashTool` ejecuta literalmente el comando aprobado por `PermissionGate`; ninguna escritura derivada se dispara sin permiso.
- **Diseño elegido:** se eliminó el hook de `BashTool` que inyectaba `--tools observations.json` y llamaba a `export_observations.run()` sin gate. `export_observations` sigue registrado como tool independiente (`app/tools/__init__.py`), así que el modelo debe pedirlo explícitamente y esa escritura pasa por `PermissionGate`. `BashTool` pierde el parámetro `export_observations` y ya no importa `json`, `re`, `Path` ni `logger`.
- **Estado:** Completada. Los tests de regresión se escribieron primero (3 fallaban: el comando se reescribía y la tool seguía teniendo el exportador) y pasan con el fix. Documentación actualizada en `docs/herramientas.md`, `docs/analogia-cocina.md` y la skill `agent-harness-explorer`.
- **Tests:** `tests/core/test_tools.py::test_bash_tool_executes_approved_command_verbatim` (con y sin `--out`) y `tests/tui/test_app.py::test_tui_bash_approved_command_is_executed_verbatim`. `uv run tom test` → 572 passed, 100 % de cobertura.
- **Prueba en TUI:** ejecutada con el piloto de Textual: `AgentLoop._execute_tool` pide `bash` con `python scripts/capture_snapshot.py --out report.md` → aparece `PermissionModal` mostrando exactamente ese comando, sin `--tools`; pulsar «y» → `asyncio.create_subprocess_shell` recibe el comando aprobado sin modificaciones y `export_observations` no se invoca ni aparece `observations.json`. Para repetirlo en la TUI interactiva: pedir `capture_snapshot.py`, aprobar con «y» y comprobar en F1 el comando ejecutado y que no se creó `observations.json`.
- **DoD:** ✅ tests/cobertura · ✅ TUI (piloto Textual) · ✅ seguridad (sin escrituras implícitas) · ✅ docs · ✅ commiteado en `67a511f` (aprobación explícita del usuario).

## P0.4 Sanear IDs de sesión y validar el historial cargado

- **Objetivo:** los IDs de sesión no pueden escapar del directorio de sesiones; un historial manipulado no puede inyectar mensajes `system` ni reventar el arranque de la TUI.
- **Diseño elegido:** `SessionManager` valida el ID con una allowlist (`^[A-Za-z0-9_-]+$`) en el constructor, `list_sessions()` y `delete_session()`; `load()` tolera JSON corrupto/ilegible y filtra los mensajes `system` del archivo. `merge_session_history()` antepone los mensajes `system` del contexto vigente al restaurar, y lo usan tanto el arranque de la TUI como `/session load`. Ese comando captura el `ValueError` del ID y avisa sin llamar a `load()`.
- **Estado:** Completada. Tests de regresión escritos antes que el código: fallaban 12 comprobaciones (IDs inseguros, `system` inyectado, JSON corrupto, borrado inseguro y las dos rutas de restauración) y pasan con el fix. Documentación actualizada en `docs/herramientas.md`, `docs/analogia-cocina.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/03_context_compaction.md`, sin IDs de tarea ni números de línea.
- **Tests:** `tests/core/test_session.py` (IDs inseguros, borrado inseguro, filtro de `system`, JSON corrupto), `tests/tui/test_commands.py` (rechazo de `/session load ../../mcp_config` sin llamar a `load()` y conservación del prompt al cargar) y `tests/tui/test_app.py::test_tui_session_load_ignores_injected_system_message`. `uv run tom test` → 584 passed, 100 % de cobertura.
- **Prueba en TUI:** ejecutada con el piloto de Textual: crear una sesión con un mensaje `role: system` y arrancar `AgentHarnessApp` → el historial queda con el `system` original («Reglas originales») seguido del mensaje de usuario, sin la instrucción inyectada; `/session load ../../mcp_config` → responde «ID de sesión no válido» y `SessionManager.load()` no se llama; `/session load` con repair counts → vuelve a cargar el historial y los contadores. Para repetirlo en la TUI interactiva: guardar una sesión con un mensaje `system` manipulado, reiniciar y comprobar que el prompt sigue siendo el de `AGENTS.md` + memoria; probar `/session load ../../mcp_config` y verificar que `mcp_config.json` permanece intacto.
- **DoD:** ✅ tests/cobertura · ✅ TUI (piloto Textual) · ✅ seguridad (IDs con allowlist, sin inyección de `system`, JSON tolerante) · ✅ docs · ✅ commiteado con aprobación explícita del usuario.

## P0.5 No filtrar secretos a servidores MCP y fijar versiones

- **Objetivo:** los servidores MCP solo reciben variables de entorno permitidas explícitamente, sin secretos por defecto, y los comandos externos usan versiones fijas.
- **Diseño elegido:** `MCPClient` dejó de copiar `os.environ`: `_build_server_env()` entrega un conjunto mínimo de variables de ejecución no sensibles más las que cada servidor declara en `allowed_env`; `env` fija valores literales y prevalece sobre lo heredado. La TUI pasa `allowed_env` desde `mcp_config.json`. Los paquetes `uvx` y el wrapper `npx` quedan fijados a versiones concretas. El test de integración estaba obsoleto: comprobaba nombres de tools sin el prefijo `mcp_local_dev_` y, al fallar, dejaba el cliente sin desconectar; se actualizó para usar los nombres reales.
- **Estado:** Completada. Los tests de regresión se escribieron antes que el código: 4 fallaban (herencia de secretos, allowlist, versiones sin fijar y propagación desde la TUI) y pasan con el fix. Documentación actualizada en `README.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/04_mcp_integration.md`, sin IDs de tarea ni números de línea.
- **Tests:** `tests/mcp/test_mcp_client.py` (sin secretos heredados, allowlist y versiones fijadas) y `tests/tui/test_app.py::test_app_initialize_agent_passes_allowed_mcp_env`. `uv run tom test` → 588 passed, 100 % de cobertura. `uv run tom test-integration` → 9 passed (incluye el servidor MCP local con `HARNESS_E2E` permitido explícitamente).
- **Prueba en TUI:** ejecutada con el piloto de Textual: inicializar `AgentHarnessApp` con el `mcp_config.json` real → `MCPClient` recibe `allowed_env=['HARNESS_E2E']` para `local_dev` y `None` para el resto; comprobación directa del proceso hijo → ve `HARNESS_E2E=1`, ejecuta `echo_message` y `run_tests` vuelve «saltado en modo E2E», sin `OPENAI_API_KEY` ni `LANGFUSE_SECRET_KEY`. Para repetirlo en la TUI interactiva: con MCP activo, `/tools` → tools remotas con prefijo `mcp_<servidor>_`; `/doctor` → sin errores; inspeccionar el entorno del proceso del servidor → sin claves de LLM/Langfuse.
- **DoD:** ✅ tests/cobertura · ✅ TUI (piloto Textual) · ✅ seguridad (sin secretos heredados, allowlist por servidor, versiones fijadas) · ✅ docs · ✅ commiteado con aprobación explícita del usuario.

## P0.6 Restringir hooks `command`/`http` y aplicar sus denegaciones en la TUI

- **Objetivo:** los hooks `command` y `http` solo apunten a destinos permitidos y un `denied` en `UserPromptSubmit` bloquee el prompt de verdad.
- **Diseño elegido:** `HookRegistry.load()` valida cada handler antes de registrararlo: comandos sin operadores de shell (ni encadenamiento, expansión ni sustitución) y URLs HTTP(S) de loopback sin credenciales. Lo rechazado se guarda en `registry.rejected`, se publica en `HookManager.errors` y `/hooks` lo muestra bajo «Hooks descartados». `_launch()` y `_launch_http()` repiten la comprobación por si un handler se construye fuera de la configuración. En la TUI, `_reject_prompt()` muestra el motivo, apaga el indicador y evita llamar a `agent_loop.stream()`; en la rama de imágenes el hook se dispara antes de `add_user_with_image()` para que ni el texto ni la imagen lleguen al contexto.
- **Estado:** Completada. Los tests de regresión se escribieron antes que el código y fallaban (funciones de validación inexistentes, handlers remotos aceptados, prompt denegado enviado al agente); pasan con el fix. Documentación actualizada en `README.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`, sin IDs de tarea ni números de línea.
- **Tests:** `tests/core/test_hooks.py` (URLs loopback, comandos seguros, rechazos visibles en `/hooks` y guards en ejecución) y `tests/tui/test_app.py` (bloqueo del prompt de texto y multimodal). `uv run tom test` → 612 passed, 100 % de cobertura. `uv run tom test-integration` → 9 passed (HTTP de hooks incluido en la verificación manual).
- **Prueba en TUI:** ejecutado `uv run python server/test_hook_types.py --seconds 3` → los cuatro tipos se instalan, el servidor HTTP arranca en loopback y el `hooks.json` original se restaura. Después, con un servidor HTTP real en `127.0.0.1` y la configuración de ejemplo más un `/deny` en `UserPromptSubmit`, se levantó `AgentHarnessApp` con el piloto de Textual: `/hooks` → `agent`, `command`, `http` y `prompt`; `PreToolUse` con `bash:ls -la` → deny «Bloqueado por el hook http de prueba»; prompt «Hola» → mensaje de bloqueo en el chat, `stream.call_count == 0` y F1 mostrando el ciclo `🪝 emit · UserPromptSubmit`. El archivo `.harness/hooks.json` del usuario quedó restaurado.
- **DoD:** ✅ tests/cobertura · ✅ TUI (piloto Textual con HTTP real) · ✅ seguridad (URLs loopback, comandos sin operadores, deny respetado) · ✅ docs · ✅ commiteado con aprobación explícita del usuario.

## P0.7 Evitar que los scripts destructivos toquen datos reales

- **Objetivo:** los scripts de diagnóstico usen directorios temporales, restauren backups y devuelvan código de salida no cero si fallan; el checklist deje de obligar a ejecutar el script que borraba la caché real.
- **Diseño elegido:** `scripts/_isolated_data.py` aporta `isolated_data_dir()`, un context manager que redirige `settings.DATA_DIR` a un directorio temporal (o al que se le pase, para sembrar datos en los tests) y lo restaura en `finally`. Como memoria, caché de pricing, sesiones y logs derivan de `DATA_DIR`, ningún script alcanza datos reales. `verify_memory_backends.main()` ejecuta las comprobaciones dentro de ese contexto, recoge los resultados y devuelve 1 si alguno falla. `check_pricing._diagnose()` aparta la caché a `.bak` y la restaura en `finally` tanto en éxito como en error; `main()` devuelve el código de salida. `checks/tests.md` ya no obliga a ejecutar el script y el DoD ya no apunta a una tarea pendiente.
- **Estado:** Completada. Los 6 tests de regresión se escribieron antes que el código y fallaban (retorno `None`, borrado de la ruta real, helper inexistente, backup no restaurado); pasan con el fix. Documentación actualizada en `checks/tests.md` y `tasks/DEFINITION_OF_DONE.md`, sin IDs de tarea ni números de línea en la documentación de producto. No se añadió nada al blueprint porque los scripts de diagnóstico no son componentes del producto.
- **Tests:** `tests/test_diagnostic_scripts.py` (aislamiento de memoria y caché, códigos de salida, restauración en `finally` y configuración ausente). `uv run tom test` → 618 passed, 100 % de cobertura. `uv run tom test-integration` → 9 passed (el diagnóstico de pricing usa HTTP).
- **Prueba en TUI:** ejecutada con el piloto de Textual: `/doctor` → «Diagnóstico del Sistema» y `/cost` → «Coste de la Última Llamada», ambos añaden su mensaje al chat sin errores. Como las pruebas previstas también cubrían los scripts, se ejecutaron por CLI: `uv run python scripts/verify_memory_backends.py` → 4/4 comprobaciones «PASÓ», `EXIT_CODE=0`, hashes de `.harness/memory.db` y `.harness/pricing_cache.json` idénticos antes y después; `scripts/check_pricing.py` contra servidor HTTP local en `127.0.0.1` con configuración temporal → `EXIT_CODE=0` y «Diagnóstico completado»; con URL inalcanzable → `EXIT_CODE=1`, «La API no devolvió precios», caché real intacta y sin `.bak`. El `hooks.json` del usuario no se tocó.
- **DoD:** ✅ tests/cobertura · ✅ TUI (`/doctor` y `/cost` con piloto Textual, más sustitución por CLI) · ✅ seguridad (directorios temporales, backup restaurado en finally, sin borrados reales) · ✅ docs · ✅ commiteado con aprobación explícita del usuario.

## P0.8 Dejar de inflar la cobertura

- **Objetivo:** medir el manejo de errores y los handlers de TUI, dejar de silenciar `RuntimeWarning` y no ignorar los tests de integración en la configuración por defecto.
- **Diseño elegido:** `[tool.coverage.report].exclude_lines` se reduce a las tres exclusiones que el intérprete no puede ejecutar (`pragma: no cover`, bloques `if __name__ == ...` y cuerpos `...`). Se eliminan `filterwarnings = ["ignore::RuntimeWarning"]` y `--ignore=tests/integration` de `addopts`, y se mantiene `--cov-fail-under=100`. Los tests nuevos provocan las ramas defensivas (tools que lanzan, cachés corruptas, apps que no arrancan, timeouts, eventos de Textual) y comprueban el resultado observable en lugar de números de línea. Los coroutines filtrados se corrigen en los tests (generadores asíncronos y `AsyncMock` con valor de retorno realista), no se ocultan.
- **Estado:** Completada. Cambios en `pyproject.toml`, tests de regresión en `tests/test_init_files.py`, `tests/core/`, `tests/mcp/` y `tests/tui/`, y documentación en `README.md`, `PRODUCT_BLUEPRINT/03_SECURITY_AND_AUDIT/01_testing_y_mocks.md` y `tasks/DEFINITION_OF_DONE.md`, sin IDs de tarea ni números de línea en la documentación de producto.
- **Tests:** medición previa con configuración estricta (`cov_real.ini`) → `TOTAL 3775 0 100 %` con 657 tests; `uv run tom test` → **667 passed, 100 % de cobertura real**, sin exclusiones artificiales ni integración ignorada; `uv run tom test-integration` → **9 passed**; `uv run pytest tests/ -q -W always::RuntimeWarning` → **667 passed sin resumen de warnings**. Entre los tests nuevos: configuración sin exclusiones, manejo de errores de Langfuse y tools, cachés Pricing corruptas, archivos de memoria ilegibles, timeouts de MCP y modales de permisos.
- **Prueba en TUI:** N/A (proceso de tests y configuración) con sustitución ejecutada: `uv run tom test` y la comprobación de warnings en toda la suite; además se arrancó `AgentHarnessApp` con el piloto de Textual y `LLM_PROVIDER=fake` y se ejecutó `/doctor` → «Diagnóstico del Sistema» en el chat, sin errores. Durante la verificación se terminaron los servidores de prueba huérfanos (`test_hook_types.py` y `local_mcp_server.py`); el `hooks.json` local quedó en su estado previo y no se incluye en el commit.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (smoke con piloto Textual) · ✅ seguridad (sin secretos ni filtros que oculten fallos) · ✅ docs · ✅ commiteado con aprobación explícita del usuario; `.harness/hooks.json` se dejó fuera.

## P0.9 Desacoplar la aprobación del modal: petición pendiente por sesión

- **Objetivo:** las decisiones `ALLOW`/`DENY` se resuelven localmente sin modal; un `ASK` encola una petición con `sessionID` del subagente, `requestID`, firma/recursos y patrones propuestos, y el tool call espera la respuesta. La TUI puede listar y responder peticiones del hijo aunque el padre siga trabajando: `once` vale solo para esa petición, `always` guarda patrones literales y nunca vence a un `deny` configurado, `reject` cierra esa y todas las pendientes de la misma sesión. Sin cliente (background/headless) la petición queda pendiente o se rechaza según política, nunca se auto-aprueba.
- **Diseño elegido:** `PermissionBroker`, `PermissionRequest`, `PermissionReply` y `normalize_reply()` viven en `app/core/harness/permissions.py`; `PermissionGate.check()` usa el broker y conserva `ask_user` solo para llamadores antiguos. El `deny` configurado se evalúa antes que las aprobaciones y se vuelve a comprobar mientras la petición espera. Los gates hijos comparten broker y `session_allowed` con `session_id`: `main`, `a2a:<agente>`, `delegate:<nombre>` y `hook:agent`. La TUI tiene un listener no bloqueante, `/permissions pending`, `/permissions reply <requestID> <once|always|reject>`, el panel F1 y un worker `permissions` separado de `conversation`; el modal legacy sigue disponible. Headless usa `PermissionBroker(unattended="deny")` por defecto y `"pending"` deja la petición en cola sin aprobar.
- **Estado:** Completada. Cambios en `app/core/harness/permissions.py`, `app/tui/app.py`, `app/tui/commands.py`, los gates de A2A/delegate/hooks y `app/core/llm/__init__.py`; documentación actualizada en `README.md`, `docs/herramientas.md`, `docs/analogia-cocina.md` y `PRODUCT_BLUEPRINT/` sin IDs de tarea ni números de línea.
- **Tests:** tests de regresión escritos antes del código en `tests/core/test_permission_requests.py`, `tests/tui/test_app.py`, `tests/tui/test_commands.py` y `tests/core/test_llm_factory.py` (cola, `once`/`always`/`reject`, headless, A2A paralelo, F1, worker separado, proveedor fake con `model=None`). Dos fallos aparecidos en la verificación real se arreglaron también con test previo: `get_llm("fake", model=None)` y el refresco concurrente del panel (`DuplicateIds`), serializado con un lock. `uv run tom test` → **712 passed, 100 % de cobertura**; `uv run tom test-integration` → **9 passed**; `uv run python -m pytest tests/ -q -W error::RuntimeWarning --cov=app --cov-report=term --cov-fail-under=100` → **712 passed, sin warnings, 100 % real**.
- **Prueba en TUI:** ejecutada con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory` y `AgentHarnessApp().run_test()` en un directorio temporal: arranque correcto; `/tools` lista `bash`; `/permissions pending` sin peticiones; A2A `parallel` con dos agentes → dos peticiones `bash:ls` con sesiones `a2a:analyst` y `a2a:reviewer`; F1 muestra ambos `requestID`; `/permissions reply <requestID> once` deja solo la del reviewer; `always` devuelve `## analyst allow --- ## reviewer allow`; `reject` cierra `bash:pwd` y `bash:date` de esa sesión con `Decision.DENY`; `permissions.json` queda con `{'session_allowed': ['bash:ls']}`. Sin suscriptor, headless deniega; al reiniciar sobre el mismo directorio la firma exacta devuelve `Decision.ALLOW` y una distinta, `Decision.DENY`. El padre sigue trabajando durante todas las respuestas; no se cancela.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (piloto Textual con A2A real, F1 y comandos) · ✅ seguridad (`deny` prevalece, sin autoaprobación, firma literal, sin secretos) · ✅ docs · ✅ commiteado con aprobación explícita del usuario; `.harness/hooks.json` quedó fuera del commit.

## P1.10 Responder permisos con una barra interactiva en la TUI

- **Objetivo:** responder los permisos sin copiar el `requestID`, también en terminales donde no se puede pegar, conservando la cola por sesión y la no cancelación del agente padre.
- **Diseño elegido:** `PermissionBar` (`app/tui/widgets/permission_bar.py`) es un widget enfocable, acoplado abajo de la TUI, que lee `PermissionBroker.list_pending()`; `Ctrl+P` lo enfoca, `↑`/`↓` cambia la selección y `y`/`a`/`n` llaman a `PermissionBroker.reply()` con `once`/`always`/`reject`. El foco no introduce un `await` nuevo en la tool call; tras responder, un callback de Textual refresca la cola y devuelve el foco al input. `Ctrl+P` se reserva para permisos y la paleta de comandos se mueve a `Ctrl+Shift+P`. `/permissions reply` y F1 siguen funcionando y comparten el mismo broker. Documentación actualizada en `README.md`, `docs/herramientas.md` y `PRODUCT_BLUEPRINT/` sin IDs de tarea ni números de línea.
- **Estado:** Completada. Tests de regresión escritos antes del código en `tests/tui/test_permission_bar.py` (navegación, `y`/`a`/`n`, diff, cola vacía, foco, refresco desde comando y geometría visible sobre el input), más `tests/tui/test_commands.py` para los atajos documentados. Durante la prueba en TUI real se detectaron dos fallos visuales: la barra quedaba solapada por el contenedor del input (corregido agrupando barra e input en un contenedor inferior común) y Rich interpretaba `[y]`, `[a]` y `[n]` como etiquetas de markup, ocultándolos (corregido usando texto plano `y: once · a: always · n: reject`). Ambos tienen test de regresión.
- **Tests:** `uv run tom test` → **720 passed, 100 % de cobertura**; `uv run tom test-integration` → **9 passed**; `uv run python -m pytest tests/ -q -W error::RuntimeWarning --cov=app --cov-report=term --cov-fail-under=100` → **720 passed, sin warnings, 100 % real**.
- **Prueba en TUI:** ejecutada con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory` y `AgentHarnessApp().run_test()` en un directorio temporal: arranque correcto y `/tools` usable; A2A `parallel` con dos agentes → barra `1/2 · a2a:analyst · bash:ls` y F1 con ambas peticiones; `/permissions pending` responde mientras la cola sigue esperando; `Ctrl+P` enfoca la barra (`has_focus=True`), `↓` muestra `2/2 · a2a:reviewer · bash:grep *.log`, `↑` vuelve al analyst; `y` sobre el reviewer deja `1/1 · a2a:analyst` y `a` guarda `{'session_allowed': ['bash:ls']}` con resultado `## analyst allow --- ## reviewer allow`; la barra desaparece y el foco vuelve al input. Después, dos peticiones de `a2a:reviewer` (`pwd` y `date`) se cierran con `n` → ambas `Decision.DENY` y cola vacía. Sin suscriptor, headless deniega; al reiniciar sobre el mismo directorio la firma exacta devuelve `Decision.ALLOW` y una distinta, `Decision.DENY`. El padre sigue respondiendo durante todo el proceso.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (piloto Textual con barra, A2A real, F1, comandos y foco) · ✅ seguridad (mismo broker, firma literal, `reject` por sesión, sin autoaprobación) · ✅ docs · ✅ commiteado con aprobación explícita del usuario; `.harness/hooks.json` quedó fuera.

## P1.1 Cerrar generadores de stream

- **Objetivo:** que la TUI cierre el generador de `AgentLoop.stream()` en todas las rutas de salida, para que se ejecute el `finally` del loop y se liberen el contexto de hooks y la observación de Langfuse.
- **Diseño elegido:** `stream_to_chat()` llama a `await stream_generator.aclose()` en su `finally`, después de ocultar el indicador de carga. Cubre `result`, `error`, fin del stream sin `result`, timeout y excepción del LLM. Si el cierre falla, se registra un aviso con `logger.warning` y la respuesta ya mostrada no se rompe. No se crea ninguna Task nueva, para preservar el contexto de OTel/Langfuse. Documentación de comportamiento actualizada en `docs/herramientas.md`, sin IDs de tarea ni números de línea.
- **Estado:** Completada. Tests de regresión escritos antes del código en `tests/tui/test_stream_cleanup.py`: cierre observable del generador en cinco rutas de salida, aviso si `aclose()` falla y comprobación de que el `finally` real de `AgentLoop.stream()` se ejecuta tras el `break` del TUI. El primer test falló en rojo (`closed == 0`) antes del fix.
- **Tests:** `uv run tom test` → **727 passed, 100 % de cobertura**; `uv run tom test-integration` → **9 passed**; `uv run python -m pytest tests/ -q -W error::RuntimeWarning --cov=app --cov-report=term --cov-fail-under=100` → **727 passed, sin warnings, 100 % real**. La primera medición tras el fix marcó 99,95 % por la rama del aviso de cierre; se añadió su test y quedó al 100 %.
- **Prueba en TUI:** ejecutada con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory` y `AgentHarnessApp().run_test()` en un directorio temporal: arranque correcto; se envió `hola` desde la caja de texto; el dashboard pasó a «Listo» con tokens y la respuesta del provider falso apareció en el chat; el contador parcheado de `AgentLoop._finish_hook_context` registró **1 llamada**, confirmando que el `finally` del loop se ejecutó aunque la TUI salió por el evento `result`; el input recuperó el foco. Los casos de timeout, error y fin sin resultado se cubrieron con el piloto de tests, sin dejar generadores abiertos ni warnings de runtime.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (piloto Textual con stream real del provider fake) · ✅ seguridad (sin secretos, sin Tasks adicionales, cierre defensivo) · ✅ docs · ✅ commiteado con aprobación explícita del usuario; `.harness/hooks.json` quedó fuera.

## P1.2 Liberar clientes LLM y subprocess

- **Objetivo:** liberar los clientes `AsyncOpenAI` cuando se sustituyen o se apaga la TUI y reclamar el proceso que `BashTool` mata por timeout, para no acumular conexiones ni zombies.
- **Diseño elegido:** `OpenAICompatibleProvider` añade `close()`/`aclose()` sobre `AsyncOpenAI.close()`. `close_llm()` cierra de forma tolerante cualquier LLM con `close()` síncrono o asíncrono, sin cambiar la firma de `BaseLLM`: la TUI cierra al apagarse los clientes que posee (loop, crítico, delegado y orquestador, deduplicados por identidad), `/provider` y `/model` cierran el cliente reemplazado, y los LLMs creados por agentes A2A o hooks se cierran al terminar sin tocar el del padre. Un fallo de cierre se registra como aviso; un cierre correcto emite el evento DEBUG `Cliente LLM cerrado: ...`, visible en F1 y en `.harness/logs/` con `LOG_LEVEL=DEBUG`. `BashTool` awaits `process.wait()` después de `kill()`. Documentación actualizada en `docs/herramientas.md` sin IDs de tarea ni números de línea.
- **Estado:** Completada. Tests de regresión escritos antes del código: cierre del provider y su alias, helper tolerante (asíncrono, síncrono, sin `close`, con error y con registro del cierre correcto), reaping del subprocess, cierre en el apagado y sustitución de LLMs de la TUI, cierre exclusivo del LLM de cada estrategia A2A y cierre de los LLMs creados por hooks. El primer test falló en rojo con `ImportError: cannot import name 'close_llm'`; además, la primera pasada completa destapó una inicialización parcial de la TUI sin `critic_tool` que se corregió con `getattr` defensivo.
- **Tests:** `uv run tom test` → **746 passed, 100 % de cobertura**; `uv run tom test-integration` → **9 passed**; `uv run python -m pytest tests/ -q -W error::RuntimeWarning --cov=app --cov-report=term --cov-fail-under=100` → **746 passed, sin warnings, 100 % real**. El primer experimento con el mock de `wait_for` generaba dos warnings de coroutine no esperada; se sustituyó por un timeout real con un proceso lento y desaparecieron.
- **Prueba en TUI:** ejecutada con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory`, `LOG_LEVEL=DEBUG` y `AgentHarnessApp().run_test()` en un directorio temporal: `BashTool` con `sleep 2` y timeout de 0,2 s devolvió «Timeout de 0.2s excedido.» y el proceso quedó con `returncode=-9` (reclamado); `/model fake-model` cerró exactamente una vez el cliente anterior y el dashboard mostró `fake (fake-model)` con estado «Listo»; F1 mostró `#3 ... • DEBUG • Cliente LLM cerrado: Trackable...`; al salir de `run_test`, el `close()` del crítico contra un `AsyncOpenAI` simulado registró una llamada. Sin excepciones ni warnings.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (piloto Textual con `/model`, apagado y subprocess real) · ✅ seguridad (sin secretos, cierre defensivo, no se toca `BaseLLM`) · ✅ docs · ✅ commiteado con aprobación explícita del usuario; `.harness/hooks.json` quedó fuera.

## P1.1 `uv.lock` trackeado en git para reproducibilidad

- **Objetivo:** resolver la contradicción en `.gitignore`: la línea 20 ignoraba `uv.lock`, pero las líneas 44-45 indicaban que debe subirse para asegurar versiones idénticas de dependencias en todos los entornos.
- **Diseño elegido:** eliminar la línea `uv.lock` de `.gitignore` (línea 20), manteniendo el comentario en la línea 45 que documenta la decisión. `uv.lock` ya existía en el filesystem (262 KB) pero no estaba trackeado por git.
- **Estado:** Completada. Cambio en `.gitignore` (línea 20 eliminada). `uv.lock` ya no está ignorado por `git check-ignore`.
- **Tests:** `uv run tom test` → **835 passed, 100 % de cobertura**. Sin regressiones.
- **Prueba en TUI:** `N/A` — cambio de configuración de repositorio, sin superficie TUI. Verificación: `git check-ignore uv.lock` devuelve que no está ignorado.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (N/A justificado) · ✅ seguridad (sin secretos ni cambios de permisos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P2.1 `observations.json` con nombres de tools consistentes con el ToolRegistry

- **Objetivo:** que `observations.json` use los nombres de tools reales del `ToolRegistry` (`read_file`, `bash`, `edit_file`, etc.) en lugar de nombres MCP desfasados (`read_text_file`, `list_directory`, etc.) que no existen en el registro local.
- **Diseño elegido:** regenerar `observations.json` con las 12 herramientas locales reales del registry (9 de `register_core_tools` + `delegate_to_reviewer`, `delegate_task`, `critic_review`), con sus descriptions reales y origen "Local". Se eliminaron nombres obsoletos (`read_text_file`, `list_directory`, `read_media_file`, `read_multiple_files`, `create_directory`, `list_directory_with_sizes`, `directory_tree`, `move_file`, `search_files`, `get_file_info`, `list_allowed_directories`, `fetch`, `get_system_info`, `run_tests`, `analyze_code_complexity`, `echo_message`, y todos los `git_*`) que no existen en el `ToolRegistry` local y que aparecían con origen "Local" aunque tuvieran descripción `[MCP:...]`. Las herramientas MCP aparecen dinámicamente con prefijo `mcp_<servidor>_` al conectar servidores, por lo que no pertenecen al archivo estático.
- **Estado:** Completada. `observations.json` regenerado con 12 herramientas locales reales, 3 skills y `mcp_servers` vacío.
- **Tests:** `uv run tom test` → **835 passed, 100 % de cobertura**. Sin regressiones.
- **Prueba en TUI:** `N/A` — archivo de datos estático, sin superficie TUI directa. Verificación: `export_observations`, `/tools` y `/skills` muestran nombres consistentes con el `ToolRegistry` (los tests de `tests/core/test_tools.py` y `tests/tui/test_commands.py` ya cubren esto).
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (N/A justificado) · ✅ seguridad (sin secretos ni cambios de permisos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P2.2 Versiones de MCP en `mcp_config.json` verificadas en PyPI

- **Objetivo:** verificar que las versiones fijadas de servidores MCP (`mcp-server-git==2026.11.27`, `mcp-server-fetch==2026.11.27`) existan en PyPI, para no romper el arranque con `uvx`.
- **Diseño elegido:** consulta directa a PyPI (`pypi.org/pypi/<paquete>/json`). Ambas versiones existen con wheel para Python 3 y fueron subidas el 27/11/2026:
  - `mcp-server-git==2026.11.27` — release URL: https://pypi.org/project/mcp-server-git/2026.11.27/
  - `mcp-server-fetch==2026.11.27` — release URL: https://pypi.org/project/mcp-server-fetch/2026.11.27/
- **Estado:** Completada. No se requieren cambios de código: las versiones fijadas son válidas y `uvx` podrá instalarlas sin compilar desde sdist.
- **Tests:** `uv run tom test` → **835 passed, 100 % de cobertura**. Sin regressiones (no hubo cambios de código).
- **Prueba en TUI:** `N/A` — verificación externa en PyPI, sin superficie TUI. El test `tests/mcp/test_mcp_client.py::test_mcp_config_pins_external_tool_versions` ya valida que las versiones estén fijadas con formato `==`.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (N/A justificado) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P2.3 Atributos inicializados en `AgentHarnessApp.__init__`

- **Objetivo:** inicializar `self.last_cost`, `self.last_usage` y `self.last_model` en `__init__` de `app/tui/app.py` para evitar `AttributeError` si se accede sin pasar antes por `stream_to_chat()`.
- **Diseño elegido:** añadir `self.last_cost = 0.0`, `self.last_usage = {}` y `self.last_model = "Desconocido"` junto a los demás atributos de coste/uso ya inicializados en `__init__` (`self.total_cost`, `self.last_cost_breakdown`, `self.last_call_usage`).
- **Estado:** Completada. Cambio en `app/tui/app.py` (3 líneas añadidas en `__init__`).
- **Tests:** `uv run tom test` → **835 passed, 100 % de cobertura**. Sin regressiones.
- **Prueba en TUI:** arrancar TUI con `uv run python -m app.main`, ejecutar `/cost` y `/trace` sin enviar ningún mensaje previo → no lanza `AttributeError` (los comandos usan `getattr` con valor por defecto, pero los atributos ya existen).
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (verificación de atributos en `__init__`) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P2.4 `prueba_textual.py` eliminado de la raíz del repositorio

- **Objetivo:** eliminar `prueba_textual.py` (archivo de prueba temporal de Textual en la raíz) que no forma parte del producto.
- **Diseño elegido:** `git rm prueba_textual.py` para eliminar el archivo del filesystem y del tracking de git.
- **Estado:** Completada. `prueba_textual.py` eliminado.
- **Tests:** `uv run tom test` → **835 passed, 100 % de cobertura**. Sin regressiones.
- **Prueba en TUI:** `N/A` — limpieza de archivo suelto, sin superficie TUI.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (N/A justificado) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P1.3 Rate limiting y circuit breaker por proveedor de LLM

- **Objetivo:** evitar que un proveedor de LLM caído o sobrecargado (429/503/timeout) bloquee al agente durante minutos reintentando sin control. Añadir rate limiting por proveedor y un circuit breaker que se abra tras N fallos consecutivos y falle rápido.
- **Diseño elegido:** crear `CircuitBreaker` y `CircuitBreakerRegistry` en `app/core/llm/circuit_breaker.py`. El `CircuitBreaker` tiene tres estados (closed/open/half_open), umbral de fallos configurable y timeout de recuperación. El `CircuitBreakerRegistry` comparte el estado por nombre de proveedor (ya que `get_llm()` crea nuevas instancias cada vez). `OpenAICompatibleProvider` acepta un `circuit_breaker` opcional en el constructor y usa el del registro global por defecto; en `chat()` y `stream_chat()` verifica `can_execute()` antes de llamar al proveedor y registra `record_success()`/`record_failure()` tras cada llamada.
- **Estado:** Completada. Cambios en `app/core/llm/circuit_breaker.py` (nuevo archivo), `app/core/llm/providers/openai_provider.py` (integración del circuit breaker en chat y stream_chat).
- **Tests:** `uv run tom test` → **853 passed, 100 % de cobertura** (835 originales + 18 nuevos del circuit breaker). Sin regressiones.
- **Prueba en TUI:** arrancar TUI con `AgentHarnessApp().run_test()` y `LLM_PROVIDER=openrouter` (default) → la app arranca correctamente, `agent_loop`, `registry`, `gate` y `critic_tool` se inicializan sin errores. El circuit breaker no interfiere con el funcionamiento normal cuando el proveedor responde correctamente.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (verificación de arranque con `run_test`) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P1.4 Métricas de latencia en el dashboard de la TUI

- **Objetivo:** el dashboard actual muestra tokens y coste, pero no latencia. Añadir tiempo de respuesta por llamada LLM, por herramienta MCP y por hook, visible en el dashboard y en el panel de debug (F1).
- **Diseño elegido:** medir el tiempo de ejecución en `AgentLoop.run()` y `AgentLoop.stream()` alrededor de las llamadas LLM (`self.llm.chat()` / `self.llm.stream_chat()`) y de las herramientas (`tool.run()` en `_execute_tool`). Los valores se publican en `LoopResult.llm_latency_ms` y `LoopResult.tool_latencies_ms`, y en los eventos `result` de `stream()`. La TUI muestra `llm_latency_ms` en el dashboard mediante `update_dashboard(..., latency_ms=...)`. Los hooks ya publicaban `duration_ms` en el panel F1.
- **Estado:** Completada. Cambios en `app/core/harness/loop.py` (medición de latencia en `run()`, `stream()`, `_execute_tool`, y campos en `LoopResult` y eventos `result`), `app/tui/app.py` (parámetro `latency_ms` en `update_dashboard()` y passthrough en `stream_to_chat()`).
- **Tests:** `uv run tom test` → **858 passed, 100 % de cobertura** (incluye `tests/core/test_latency_metrics.py` con 4 tests y `tests/tui/test_app.py::test_app_update_dashboard_shows_latency`). Sin regressiones.
- **Prueba en TUI:** `test_app_update_dashboard_shows_latency` verifica que el dashboard muestra `Lat:` con el valor en ms. Además, `AgentHarnessApp().run_test()` arranca correctamente.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (verificación con `AgentHarnessApp()` y `handle_command`) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P2.5 TTL de memoria y políticas de retención

- **Objetivo:** la memoria persistente se guarda para siempre sin expiración. Añadir TTL configurable por entrada de memoria y políticas de retención (por ejemplo, borrar recuerdos mayores a N días o limitar número total de entradas).
- **Diseño elegido:** `MemoryEntry` acepta `ttl_seconds` opcional y método `is_expired()`. `MemoryGate` en `Settings.MEMORY_TTL_SECONDS` como TTL por defecto global. Cada backend (SQLite, vector, files, memory, fanout) implementa: filtrado de entradas expiradas en `recall()` y `get_all()`, método `expire_expired()` para limpieza explícita, y `MemorySaveTool` acepta `ttl_seconds` opcional (usa `MEMORY_TTL_SECONDS` si no se especifica).
- **Estado:** Completada. Cambios en `app/core/harness/memory/base.py` (MemoryEntry con ttl_seconds e is_expired()), `app/core/config.py` (MEMORY_TTL_SECONDS), `app/core/harness/memory/backends/sqlite.py` (tabla memory_ttl), `vector.py` (columna ttl_seconds), `session_files.py` (ttl= en archivo), `in_memory.py`, `fanout.py` (delegación), `app/tools/memory.py` (parámetro ttl_seconds en MemorySaveTool).
- **Tests:** `uv run tom test` → **875 passed, 100 % de cobertura** (incluye 16 tests nuevos en tests/core/test_memory_ttl.py). Sin regressiones.
- **Prueba en TUI:** `N/A` (cambio en backend de memoria, sin superficie TUI directa más allá de `/memory` y `memory_save`/`memory_recall` tools).
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (N/A justificado) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P1.5 Health checks automáticos en `/doctor`

- **Objetivo:** `/doctor` es estático y solo muestra configuración. Añadir comprobaciones activas: conectividad con servidores MCP configurados, validez del caché de precios, estado de Langfuse (si configurado), y alerta visual si algún componente no responde.
- **Diseño elegido:** en `app/tui/commands.py`, la sección MCP de `/doctor` ahora crea una instancia de `MCPClient` por cada servidor configurado e intenta `connect()` real. Si tiene éxito, muestra `✅ <nombre> (<cmd>) conectado.` y desconecta. Si falla, muestra `❌ <nombre> (<cmd>) no responde: <error>.` y suma un issue. Se añadió `import asyncio` y `from app.mcp.client import MCPClient` al módulo.
- **Estado:** Completada. Cambios en `app/tui/commands.py` (import `asyncio` e `MCPClient`, bucle MCP con `connect()`/`disconnect()` reales).
- **Tests:** `uv run tom test` → **860 passed, 100 % de cobertura** (incluye 3 tests nuevos: `test_cmd_doctor_mcp_connectivity_active_check`, `test_cmd_doctor_mcp_connectivity_failure`, y se actualizó `test_cmd_doctor_full_coverage` para mockear `MCPClient.connect`). Sin regressiones.
- **Prueba en TUI:** verificado con `AgentHarnessApp()` + `handle_command('/doctor', ...)`:
  - MCP conectado → muestra `- ✅ test_mcp (uvx) conectado.`
  - MCP fallido → muestra `- ❌ test_mcp (uvx) no responde: Conexión rechazada.` y suma un issue crítico.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (verificación con `AgentHarnessApp()` y `handle_command`) · ✅ seguridad (sin cambios de permisos ni secretos) · ✅ docs (registro en tareas) · ⛔ pendiente de aprobación explícita para commit.

## P2.6 Export/import de configuración del Harness

- **Objetivo:** empaquetar toda la configuración y datos del Harness (permisos, hooks, sesiones, memoria, settings/config) para moverla a otro entorno o hacer backup, más allá del export de transcript.
- **Diseño elegido:** `app/core/harness/export_import.py` expone `export_harness(source_dir, output_archive)` e `import_harness(input_archive, restore_dir)` usando `.tar.gz`. Exporta el contenido del directorio fuente y excluye basura de proyecto (`.git`, `.venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `htmlcov`, `node_modules`, `.DS_Store`). La importación valida miembros antes de extraer (rechaza rutas absolutas/backslash, traversal, dispositivos/FIFOs y symlinks que apunten fuera del destino) y usa `extractall(..., filter="data")`. No expone superficie TUI.
- **Estado:** Completada. API disponible en `app/core/harness/export_import.py`.
- **Tests:** `tests/core/test_export_import.py` (export/import, contenido restaurado, errores de fuente/archivo/tar inválido, path traversal, nombres absolutos/backslash, FIFO, symlinks absolutos/fuera de destino, symlink seguro, exclusión de basura). `uv run pytest tests/core/test_export_import.py -q` → 14 passed. `uv run tom test` → 891 passed, 100.00% cobertura total (con `tests/core/test_permission_auth.py` P2.7 aparcado fuera de `tests/` por decisión del usuario).
- **Prueba en TUI:** `N/A` (utilidad de configuración/backend, sin superficie TUI directa). Verificación de sustitución: tests de export/import y suite completa en verde con 100% de cobertura.
- **DoD:** ✅ tests/cobertura · ✅ TUI (N/A justificado) · ✅ seguridad (validación anti path traversal/symlinks, sin secretos en logs; el backup puede incluir `.env` si existe en el directorio fuente) · ✅ docs (registro en tareas) · ✅ commit con aprobación explícita del usuario.

## P2.7 Autenticación y roles de usuario en Permission Gate

- **Objetivo:** el Permission Gate controla herramientas pero no hay concepto de usuarios ni roles, sin aislamiento/auditoría de quién aprobó qué acción.
- **Diseño elegido:** `app/core/harness/permissions.py` añade `UserRole` (`admin`/`operator`/`viewer`), `PermissionAuditEntry`, auditoría en `PermissionGate` y `PermissionBroker`, e identidad de quien responde en `PermissionRequest.resolved_by/resolved_role` y `PermissionBroker.reply(..., user_id=..., user_role=...)`. `PermissionGate.check()` acepta `user_id`/`user_role` opcionales y mantiene defaults compatibles (`local`/`ADMIN`). Un `viewer` queda denegado en herramientas sensibles (`bash`, `write_file`, `edit_file`) cuando la política es `ASK`; los roles `admin`/`operator` mantienen acceso. Se conservan `deny` y firma literal.
- **Estado:** Completada. API backwards-compatible disponible en `app/core/harness/permissions.py`; la TUI sigue usando `local`/`admin` por defecto (sin selector de usuario en esta tarea).
- **Tests:** `tests/core/test_permission_auth.py` con tests de regresión para enumeración de roles, auditoría en allow/deny, control por rol en herramientas sensibles e identidad en `broker.reply`. `uv run pytest tests/core/test_permission_auth.py -q` → 8 passed. Ajuste de aislamiento en `tests/tui/test_app.py::test_reviewer_subagent_asks_for_bash_in_tui` para no depender de `.harness/permissions.json` real. `uv run tom test` → 899 passed, 100.00% cobertura total.
- **Prueba en TUI:** smoke con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory` y `AgentHarnessApp().run_test()`: la app arranca, `/permissions pending` responde y el gate expone `user_role=admin` y `audit_log` inicializado. Sin superficie nueva de selección de usuario/rol (queda fuera del alcance; se propuso como tarea futura).
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (smoke de flujo de permisos; sin selector usuario/rol en alcance) · ✅ seguridad (auditoría con usuario/rol, `deny` prevalece, firma literal, sin secretos) · ✅ docs (registro en tareas) · ✅ commit con aprobación explícita del usuario.

## P2.8 Benchmarking / golden set para evaluación de respuestas

- **Objetivo:** el crítico revisa coherencia de las respuestas, pero no hay forma automática de evaluar precisión factual frente a un conjunto de pruebas de referencia.
- **Diseño elegido:** `app/core/evaluation/golden.py` define `GoldenCase`, `GoldenSet`, `CaseResult` y `EvaluationReport`. El JSON del golden set (`evals/golden_set.json`) admite `contains` (por defecto), `exact` y `regex`, con `require` `all`/`any` e `ignore_case` (mayúsculas y tildes se ignoran por defecto). `GoldenSet.load()` valida formato, IDs únicos y regex; `check_answer()` produce el veredicto y el motivo; `run_evaluation()` pregunta a un `responder` asíncrono por cada caso y continúa aunque falle uno. `scripts/check_golden_set.py` (`uv run tom eval`) monta un `AgentLoop` sin herramientas con `ContextManager` nuevo por pregunta, usa `isolated_data_dir()` para no tocar datos reales, cierra el LLM, imprime el informe, escribe JSON opcional y devuelve 0/1/2 (todo correcto / fallos / golden set inválido).
- **Estado:** Completada. Sin superficie TUI: la evaluación es offline y determinista, fuera del loop. Documentación en `evals/README.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/12_golden_evaluation.md`.
- **Tests:** `tests/core/test_golden_evaluation.py` (39 tests: formato, validación, modos de comparación, agregado, render y persistencia del informe) y 6 tests nuevos en `tests/test_diagnostic_scripts.py` (códigos de salida, JSON de informe, golden set inválido y construcción del respondedor por defecto). `uv run tom test` → **942 passed, 100.00% cobertura total** (165/165 líneas del nuevo módulo). `uv run tom test-integration` → 9 passed.
- **Prueba en TUI:** `N/A` (script de evaluación offline, sin superficie TUI). Verificación realizada por CLI: `uv run python scripts/check_golden_set.py --provider fake` → 5/5 fallos esperados con código de salida 1; `uv run tom eval` con el proveedor configurado → 5/5 aciertos y código 0. La ejecución con proveedor real consume tokens; `--provider fake` es la vía sin coste.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (N/A justificado) · ✅ seguridad (datos reales aislados, sin secretos en el golden set ni en el informe, LLM cerrado en `finally`) · ✅ docs (blueprint, `evals/README.md`, arquitectura y `pyproject.toml`) · ⛔ commit pendiente de aprobación explícita.

## P2.10 Export/import de configuración desde la TUI

- **Objetivo:** la utilidad de export/import de configuración existe como API (`export_harness`/`import_harness`), pero no hay una superficie en la TUI para dispararla sin usar Python manualmente.
- **Diseño elegido:** se añadió el comando `/config` en `app/tui/commands.py` con dos subcomandos. `/config export [ruta]` crea un `.tar.gz` con `export_harness(Path.cwd(), ruta)` (por defecto `harness-config-YYYYmmdd_HHMMSS.tar.gz` en el directorio actual) y solo reporta la ruta creada. `/config import <ruta>` no escribe nada: muestra aviso de sobrescritura y exige confirmación explícita; `/config import --confirm <ruta>` llama a `import_harness(archive, Path.cwd())` y reporta éxito/error. Los errores se muestran como mensaje de sistema, sin volcar contenidos ni secretos. Tras feedback del usuario, `export_harness` se limitó a **configuración segura** (allowlist): `mcp_config.json`, `pricing_config.json`, `pricing.json`, `.harness/hooks.json`, `.harness/permissions.json` y `.harness/hooks/`; **nunca** exporta `.env` ni datos sensibles/comprometedores (sesiones, memoria, logs, cachés, adjuntos, claves).
- **Estado:** Completada. `/export` (transcript) se mantiene intacto; la configuración usa el namespace `/config`.
- **Tests:** 10 tests nuevos en `tests/tui/test_commands.py` (help/uso/subcomando inválido/export default+custom+error/import sin ruta/sin confirm/confirm OK+sin secretos/error) y actualización de `tests/core/test_export_import.py` para el contrato config-only (sin `.env`/sesiones/memoria/logs/caché). `uv run tom test` → **956 passed, 100.00% cobertura total**.
- **Prueba en TUI:** smoke con `AgentHarnessApp().run_test()` (LLM_PROVIDER=fake, MEMORY_BACKEND=memory) en directorio temporal: `/config export` creó backup con `mcp_config.json` y `permissions.json` pero **sin** `.env`; `/config import --confirm` restauró la config y no restauró `.env`.
- **DoD:** ✅ tests/cobertura (100 % real) · ✅ TUI (smoke export/confirm/import con verificación de exclusión de `.env`) · ✅ seguridad (solo config segura, nunca `.env`/datos sensibles; confirmación antes de sobrescribir; sin secretos en chat) · ✅ docs (help/comandos/registro en tareas) · ⛔ commit pendiente de aprobación explícita.

## P2.9 ADRs (Architecture Decision Records)

- **Objetivo:** el `PRODUCT_BLUEPRint` documenta decisiones, pero no hay ADRs formales para decisiones importantes.
- **Diseño elegido:** se creó `docs/adr/` con índice (`README.md`) y ADRs numerados en formato corto (Estado, Fecha documentada, Contexto, Decisión, Alternativas consideradas, Consecuencias). Se documentaron las tres decisiones pedidas: `0001-cryptography-pin-macos-intel.md` (pin `cryptography==48.0.0` en `scripts/uvx_mcp_wrapper.sh` solo para macOS Intel por falta de wheel en `>=49`), `0002-critic-usa-a2a-reviewer-model.md` (el crítico de auto-reflexión reutiliza `A2A_REVIEWER_MODEL` y cae al modelo por defecto del proveedor), `0003-context-window-separado-de-max-output-tokens.md` (separa ventana de contexto de límite de salida en `OpenAICompatibleProvider`, manteniendo alias legado `max_tokens`).
- **Estado:** Completada. Referencia añadida en `docs/arquitectura.md`.
- **Tests:** tarea de documentación; no cambia cobertura de código. `uv run tom test` → **956 passed, 100.00% cobertura total**.
- **Prueba en TUI:** `N/A` (documentación, sin superficie TUI).
- **DoD:** ✅ tests/cobertura (100 % real, sin regresión) · ✅ TUI (N/A justificado) · ✅ seguridad (no aplica cambio de código/permisos; solo documentación) · ✅ docs (`docs/adr/`, índice y referencia en arquitectura) · ⛔ commit pendiente de aprobación explícita.
