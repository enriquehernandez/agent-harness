---
id: SPEC-0003
title: Restricciones reales por rol en PermissionGate
status: done
task: P0.3
created: 2026-12-11
updated: 2026-12-11
related_adr: docs/adr/0005-roles-permission-gate.md
---

# SPEC-0003 — Restricciones reales por rol en `PermissionGate`

> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · RNF = requisito no funcional · TUI = terminal user interface · ADR = architecture decision record · MCP = model context protocol.

## 1. Contexto y problema

`PermissionGate` define tres roles (`ADMIN`, `OPERATOR`, `VIEWER`), pero hoy no
protegen de verdad:

- `_role_allows()` devuelve `True` para `ADMIN` y para `OPERATOR`: ambos son
  equivalentes.
- `VIEWER` solo se bloquea cuando la política es `ASK`; un `ALLOW` explícito,
  una firma persistida con `always` o una aprobación de turno lo saltan.
- El resultado es que el rol es una etiqueta de auditoría, no una frontera de
  seguridad.

Además, no hay forma de consultar o cambiar el rol desde la TUI, así que la
restricción no se puede verificar de forma reproducible.

## 2. Objetivo y no-objetivos

- **Objetivo:** convertir el rol en un techo de permisos que se evalúa antes de
  cualquier `ALLOW`, firma persistida o aprobación, y exponerlo en `/permissions`.
- **Fuera de alcance:**
  - Autenticación real de usuarios o identidad remota.
  - Persistir el rol o convertirlo en una frontera contra el usuario local.
  - Cambiar el rol por defecto (`ADMIN`) ni el diseño de la TUI.
  - Añadir roles nuevos o políticas por ruta/comando.

## 3. Escenarios de uso

- **ADMIN (por defecto):** conserva el comportamiento actual; `ALLOW` y las
  firmas `always` siguen autorizando tools sensibles.
- **OPERATOR:** puede usar tools no sensibles según su política, pero una tool
  sensible nunca se auto-autoriza: exige aprobación explícita (`ASK`) y el
  `always` no se persiste.
- **VIEWER:** solo puede usar tools de lectura; cualquier otra se deniega
  aunque la política sea `ALLOW` o exista una firma guardada.
- **Consulta:** `/permissions` muestra el rol actual y la matriz; `/permissions
  role viewer` cambia el rol de la sesión para probarlo.

## 4. Requisitos funcionales

- **RF-1:** el rol se evalúa como techo antes de `Decision.ALLOW`,
  `session_allowed` y las aprobaciones del broker.
- **RF-2:** `VIEWER` solo permite tools de lectura; el resto se deniega. La
  lista de lectura es explícita y las tools desconocidas/MCP fallan cerradas.
- **RF-3:** `OPERATOR` convierte toda tool sensible en `ASK`, aunque la política
  sea `ALLOW` o exista una firma; una respuesta `always` no persiste la firma
  restringida.
- **RF-4:** `ADMIN` mantiene el comportamiento actual.
- **RF-5:** cada decisión (permitida o denegada) registra `user_id` y rol.
- **RF-6:** `/permissions` muestra rol y matriz; `/permissions role <rol>`
  cambia el rol local y valida el valor.
- **RF-7:** el documento `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md`
  y `docs/herramientas.md` describen la matriz.

## 5. Requisitos no funcionales

- **Seguridad:** el techo de rol no se puede saltar con `ALLOW`, `always`,
  `once` ni con el rol por llamada; las tools desconocidas se deniegan para
  `VIEWER` (fail-closed).
- **Compatibilidad:** la firma de `PermissionGate.check()` no cambia y el rol
  por defecto sigue siendo `ADMIN`, así que los flujos actuales no se alteran.
- **Observabilidad:** las denegaciones por rol se registran en `audit_log` y
  `logger` con tool, firma, usuario y rol, sin volcar argumentos sensibles.
- **Mantenibilidad:** la matriz vive en una sola función/constantes, no
  repetida en cada rama de `check()`.

## 6. Criterios de aceptación (verificables)

- **CA-1:** la matriz de roles está documentada en este spec y en el blueprint.
- **CA-2:** `VIEWER` recibe `DENY` para `bash`, `write_file` y `edit_file`
  incluso con política `ALLOW` y firma persistida; con `read_file` y `ALLOW`
  recibe `ALLOW`.
- **CA-3:** `OPERATOR` con política `ALLOW` no obtiene `ALLOW` directo para
  `bash`, `write_file` o `edit_file`: pasa por `ASK`; sin broker/`ask_user`
  termina en `DENY`; un `always` no añade la firma a `session_allowed`.
- **CA-4:** `ADMIN` conserva `ALLOW` y firmas persistidas para tools sensibles.
- **CA-5:** una tool desconocida/MCP: `VIEWER` → `DENY`; `OPERATOR` y `ADMIN`
  siguen su política.
- **CA-6:** `/permissions` muestra el rol y la matriz; `/permissions role
  viewer` actualiza `app.gate.user_role`; un rol inválido devuelve error; sin
  gate se informa sin romper.
- **CA-7:** la auditoría de una denegación por rol incluye rol y usuario.

## 7. Casos borde y errores

