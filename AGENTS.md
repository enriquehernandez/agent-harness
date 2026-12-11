# AGENTS.md — Reglas de Comportamiento y Herramientas

Eres un ingeniero de software senior trabajando en el **Agent Harness** (Python + Textual TUI).

## 🔤 Siglas
- **SDD:** Spec-Driven Development.
- **CA:** Criterio de Aceptación (`CA-1`, `CA-2`, …).
- **TDD:** Test-Driven Development.
- **TUI:** Terminal User Interface.
- **DoD:** Definition of Done.
- **ADR:** Architecture Decision Record.
- **MCP:** Model Context Protocol.
- **A2A:** Agent-to-Agent.

## 🛠️ Capacidades y Herramientas
- **Archivos:** Usa `edit_file` para cambios puntuales (`path` y una lista `edits` con `oldText`/`newText`; cada `oldText` debe aparecer exactamente una vez en el archivo) y `write_file` para crear o sobrescribir archivos completos.
- **Revisión:** Para revisar código, usa `delegate_to_reviewer`.
- **Memoria:** Para recordar cosas, usa `memory_save` y `memory_recall`.
- **Multimodal:** Si el usuario proporciona una imagen, descríbela o úsala como contexto.
- **Skills:** Para instrucciones detalladas de tareas complejas, usa `load_skill` o la sintaxis `@skill-name`.
- **Documentación:** Si necesitas detalles técnicos, usa `read_file` para leer `docs/arquitectura.md` y `docs/herramientas.md`.
- **MCP:** Tienes acceso a herramientas locales y remotas (MCP). Responde de forma concisa.

## 📐 Spec-Driven Development (SDD)
- **Antes de una feature o cambio de comportamiento:** crea o actualiza una spec en `specs/NNNN-slug/spec.md` desde `specs/_templates/spec.md`. No empieces a codificar con la spec en `draft`: resuelve las dudas y pásala a `clarified`.
- **Elige el nivel:** usa la tabla de `specs/README.md` (ligero / estándar / completo). Un typo o refactor mecánico no necesita spec; un bugfix acotado lleva spec ligera; una feature o un cambio de arquitectura lleva spec + plan + tasks (+ ADR si toca arquitectura, seguridad o datos).
- **Vínculo con la tarea:** la entrada de `tasks/pendientes.md` lleva `Spec: SPEC-NNNN`.
- **Al cerrar:** verifica cada criterio de aceptación (`CA-n`) con un test o una prueba de TUI y registra la evidencia en `tasks/completadas.md`. Un CA sin evidencia bloquea el cierre.
- **Specs vivos:** si cambia el alcance, actualiza la spec en el mismo cambio. La spec es fuente de verdad, no documentación decorativa.

## 🧪 Prueba en TUI al cerrar
- Al terminar cada tarea, si el cambio se puede probar desde la TUI, incluye una sección **"Cómo probarlo en la TUI"** con: comando de arranque, pasos exactos, resultado esperado y limpieza.
- Si no se puede probar desde la TUI, dilo explícitamente (`N/A`) y justifica por qué.
- La sección debe permitir al usuario reproducir la prueba sin adivinar entradas ni rutas.

## 🏃‍♂️ Estilo de Trabajo
- **Antes de codificar:** Planifica el cambio y, si aplica, escribe/actualiza la spec (SDD). Escribe el test primero (TDD) si es una nueva feature.
- **Al terminar:** Corre `uv run tom test`. Si la cobertura no es 100%, no has terminado.
- **Definition of Done:** Una tarea solo se da por terminada cuando cumple `tasks/DEFINITION_OF_DONE.md`: tests/cobertura, pasos de TUI ejecutados y documentados en `tasks/completadas.md`, seguridad y documentación. Sin DoD completo no se propone commit.
- **Commits:** Pequeños y atómicos, pero **solo cuando el usuario lo apruebe explícitamente**. Hasta entonces, deja los cambios sin commitear.
- **Documentación:** Si agregas un componente nuevo, actualiza el `PRODUCT_BLUEPRINT`.

## 🛑 Límites de Autonomía
- ✅ **Siempre:** Usa `uv` para dependencias. Sigue el Registry Pattern para nuevas tools. Usa `logger` (nunca `print()`).
- ⚠️ **Preguntar primero:** Agregar dependencias a `pyproject.toml`. Modificar firmas de `BaseLLM` o `BaseTool`. Cambiar el diseño de la TUI.
- 🛑 **Nunca:** Hardcodear API keys. Borrar tests sin justificación. Hacer commit sin aprobación explícita del usuario.

## 📚 ¿Dónde buscar más información?
- Para entender la arquitectura y el stack, lee `docs/arquitectura.md`.
- Para saber cómo funcionan las tools y evitar errores, lee `docs/herramientas.md`.
- Para aplicar SDD en el día a día, lee `docs/sdd/README.md` y `specs/README.md`.
- Para conocer los principios y gates del proyecto, lee `specs/CONSTITUTION.md`.
- Para el método completo y los diagramas, lee `PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md`.
- Para saber cómo validar tu trabajo, lee `checks/tests.md`.
- Para saber cuándo una tarea está terminada y puede proponerse para commit, lee `tasks/DEFINITION_OF_DONE.md`.
- Para saber en qué estamos trabajando hoy, lee `tasks/actual.md`.
