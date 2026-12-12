---
spec: SPEC-0003
status: approved
created: 2026-12-11
updated: 2026-12-11
---

# Plan técnico — SPEC-0003

> Solo para nivel medio/alto. El plan responde *cómo* se implementa el *qué* ya acordado en `spec.md`.
> **Siglas:** CA = criterio de aceptación · TUI = terminal user interface · ADR = architecture decision record · MCP = model context protocol.

## 1. Enfoque técnico

Sustituir `_role_allows()` por un **techo de rol** que se evalúa al principio de
`check()`, después del `DENY` configurado y antes de `ALLOW`, `session_allowed`
y del broker. El techo devuelve `None` (sin restricción), `Decision.ASK`
(aprobación obligatoria) o `Decision.DENY` (prohibido). Se añaden dos
constantes: tools de lectura y tools sensibles. En la TUI, `/permissions`
muestra el rol y la matriz, y `/permissions role <rol>` cambia el rol local del
gate. El rol por defecto sigue siendo `ADMIN` para no alterar flujos actuales.

## 2. Alternativas consideradas

| Alternativa | Ventajas | Inconvenientes | ¿Elegida? |
|---|---|---|---|
| A. Techo de rol (`None`/`ASK`/`DENY`) | simple, una sola evaluación, cubre `ALLOW`/firmas | requiere mapear tools a grupos | ✅ |
| B. Comprobar el rol en cada rama de `check()` | no añade abstracción | fácil de olvidar una rama; hoy ya falla | ❌ |
| C. Lista de permitidos por rol para cada tool | máxima granularidad | matriz grande y difícil de mantener | ❌ |
| D. Eliminar `UserRole` | menos código | pierde auditoría y embedding | ❌ |

## 3. Cambios por archivo/símbolo

| Archivo | Símbolo | Cambio |
|---|---|---|
| `app/core/harness/permissions.py` | `_READ_ONLY_TOOLS`, `_SENSITIVE_TOOLS` | grupos explícitos de tools |
| `app/core/harness/permissions.py` | `PermissionGate._role_ceiling` | techo `None`/`ASK`/`DENY` |
| `app/core/harness/permissions.py` | `PermissionGate.check` | aplica el techo antes de `ALLOW`/firmas |
| `app/tui/commands.py` | rama `/permissions` | rol, matriz y subcomando `role` |
| `tests/core/test_permission_auth.py` | tests de rol | CA-2..CA-5, CA-7 |
| `tests/tui/test_commands.py` | tests de `/permissions role` | CA-6 |
| `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md` | sección de roles | matriz |
| `docs/herramientas.md` | bullet de permisos | matriz y comando |

## 4. Orden de implementación

1. Tests de regresión en rojo (CA-2..CA-7).
2. Constantes y techo de rol en `PermissionGate`.
3. Subcomando `/permissions role` y matriz en la TUI.
4. Refactor si hace falta y cobertura al 100 %.
5. Verificación en TUI.
6. Documentación, blueprint y ADR.

## 5. Estrategia de tests

- **Unitarios:** matriz por rol con `ALLOW`, `DENY`, firma persistida y
  `session_allowed`; `OPERATOR` con broker (`once`/`always`); tool desconocida;
  auditoría; rol por llamada; gate hijo.
- **TUI:** `/permissions`, `/permissions role viewer`, rol inválido y gate
  ausente.
- **Integración:** no aplica; el cambio no toca red ni MCP real.
- **Casos borde:** `user_role` por llamada, MCP desconocida, `always` de
  `OPERATOR` sin persistencia.

## 6. Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| Romper el flujo por defecto | el rol inicial sigue siendo `ADMIN`; test explícito |
| Persistir aprobaciones restringidas | no guardar `always` cuando el techo es `ASK` |
| Matriz duplicada en código y docs | constants + tests que cubren cada grupo |
| Cambio de rol interpretado como auth | aviso explícito en la salida del comando |

## 7. Impacto en documentación

- [x] `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md`
- [x] `docs/herramientas.md`
- [x] `docs/adr/0005-roles-permission-gate.md`
- [x] `docs/adr/README.md`
- [ ] `README.md` (no cambia el uso básico)