- `user_role` pasado por llamada a `check()`: prevalece sobre el del gate y
  también pasa por el techo.
- Gates hijos: heredan el rol del padre al crearse; un cambio posterior en el
  padre no reescribe hijos ya creados.
- Rol inválido en `/permissions role` → error con los valores válidos.
- `app.gate` ausente (tests o arranque incompleto) → mensaje, sin excepción.
- `OPERATOR` y `always`: se permite la llamada actual, pero no se persiste.
- `VIEWER` y tools MCP: se deniegan por no estar en la lista de lectura.

## 8. Contratos e interfaces afectados

- `PermissionGate.check(tool_name, arguments, *, user_id=None, user_role=None)`
  mantiene su firma.
- `_role_allows()` se sustituye por un techo interno que devuelve
  `Decision | None` (sin contrato público).
- `/permissions` amplía su salida y acepta el subcomando `role`.
- No se toca `BaseTool` ni el formato de `ToolResult`.

## 9. Impacto arquitectónico y alcance técnico

- `app/core/harness/permissions.py`: constantes de lectura/sensibles y techo de
  rol aplicado antes de `ALLOW`/firmas.
- `app/tui/commands.py`: subcomando `/permissions role` y visualización de la
  matriz.
- `tests/core/test_permission_auth.py` y `tests/tui/test_commands.py`.
- `docs/adr/0005-roles-permission-gate.md`,
  `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md` y
  `docs/herramientas.md`.

## 10. Riesgos y dependencias

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Bloquear un flujo legítimo de `OPERATOR` | Media | Medio | Solo afecta a tools sensibles; el defecto sigue siendo `ADMIN` |
| `always` deja de persistir para `OPERATOR` y sorprende | Baja | Bajo | Documentarlo en `/permissions` y en la ayuda |
| Cambiar rol desde la TUI se interpreta como autenticación | Baja | Medio | Avisar de que es un cambio local de sesión, no una frontera de identidad |
| Tools MCP de solo lectura denegadas a `VIEWER` | Media | Bajo | Lista de lectura explícita y ampliable en una tarea futura |

## 11. Dudas abiertas (Clarify)

- [x] ¿Se elimina `UserRole` o se implementa? → **Resuelta:** se implementa;
  hay embedding y auditoría que ya lo usan.
- [x] ¿`OPERATOR` se bloquea del todo en tools sensibles? → **Resuelta:** no;
  se fuerza `ASK` (aprobación explícita) y no se persiste `always`.
- [x] ¿El rol se persiste o se configura por entorno? → **Resuelta:** no se
  persiste; `/permissions role` es un cambio local de sesión para pruebas.
- [x] ¿Qué pasa con tools desconocidas? → **Resuelta:** `VIEWER` las deniega
  (fail-closed); el resto sigue su política.

## 12. Plan de validación

| CA | Evidencia prevista | Tipo |
|---|---|---|
| CA-1 | matriz en este spec y en el blueprint | documental |
| CA-2 | `tests/core/test_permission_auth.py` (VIEWER) | unitario |
| CA-3 | `tests/core/test_permission_auth.py` (OPERATOR + broker) | unitario |
| CA-4 | `tests/core/test_permission_auth.py` (ADMIN) | unitario |
| CA-5 | `tests/core/test_permission_auth.py` (tool desconocida) | unitario |
| CA-6 | `tests/tui/test_commands.py` + prueba en TUI | unitario + manual |
| CA-7 | assert sobre `audit_log` | unitario |

## 13. Estado y trazabilidad

- **Estado:** `done` (2026-12-11). `uv run tom test` → 982 passed, cobertura 100 %.
- **CA ↔ test:**
  - CA-1 → matriz en este spec, `PRODUCT_BLUEPRINT/02_COMPONENTS/02_permission_gate.md` y `docs/adr/0005-roles-permission-gate.md`.
  - CA-2 → `tests/core/test_permission_auth.py::test_viewer_denies_sensitive_even_with_allow_and_persisted` y `::test_gate_denies_sensitive_tool_for_viewer`.
  - CA-3 → `tests/core/test_permission_auth.py::test_operator_sensitive_requires_explicit_approval` y `::test_operator_sensitive_uses_broker_without_persisting_always`.
  - CA-4 → `tests/core/test_permission_auth.py::test_admin_keeps_allow_and_persisted_for_sensitive_tools`.
  - CA-5 → `tests/core/test_permission_auth.py::test_unknown_tool_is_denied_for_viewer_only`.
  - CA-6 → `tests/tui/test_commands.py::test_cmd_permissions_shows_role_and_matrix`, `::test_cmd_permissions_role_without_value_shows_matrix`, `::test_cmd_permissions_role_changes_gate`, `::test_cmd_permissions_role_rejects_invalid_value` y `::test_cmd_permissions_role_without_gate`; prueba manual en TUI.
  - CA-7 → `tests/core/test_permission_auth.py::test_role_override_per_call_also_uses_the_ceiling` y asserts de `user_role` en los tests de CA-2..CA-5.
- **Riesgo residual:** `/permissions role` es un cambio local de sesión, no una frontera de identidad; los gates hijos creados antes conservan el rol anterior.
