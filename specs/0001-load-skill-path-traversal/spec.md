---
id: SPEC-0001
title: Validar skill_name en LoadSkillTool
status: done
task: P0.1
created: 2026-12-11
updated: 2026-12-11
related_adr: null
---

# SPEC-0001 — Validar `skill_name` en `LoadSkillTool`

> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · RNF = requisito no funcional · TUI = terminal user interface · ADR = architecture decision record.

## 1. Contexto y problema

`LoadSkillTool` carga el `SKILL.md` de una skill a partir de un `skill_name` que
proporciona el modelo. Hoy construye la ruta directamente:

```python
skill_path = self.skills_dir / skill_name / "SKILL.md"
```

Si `skill_name` contiene `..`, una ruta absoluta o separadores, la ruta resuelta
puede escapar de `.agents/skills` y leer un `SKILL.md` fuera del directorio
previsto. Es una frontera de confianza: el valor viene del LLM y no debe
interpretarse como una ruta arbitraria.

## 2. Objetivo y no-objetivos

- **Objetivo:** aceptar solo nombres de skill válidos y garantizar que la ruta
  leída queda dentro de `.agents/skills`.
- **Fuera de alcance:** rediseñar el descubrimiento de skills, cambiar el
  formato `SKILL.md` o añadir un sandbox de sistema operativo.

## 3. Escenarios de uso

- **Feliz:** el modelo pide `load_skill("improve-codebase-architecture")` y
  recibe el contenido de `.agents/skills/improve-codebase-architecture/SKILL.md`.
- **Error:** el modelo pide `load_skill("../../etc")` y recibe un
  `ToolResult(success=False)` con un mensaje claro, sin leer nada.

## 4. Requisitos funcionales

- **RF-1:** validar `skill_name` con un patrón de nombre plano equivalente a
  `^[A-Za-z0-9_-]+$` (mismo criterio que `_validate_session_id`).
- **RF-2:** comprobar que la ruta resuelta está dentro de `self.skills_dir`
  antes de leer.
- **RF-3:** mantener el mensaje de "skill no encontrada" con la lista de skills
  disponibles para nombres válidos que no existan.

## 5. Requisitos no funcionales

- **Seguridad:** ninguna entrada debe permitir lectura fuera de `.agents/skills`.
- **Compatibilidad:** no cambia la firma pública de `LoadSkillTool.run` ni el
  esquema de parámetros.
- **Observabilidad:** el rechazo se registra con `logger` sin volcar la ruta
  completa si puede contener información sensible.

## 6. Criterios de aceptación (verificables)

- **CA-1:** un nombre válido existente devuelve `success=True` y el contenido.
- **CA-2:** un nombre con `..` devuelve `success=False` y no lee archivos fuera
  del directorio.
- **CA-3:** una ruta absoluta o con separadores devuelve `success=False`.
- **CA-4:** un nombre válido inexistente devuelve `success=False` con la lista
  de skills disponibles.

## 7. Casos borde y errores

- `skill_name` vacío o solo espacios.
- `skill_name` con `/`, `\`, `..`, `~` o `:`.
- `skill_name` válido pero el directorio no existe.
- `SKILL.md` existe pero no se puede leer (permisos, encoding).

## 8. Contratos e interfaces afectados

`LoadSkillTool.run(skill_name: str) -> ToolResult` mantiene la firma. El cambio
es interno: validación previa y `ToolResult(success=False, error=...)` en los
rechazos. No se toca `BaseTool`.

## 9. Impacto arquitectónico y alcance técnico

- `app/tools/skills.py`: validación del nombre y comprobación de contención de
  ruta. Reutilizar el patrón de `app/core/harness/session.py`.
- `tests/core/test_tools.py` (o el test de skills existente): regresiones de
  CA-1..CA-4.
- Sin cambios de arquitectura ni ADR.

## 10. Riesgos y dependencias

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Romper nombres de skill legítimos con caracteres hoy aceptados | Baja | Medio | Verificar las skills instaladas antes de endurecer el patrón |
| Duplicar lógica de validación de rutas | Media | Bajo | Extraer helper reutilizable si aparece un tercer uso |

## 11. Dudas abiertas (Clarify)

- [x] ¿Se permite algún carácter especial? → **Resuelta:** no; solo
  `[A-Za-z0-9_-]`, coherente con las skills actuales.
- [x] ¿Debe fallar en silencio? → **Resuelta:** no; devolver error explícito y
  registrar el rechazo.

## 12. Plan de validación

| CA | Evidencia prevista | Tipo |
|---|---|---|
| CA-1 | test de carga de skill existente | unitario |
| CA-2 | test con `../../etc` | unitario |
| CA-3 | test con ruta absoluta y con `/` | unitario |
| CA-4 | test de nombre válido inexistente | unitario |

## 13. Trazabilidad al cerrar

- [x] **CA-1:** `tests/core/test_tools.py::test_load_skill_tool_success`.
- [x] **CA-2:** `tests/core/test_tools.py::test_load_skill_rejects_path_traversal` y `test_load_skill_rejects_symlink_escape`; prueba TUI en `tests/tui/test_app.py::test_app_expand_skills_rejects_symlink_escape`.
- [x] **CA-3:** `tests/core/test_tools.py::test_load_skill_rejects_invalid_names`.
- [x] **CA-4:** `tests/core/test_tools.py::test_load_skill_tool_not_found_lists_available`.
- [x] `tasks/completadas.md` registra la evidencia.
- [x] Spec actualizado a `done`.
- [x] Sin cambios de arquitectura ni ADR.
- [x] `docs/herramientas.md` describe la validación del nombre y de la ruta.
