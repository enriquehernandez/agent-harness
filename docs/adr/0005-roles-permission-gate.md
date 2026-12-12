# ADR 0005: Restricciones reales por rol en el Permission Gate

- **Estado:** Aceptada
- **Fecha:** 2026-12-11

## Contexto

`PermissionGate` ya tenía tres roles (`ADMIN`, `OPERATOR`, `VIEWER`), pero la
restricción se aplicaba de forma incompleta: `OPERATOR` era equivalente a
`ADMIN` y `VIEWER` solo se bloqueaba cuando la política era `ASK`. Un `ALLOW`
explícito, una firma persistida con `always` o una aprobación de turno podían
saltarse el rol, así que este no era una frontera de seguridad real.

## Decisión

El rol se evalúa como **techo de permisos** al principio de `check()`, después
del `DENY` configurado y antes de cualquier `ALLOW`, firma persistida o
aprobación:

| Grupo de tools | ADMIN | OPERATOR | VIEWER |
|---|---|---|---|
| Lectura (`read_file`, `read_text_file`, `list_dir`, `list_directory`, `read_document`, `load_skill`, `memory_recall`) | `ALLOW` | `ALLOW` | `ALLOW` |
| Sensibles (`bash`, `write_file`, `edit_file`) | `ALLOW` | `ASK` | `DENY` |
| Resto / MCP / desconocidas | `ALLOW` | `ALLOW` | `DENY` |

- `ADMIN`: conserva la política actual; `ALLOW` y `always` siguen valiendo.
- `OPERATOR`: las tools sensibles siempre pasan por aprobación explícita. Un
  `always` permite la llamada actual pero **no** persiste la firma, porque el
  techo volvería a exigir `ASK` en la siguiente.
- `VIEWER`: solo lectura; el resto se deniega aunque la política sea `ALLOW` o
  exista una firma guardada.
- Las tools desconocidas o MCP se deniegan para `VIEWER` (fail-closed).
- `/permissions` muestra el rol y la matriz; `/permissions role <rol>` permite
  cambiarlo en la sesión actual para probarlo. **No** es autenticación: el
  usuario local puede volver a `ADMIN`.

## Alternativas consideradas

- **Comprobar el rol en cada rama de `check()`:** era el estado anterior y ya
  había ramas que lo saltaban; se descarta por frágil.
- **Lista de permitidos por rol y tool:** máxima granularidad, pero matriz
  grande y costosa de mantener para el tamaño actual del proyecto.
- **Eliminar `UserRole`:** menos código, pero se pierde la auditoría por rol y
  el embedding que ya lo usa.
- **Bloquear del todo a `OPERATOR` en tools sensibles:** lo convertiría en un
  `VIEWER` con otro nombre; se prefiere exigir aprobación explícita.

## Consecuencias

- **Positivas:** el rol pasa a ser una restricción efectiva; la matriz queda
  centralizada y testeada; las denegaciones quedan auditadas con rol y usuario;
  el flujo por defecto (`ADMIN`) no cambia.
- **Negativas:** `OPERATOR` ya no puede auto-autorizar `bash`/`write_file`/
  `edit_file` con `always`; hay que aprobar cada firma sensible.
- **Mitigaciones:** el rol por defecto sigue siendo `ADMIN`, la TUI explica la
  matriz y las pruebas pueden cambiar de rol sin editar `.env`.
- **Seguimiento:** si se necesita una identidad real o roles por usuario, se
  hará en una tarea separada (autenticación), no en este gate local.

## Referencias

- `specs/0003-roles-permisos-reales/spec.md`
- `app/core/harness/permissions.py`
- `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md`
- `docs/herramientas.md`
