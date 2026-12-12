---
id: SPEC-0004
title: Comando /review con subagente aislado
status: done
task: P1.0
created: 2026-12-11
updated: 2026-12-12
related_adr: null
---

# SPEC-0004 — Comando `/review` con subagente aislado

> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · RNF = requisito no funcional
> · TUI = terminal user interface · ADR = architecture decision record · LLM = large language model.

## 1. Contexto y problema

Revisar un cambio antes de commitear exige leer el diff completo y, a la vez,
mantener el contexto de la conversación que lo originó. Ese contexto sesga la
revisión: el agente tiende a justificar lo que acaba de escribir. Además, los
comandos actuales de la TUI no ofrecen una revisión independiente del diff.

Hoy la alternativa manual es pedir al agente principal que revise, pero
comparte historial, puede editar archivos sin querer y mezcla la revisión con
la conversación.

## 2. Objetivo y no-objetivos

- **Objetivo:** añadir `/review`, que recoge el diff actual (índice, worktree y
  archivos nuevos), lo envía a un subagente con **contexto limpio** y
  herramientas de **solo lectura**, y muestra sus hallazgos sin editar nada.
- **Fuera de alcance:**
  - Aplicar correcciones o crear commits automáticamente.
  - Un cargador genérico de comandos definidos por el usuario.
  - Streaming token a token de la revisión.
  - Autenticación o roles nuevos: `/review` usa el gate existente.
  - Revisar ramas o commits distintos del estado de trabajo actual.

## 3. Escenarios de uso

- **Revisión antes de commit:** `/review` analiza todo el diff y devuelve
  hallazgos priorizados con `archivo:línea`, sin tocar el repositorio.
- **Revisión enfocada:** `/review seguridad y concurrencia` añade ese foco a la
  tarea sin cambiar el contexto limpio.
- **Sin cambios:** `/review` avisa de que no hay diff y no llama al LLM.
- **Fuera de git:** `/review` informa de que no es un repositorio y no rompe la
  TUI.
- **El subagente necesita contexto:** puede leer archivos con `read_file` o
  listar directorios, pero no dispone de `bash`, `write_file` ni `edit_file`.

## 4. Requisitos funcionales

- **RF-1:** `/review [foco]` aparece en `/help` y en el autocompletado.
- **RF-2:** el comando recoge `git diff --cached`, `git diff` y el contenido de
  los archivos no rastreados, incluidos los que están dentro de carpetas nuevas
  (`git status --porcelain -z --untracked-files=all`, que no entrecomilla rutas).
  Los binarios (byte nulo en cualquier posición de la muestra) se mencionan y se
  omiten; los symlinks y las rutas que resuelven fuera del repositorio se
  descartan.
- **RF-3:** la revisión se ejecuta en un `AgentLoop` nuevo con un
  `ContextManager` nuevo; no recibe mensajes del contexto principal.
- **RF-4:** el subagente solo registra tools de lectura: `read_file`,
  `read_text_file`, `list_dir`, `list_directory` y `read_document`.
- **RF-5:** las instrucciones del revisor se cargan de
  `.agents/commands/review.md`; si falta o está vacío, se informa del error.
- **RF-6:** el resultado se muestra como hallazgos y **no** se aplica ninguna
  edición ni commit.
- **RF-7:** un diff vacío, un fallo de git, un LLM ausente o un error del
  subagente se reportan en el chat sin tumbar la TUI.
- **RF-8:** el prompt exige severidad, `archivo:línea`, explicación y
  corrección sugerida; si no hay hallazgos, debe decirlo explícitamente.

## 5. Requisitos no funcionales

- **Aislamiento:** el subagente no hereda historial; el contexto principal no
  se modifica. Se comparte el LLM y el gate, no la conversación.
- **Seguridad:** el subagente no puede escribir ni ejecutar comandos; el gate
  hijo marca las tools de lectura como `ALLOW` y comparte el broker del padre,
  pero fuerza `DENY` para `bash`, `write_file` y `edit_file` aunque el padre las
  permita. Git se ejecuta fuera del gate porque es una lectura local que inicia
  el usuario, no una tool que pida el LLM; esta excepción queda documentada.
- **Coste:** el diff se limita a un máximo de caracteres; los archivos nuevos se
  leen como máximo `MAX_UNTRACKED_BYTES + 1` (nunca el archivo entero) y, si se
  trunca, se indica en el prompt.
- **Contexto:** el `ContextManager` del revisor usa `NoneStrategy`: compactar
  antes de la primera llamada sustituiría el diff por un resumen.
- **Modelo:** tras `/model`, `/review` crea un cliente con el modelo vigente; al
  terminar cierra ese cliente y el efímero que la TUI crea por comando. El
  `llm` que recibe la TUI usa el modelo por defecto del proveedor. El prompt
  trata el diff como datos no confiables.
- **Robustez:** git se ejecuta con timeout y sin `shell=True`; los errores se
  convierten en mensajes de sistema.
- **Mantenibilidad:** la lógica vive en `app/tui/review.py`; `commands.py` solo
  enruta el comando.

## 6. Criterios de aceptación (verificables)

