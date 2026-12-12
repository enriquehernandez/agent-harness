# Permission Gate (Seguridad)

Darle acceso a `bash` a un LLM es peligroso. El `PermissionGate` es la capa de seguridad entre la "mente" del LLM y el "sistema operativo".

## Mecánica de Funcionamiento

1. **Evaluación de Política**: Cada herramienta tiene un nivel por defecto (`ALLOW`, `ASK`, `DENY`).
2. **Intercepción**: Cuando el LLM pide usar `bash`, el `AgentLoop` pausa la ejecución y consulta al `PermissionGate`.
3. **Cola de peticiones**: Si la política es `ASK`, `PermissionBroker.request()` encola una petición con `requestID`, `sessionID`, firma, argumentos y diff, y la tool call espera en un `asyncio.Event`. La TUI avisa por chat, lista las peticiones con F1 y ofrece una barra interactiva: `Ctrl+P` la enfoca, `↑`/`↓` eligen la petición y `y`/`a`/`n` responden `once`/`always`/`reject` sin copiar identificadores. `/permissions pending` y `/permissions reply <requestID> ...` siguen disponibles y usan el mismo broker. No se abre ningún modal: delegar o responder no cancela al agente padre. El modal directo sigue disponible solo para llamadores antiguos que inyectan `ask_user`: escapa el markup del nombre de la tool, los argumentos y el diff, cierra la pantalla si caduca `LLM_STREAM_TIMEOUT` (denegando en lugar de dejar un modal huérfano) y usa un `lock` para que dos peticiones simultáneas no abran dos modales a la vez.

```text
🔐 1/2 · a2a:analyst · bash: bash:ls · diff: --- a/nota.txt
   ↑/↓ elegir · y: once · a: always · n: reject · Ctrl+P enfoca
```

   La barra es un widget enfocable que solo lee la cola del broker: no guarda un `await` propio y devuelve el foco a la caja de texto cuando la cola se vacía. `Ctrl+P` queda reservado para permisos y la paleta de comandos se invoca con `Ctrl+Shift+P`.

4. **Persistencia (no solo memoria de sesión)**: Si el usuario responde `always` (`a`), `check()` añade la firma a `session_allowed` y la guarda en `.harness/permissions.json`. Al crear un `PermissionGate` en futuras sesiones, `_load_persisted_permissions()` lee ese archivo y autoriza **solo las firmas textuales guardadas**, por lo que no se vuelve a preguntar para esa misma firma. La comparación es exacta (`signature in session_allowed`): `*`, `?` y `[...]` son caracteres literales, así que aprobar `bash:grep *.log` no autoriza `bash:grep secrets.log` ni `bash:grep .env`. `once` autoriza esa firma durante el turno actual: `PermissionBroker` la guarda en `turn_allowed`, resuelve las peticiones ya encoladas con la misma firma y no vuelve a encolar llamadas nuevas mientras el turno siga abierto; `begin_turn()`/`end_turn()` la limpian al empezar y terminar cada prompt, de modo que un prompt nuevo vuelve a preguntar. `once` no persiste en `.harness/permissions.json`. Un `deny` configurado se evalúa antes que las aprobaciones y también gana si se activa mientras la petición está esperando. `/reload permissions` recarga el archivo descartando aprobaciones solo en memoria.
5. **Gates para subagentes**: `child(allow=..., session_id=...)` crea un gate que comparte el broker, `session_allowed` y `persist_file` con el padre, copia las `policies` y admite marcar tools concretas como `Decision.ALLOW`. **Ningún subagente usa ese argumento**: `DelegateTool`, los hooks `agent` y las estrategias A2A derivan gates con su propia sesión (`delegate:<nombre>`, `hook:agent`, `a2a:<agente>`), de modo que `bash`/`write_file` siguen en `ASK` salvo aprobación explícita. Una aprobación en cualquier subagente vale también para el padre y sus hermanos; un `reject` cierra solo las peticiones pendientes de esa sesión.
6. **Inyección de Errores**: Si el usuario deniega (`reject`/`n`), el Harness inyecta un mensaje `ToolMessage` diciendo: "`ERROR: El usuario denegó el permiso`". Así el LLM sabe que no debe insistir y busca otra alternativa.
7. **Sin cliente**: En background o headless el broker no tiene suscriptores: con la política por defecto la petición se deniega; con `unattended="pending"` queda en cola esperando una respuesta externa. Nunca se aprueba sola.

## Roles

El rol es un **techo** que se evalúa al principio de `check()`, después de un
`DENY` configurado y antes de cualquier `ALLOW`, firma persistida o aprobación
del broker. No se puede saltar con `always`, `once` ni con el `user_role` que se
pase por llamada.

| Grupo de tools | ADMIN | OPERATOR | VIEWER |
|---|---|---|---|
| Lectura (`read_file`, `read_text_file`, `list_dir`, `list_directory`, `read_document`, `load_skill`, `memory_recall`) | `ALLOW` | `ALLOW` | `ALLOW` |
| Sensibles (`bash`, `write_file`, `edit_file`) | `ALLOW` | `ASK` | `DENY` |
| Resto / MCP / desconocidas | `ALLOW` | `ALLOW` | `DENY` |

- **ADMIN** (por defecto): conserva la política actual; `ALLOW` y `always` valen.
- **OPERATOR**: las tools sensibles siempre exigen aprobación explícita; un
  `always` permite la llamada actual pero **no** persiste la firma, porque el
  techo volvería a pedir `ASK`.
- **VIEWER**: solo lectura; lo desconocido (MCP incluidas) falla cerrado.

La matriz muestra el **techo** del rol. Una política `ASK` (la de por defecto en
las tools de lectura, salvo que exista una firma o un `ALLOW`) puede pedir
aprobación aunque el techo sea `ALLOW`: el rol solo puede endurecer la decisión
(`ASK` o `DENY`), nunca convertir un `ASK` en `ALLOW`.

`/permissions` muestra el rol y la matriz; `/permissions role <admin|operator|
viewer>` cambia el rol de la sesión actual. Es una ayuda para probar el gate,
**no** autenticación: el usuario local puede volver a `ADMIN`. Los gates hijos
heredan el rol del padre al crearse.
