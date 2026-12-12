# Subagentes Delegados (Subagents-as-Tools)

## El Problema del Contexto Compartido
Cuando un agente usa herramientas muy pesadas (como leer 10 archivos para revisar código), el contexto de la conversación principal se llena de información irrelevante para el usuario. Esto aumenta los costes, la latencia y las probabilidades de alucinación.

## La Solución: Subagentes Aislados
Implementamos el patrón **Subagents-as-Tools**. El agente principal (Orquestador) tiene acceso a una herramienta llamada `delegate_to_reviewer`. 

Cuando el Orquestador la invoca:
1.  Se instancia un **nuevo AgentLoop** con su propio `ContextManager` y un `ToolRegistry` restringido. La TUI copia `read_file` y `bash` (`app/tui/app.py`), que son nombres reales del registry (`register_core_tools()`); para listar directorios el subagente usa `bash`. Además, `DelegateTool.run()` deriva un gate hijo del gate interactivo del padre con `PermissionGate.child(session_id="delegate:<nombre>")` (`app/core/harness/subagents.py`): comparte la cola, las aprobaciones (`session_allowed`) y las `policies`, pero **no auto-aprueba ninguna tool**. `bash` y `write_file` siguen encolando una petición con ese `sessionID` salvo que ya estén aprobadas en `session_allowed`; las peticiones se responden desde el chat con `/permissions reply <requestID> ...`.
2.  El Subagente ejecuta la tarea de forma aislada.
3.  Al terminar, devuelve **solo un resumen** al agente principal.

## Ventajas
- **Ahorro de Tokens:** El agente principal no ve todo el proceso de lectura del subagente, solo el resultado final.
- **Seguridad:** El subagente tiene un conjunto de herramientas limitado (Principio de Menor Privilegio).
- **Modularidad:** Puedes crear diferentes subagentes (Reviewer, Documentador, Tester) y registrarlos como herramientas.

## Variante: `/review` de solo lectura

El comando `/review` usa el mismo patrón de subagente aislado, pero sin pasar
por el LLM principal. `app/tui/review.py`:

1. Recoge el diff de trabajo (`git diff --cached`, `git diff` y archivos no
   rastreados, incluidos los de carpetas nuevas) y lo limita a un tamaño máximo.
   Los archivos nuevos se leen con tope y el contexto del revisor usa
   `NoneStrategy`, de modo que la compactación no resuma el diff antes de la
   revisión. Es una lectura local iniciada por el usuario y se ejecuta fuera del
   `PermissionGate`; el LLM del revisor no recibe `bash`.
2. Carga las instrucciones de `.agents/commands/review.md`, que tratan el diff y
   los archivos como datos no confiables y evitan leer secretos.
3. Crea un `ContextManager` nuevo (sin el historial de la conversación) y un
   `ToolRegistry` con un subconjunto de lectura de archivos: `read_file`,
   `read_text_file`, `list_dir`, `list_directory` y `read_document`. No carga
   skills ni memoria.
4. Ejecuta un `AgentLoop` nuevo y devuelve los hallazgos al chat. Si el usuario
   cambió de modelo con `/model`, crea un cliente para ese modelo y lo cierra al
   terminar; el `llm` que recibe la TUI usa el modelo por defecto del proveedor.

El gate hijo comparte el broker y las aprobaciones del padre y marca las tools
de lectura como `ALLOW`; además fuerza `DENY` para `bash`, `write_file` y
`edit_file` aunque el padre los permita, y esas tools tampoco se registran en el
subagente, así que la revisión no puede modificar el repositorio. Los binarios
(byte nulo) se omiten con aviso y los symlinks que salen del repositorio se
descartan. Es un revisor de solo lectura: si el usuario quiere aplicar cambios,
debe pedírselo después al agente principal. Los diffs vacíos, los directorios
fuera de git y los fallos del LLM se reportan como mensajes de sistema.