- **CA-1:** `/review` está en `AVAILABLE_COMMANDS` y en la tabla de `/help`.
- **CA-2:** `collect_review_diff()` incluye cambios staged, unstaged y archivos
  nuevos, también dentro de carpetas nuevas; devuelve vacío sin cambios; falla
  con mensaje claro fuera de git.
- **CA-3:** `run_review()` crea un `ContextManager` limpio (solo el system
  prompt del revisor; la tarea la añade `AgentLoop.run`), no reutiliza el
  contexto principal y registra únicamente tools de lectura.
- **CA-4:** `run_review()` usa el prompt de `.agents/commands/review.md` y
  añade el foco opcional a la tarea.
- **CA-5:** sin LLM, sin prompt o sin diff se lanza `ReviewError`; el handler
  muestra el mensaje sin excepción.
- **CA-6:** un error inesperado del subagente se reporta en el chat sin romper.
- **CA-7:** `uv run tom test` pasa con cobertura 100 %.

## 7. Casos borde y errores

- Repositorio sin commits: se usan `git diff`/`git diff --cached`; no se exige
  `HEAD`.
- Archivo nuevo binario: se nombra y se omite su contenido.
- Symlink no rastreado o ruta que resuelve fuera del repositorio: se omite.
- Archivo nuevo mayor que el tope: se trunca y se marca `[ARCHIVO TRUNCADO]`.
- Diff mayor que el límite: se trunca y se avisa al revisor.
- `app.registry` ausente: se ejecuta sin tools de lectura.
- `app.gate` ausente: se crea un gate con las tools de lectura en `ALLOW` y las
  sensibles en `DENY`.
- Comando con espacios: todo lo que sigue a `/review` es el foco.
- Prompt ausente en `.agents/commands/review.md`: error accionable.

## 8. Contratos e interfaces afectados

- Nuevo módulo `app/tui/review.py`: `collect_review_diff`, `load_review_prompt`,
  `build_review_tools`, `_build_review_gate`, `_resolve_provider_name`,
  `_resolve_model_name`, `_select_review_llm`, `run_review`, `ReviewError`,
  `REVIEW_TOOL_NAMES`.
- `app/tui/commands.py`: rama `/review` y filas en `/help`/autocompletado.
- `.agents/commands/review.md`: prompt versionado del revisor.
- No cambian `BaseTool`, `BaseLLM` ni `PermissionGate.check()`.

## 9. Impacto arquitectónico y alcance técnico

- `app/tui/review.py`: recolección del diff, prompt y subagente aislado.
- `app/tui/commands.py`: enrutado y mensajes de progreso/error.
- `tests/tui/test_review.py` y `tests/tui/test_commands.py`.
- `docs/herramientas.md` y `PRODUCT_BLUEPRINT/02_COMPONENTS/05_subagents.md`.
- Sin ADR: reutiliza el patrón de subagentes aislados ya existente.

## 10. Riesgos y dependencias

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Prompt demasiado grande por un diff enorme | Media | Medio | tope de caracteres y aviso de truncado |
| El subagente intenta editar | Baja | Alto | no se registran `bash`/`write_file`/`edit_file` |
| Falsa sensación de revisión completa | Media | Medio | el prompt pide citar archivos y declarar límites |
| Dependencia de `git` en el PATH | Baja | Bajo | error claro si no está o no es repo |
| Coste del LLM en cada `/review` | Media | Bajo | el usuario decide cuándo invocarlo; una pasada de revisión con hasta 6 iteraciones de tools |

## 11. Dudas abiertas (Clarify)

- [x] ¿Debe poder editar si el usuario lo pide? → **Resuelta:** no en este
  comando; el usuario puede pedir después al agente principal que aplique los
  cambios. `/review` es de solo lectura.
- [x] ¿Se revisan archivos no rastreados? → **Resuelta:** sí, como archivos
  nuevos, con omisión de binarios.
- [x] ¿Se reutiliza el contexto principal? → **Resuelta:** no; contexto nuevo
  para evitar sesgo de la conversación.
- [x] ¿Se implementa un cargador genérico de comandos? → **Resuelta:** no; el
  alcance es `/review` y su prompt en `.agents/commands/review.md`.

## 12. Plan de validación

| CA | Evidencia prevista | Tipo |
|---|---|---|
| CA-1 | test de `/help` y `AVAILABLE_COMMANDS` | unitario |
| CA-2 | `tests/tui/test_review.py` con repo temporal | unitario |
| CA-3 | inspección del `ContextManager` y del `ToolRegistry` | unitario |
| CA-4 | prompt temporal + foco en la tarea | unitario |
| CA-5 | tests de `ReviewError` y handler | unitario |
| CA-6 | handler con excepción inesperada | unitario |
| CA-7 | `uv run tom test` | suite completa |

Evidencia registrada el 2026-12-12: `uv run tom test` → **1024 passed, 100.00 %**
(cobertura de `app/tui/review.py`: 100 %). Revisión real con el proveedor
configurado sobre el diff de trabajo: primera pasada detectó falsos positivos
porque el revisor no veía ramas no modificadas; tras ajustar el prompt para leer
archivos y no afirmar lo no verificado, y tras corregir la recolección
(`--untracked-files=all`, binarios con nulo en cualquier posición, contención de
symlinks), las pasadas posteriores se centraron en hallazgos verificables y
motivaron los ajustes finales de esta spec.
