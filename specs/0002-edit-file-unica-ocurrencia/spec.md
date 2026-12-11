---
id: SPEC-0002
title: Edición de una sola ocurrencia en EditFileTool
status: done
task: P0.2
created: 2026-12-11
updated: 2026-12-11
related_adr: null
---

# SPEC-0002 — Edición de una sola ocurrencia en `EditFileTool`

> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · RNF = requisito no funcional · TUI = terminal user interface · ADR = architecture decision record.

## 1. Contexto y problema

`EditFileTool` aplica cada edición con `content.replace(old_text, new_text)`.
`str.replace` sin `count` sustituye **todas** las ocurrencias. El contrato de la
tool habla de una edición concreta, pero la semántica real es global: si el
texto aparece varias veces, se corrompe el archivo sin avisar.

## 2. Objetivo y no-objetivos

- **Objetivo:** aplicar una edición solo cuando `old_text` aparece exactamente
  una vez; en cualquier otro caso, rechazar la edición sin escribir.
- **Fuera de alcance:** rediseñar el formato de `edits`, añadir edición por
  rangos de línea o una herramienta de parcheo tipo diff.

## 3. Escenarios de uso

- **Feliz:** el archivo contiene `old_text` una vez y se sustituye por
  `new_text`.
- **Error:** `old_text` no existe o aparece varias veces; la tool devuelve
  `success=False` y el archivo queda intacto.

## 4. Requisitos funcionales

- **RF-1:** antes de reemplazar, contar ocurrencias de `old_text` en el
  contenido actual.
- **RF-2:** si el conteo es distinto de 1, devolver
  `ToolResult(success=False, error=...)` con un motivo claro (0 vs varias).
- **RF-3:** aplicar los cambios de forma atómica: si una edición de la lista
  falla, no se escribe ninguna.
- **RF-4:** mantener el mensaje de éxito con el número de ediciones aplicadas.

## 5. Requisitos no funcionales

- **Integridad de datos:** nunca escribir un archivo si una edición es
  ambigua o no se encuentra.
- **Compatibilidad:** no cambia la firma de `EditFileTool.run` ni el esquema.
- **Observabilidad:** registrar el rechazo con `logger` incluyendo el path y el
  motivo, sin volcar el contenido completo.

## 6. Criterios de aceptación (verificables)

- **CA-1:** `old_text` presente una vez → se reemplaza y `success=True`.
- **CA-2:** `old_text` ausente → `success=False`, archivo sin cambios.
- **CA-3:** `old_text` presente dos o más veces → `success=False`, archivo sin
  cambios.
- **CA-4:** lista de varias ediciones donde una falla → no se escribe ninguna.
- **CA-5:** el mensaje de error distingue "no encontrado" de "ambiguo/varias
  ocurrencias".

## 7. Casos borde y errores

- `old_text` vacío (rechazar; un reemplazo vacío es ambiguo por definición).
- `old_text == new_text`.
- Varias ediciones que se solapan sobre el mismo fragmento.
- Archivo inexistente o ruta fuera del `base_dir`.
- Error de escritura (permisos, disco).

## 8. Contratos e interfaces afectados

`EditFileTool.run(path: str, edits: list[dict]) -> ToolResult` mantiene la firma.
Cambia la semántica interna de aplicación: de "replace global" a "replace
único y atómico". No se toca `BaseTool`.

## 9. Impacto arquitectónico y alcance técnico

- `app/tools/filesystem.py`: validación de conteo y aplicación atómica de la
  lista de ediciones.
- `tests/core/test_tools.py`: regresiones de CA-1..CA-5.
- Sin cambios de arquitectura ni ADR.

## 10. Riesgos y dependencias

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Romper usos que dependían del reemplazo global | Baja | Medio | Buscar usos en tests y documentar el cambio de semántica |
| Ediciones que se solapan y ahora fallan | Media | Bajo | Rechazar con mensaje claro; el usuario divide la edición |

## 11. Dudas abiertas (Clarify)

- [x] ¿Se permite reemplazo global como opción? → **Resuelta:** no en esta
  iteración; si se necesita, será una tool/flat distinto y explícito.
- [x] ¿Se escribe si una edición de la lista falla? → **Resuelta:** no; la
  operación es atómica.

## 12. Plan de validación

| CA | Evidencia prevista | Tipo |
|---|---|---|
| CA-1 | test de reemplazo único | unitario |
| CA-2 | test de texto ausente | unitario |
| CA-3 | test de texto repetido | unitario |
| CA-4 | test de lista con una edición inválida | unitario |
| CA-5 | assert sobre el mensaje de error | unitario |

## 13. Trazabilidad al cerrar

- [x] **CA-1:** `tests/core/test_tools.py::test_edit_file_applies_edits`.
- [x] **CA-2:** `tests/core/test_tools.py::test_edit_file_rejects_invalid_input` (caso `no está`).
- [x] **CA-3:** `tests/core/test_tools.py::test_edit_file_rejects_ambiguous_text`.
- [x] **CA-4:** `tests/core/test_tools.py::test_edit_file_is_atomic_when_an_edit_fails` y `test_edit_file_rejects_overlapping_edits`.
- [x] **CA-5:** `tests/core/test_tools.py::test_edit_file_distinguishes_missing_from_ambiguous`.
- [x] Diff de permisos coherente: `tests/core/test_permissions.py::test_permission_gate_diff_edit_ambiguous`.
- [x] `tasks/completadas.md` registra la evidencia.
- [x] Spec actualizado a `done`.
- [x] Sin cambios de arquitectura ni ADR.
- [x] `docs/herramientas.md` y el blueprint describen la ocurrencia única.
