---
spec: SPEC-0004
status: approved
created: 2026-12-11
updated: 2026-12-11
---

# Plan técnico — SPEC-0004

> **Siglas:** CA = criterio de aceptación · LLM = large language model · TUI = terminal user interface.

## 1. Enfoque técnico

Se añade un módulo `app/tui/review.py` que concentra tres responsabilidades:
recolectar el diff con `git`, cargar el prompt versionado y ejecutar un
`AgentLoop` nuevo con un `ContextManager` limpio y un `ToolRegistry` de solo
lectura. `app/tui/commands.py` solo enruta `/review`, muestra el progreso y
presenta el resultado o el error. El prompt del revisor vive en
`.agents/commands/review.md` para poder ajustarlo sin tocar código.

## 2. Alternativas consideradas

| Alternativa | Ventajas | Inconvenientes | ¿Elegida? |
|---|---|---|---|
| A. Módulo `review.py` + subagente nuevo | aislamiento real, testeable, no ensucia `commands.py` | un módulo más | ✅ |
| B. Reutilizar `delegate_to_reviewer` | menos código | gate/tools fijados por la TUI, difícil de testear y de limitar a lectura | ❌ |
| C. Pedir al agente principal que revise | cero código | comparte historial y puede editar | ❌ |
| D. Cargador genérico de comandos markdown | extensible | fuera de alcance; más superficie de tests | ❌ |

## 3. Cambios por archivo/símbolo

| Archivo | Símbolo | Cambio |
|---|---|---|
| `app/tui/review.py` | `collect_review_diff` | staged + unstaged + archivos nuevos, con topes |
| `app/tui/review.py` | `load_review_prompt` | lee `.agents/commands/review.md` |
| `app/tui/review.py` | `build_review_tools` | solo tools de lectura |
| `app/tui/review.py` | `run_review` | `AgentLoop` + `ContextManager` nuevos |
| `app/tui/commands.py` | rama `/review` | progreso, resultado y errores |
| `app/tui/commands.py` | `AVAILABLE_COMMANDS` y `/help` | fila del comando |
| `tests/tui/test_review.py` | — | CA-2..CA-5 |
| `tests/tui/test_commands.py` | — | CA-1, CA-5, CA-6 |
| `.agents/commands/review.md` | — | prompt del revisor |
| `docs/herramientas.md` | — | uso y límites |
| `PRODUCT_BLUEPRINT/02_COMPONENTS/05_subagents.md` | — | variante de solo lectura |

## 4. Orden de implementación

1. Tests de recolección, prompt, aislamiento y handler (rojo).
2. `app/tui/review.py` con constantes y funciones.
3. Rama `/review` y ayuda en `commands.py`.
4. Prompt `.agents/commands/review.md`.
5. Cobertura al 100 % y verificación en TUI.
6. Documentación y blueprint.

## 5. Estrategia de tests

- **Recolección:** repo temporal con cambio staged, cambio unstaged y archivo
  nuevo; repo sin cambios; directorio fuera de git; binario; truncado.
- **Prompt:** archivo válido, ausente y vacío.
- **Subagente:** `AgentLoop` parcheado para inspeccionar: contexto limpio,
  tools de lectura, LLM recibido y foco incluido en la tarea.
- **Handler:** éxito, `ReviewError`, excepción inesperada, ayuda y
  autocompletado.
- **Integración manual:** `/review` en la TUI con un proveedor real.

## 6. Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| Diff enorme | `MAX_DIFF_CHARS` y tope por archivo nuevo |
| El revisor edita | registry sin `bash`/`write_file`/`edit_file` |
| Git no disponible | `ReviewError` con mensaje accionable |
| Tests lentos por git | repos temporales pequeños; parchear el resto |

## 7. Impacto en documentación

- [x] `docs/herramientas.md`
- [x] `PRODUCT_BLUEPRINT/02_COMPONENTS/05_subagents.md`
- [x] `specs/README.md` (índice)
- [x] `tasks/pendientes.md` / `tasks/completadas.md`
