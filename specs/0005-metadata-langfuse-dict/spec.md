---
id: SPEC-0005
title: Enviar metadata real en la observación de Langfuse
status: done
task: P1.1
created: 2026-12-12
updated: 2026-12-12
related_adr: null
---

# SPEC-0005 — Enviar metadata real en la observación de Langfuse

> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · RNF = requisito no funcional · TUI = terminal user interface · ADR = architecture decision record.

## 1. Contexto y problema

`AgentLoop.stream` abre una observación de Langfuse con
`start_as_current_observation(..., metadata={...})`. Ese literal es un `set`
con `Ellipsis`, no un `dict`, así que la generación `agent_stream` recibe una
metadata inválida. El fallo queda oculto porque Langfuse es opcional y la
observación es *best-effort*, pero la traza pierde el contexto del turno y el
SDK puede rechazar el payload.

## 2. Objetivo y no-objetivos

- **Objetivo:** enviar a Langfuse un `dict` válido y útil con el contexto del
  turno (`provider`, `model`, `max_iterations`).
- **Fuera de alcance:** rediseñar la observabilidad, añadir spans anidados,
  cambiar el cliente de Langfuse ni alterar la firma de `AgentLoop.stream`.

## 3. Escenarios de uso

- **Feliz:** con claves configuradas, la generación `agent_stream` muestra
  `provider`, `model` y `max_iterations` en su metadata.
- **Error:** con Langfuse desactivado (`langfuse is None`) el stream funciona
  igual y no se intenta abrir ninguna observación.
- **Degradación:** si Langfuse falla al actualizar o cerrar, el agente sigue
  respondiendo (comportamiento actual, ya cubierto por tests).

## 4. Requisitos funcionales

- **RF-1:** `metadata` debe ser un `dict` real con `provider`, `model` y
  `max_iterations`.
- **RF-2:** `model` usa `llm.model_name` cuando existe y `"unknown"` si no.
- **RF-3:** el resto del comportamiento del stream (timeout, hooks, uso,
  coste) no cambia.

## 5. Requisitos no funcionales

- **Compatibilidad:** `AgentLoop.stream` conserva su firma y los eventos que
  emite.
- **Observabilidad:** la metadata no incluye prompts, secretos ni datos
  personales; solo identificadores del modelo y límites del loop.
- **Robustez:** Langfuse sigue siendo opcional y *best-effort*.

## 6. Criterios de aceptación (verificables)

- **CA-1:** el test verifica que `start_as_current_observation` recibe
  `metadata` de tipo `dict` y con los valores esperados.
- **CA-2:** con `langfuse is None` no se abre observación y el stream emite
  `text_chunk` + `result` con normalidad.

## 7. Casos borde y errores

- LLM sin atributo `model_name`: se envía `"unknown"`.
- `provider_name` vacío: se envía el valor tal cual (el `AgentLoop` ya lo
  normaliza al construirse).
- Langfuse caído al abrir, actualizar o cerrar: no debe romper el stream.

## 8. Contratos e interfaces afectados

N/A. El cambio es interno a `AgentLoop.stream`; no toca `BaseLLM`, `BaseTool`
ni eventos públicos.

## 9. Impacto arquitectónico y alcance técnico

- `app/core/harness/loop.py`: sustituir `metadata={...}` por un `dict` real.
- `tests/core/test_agent_loop.py`: test de regresión que capture los kwargs de
  la observación y cubra el camino sin Langfuse.
- Sin cambios de arquitectura ni ADR.

## 10. Riesgos y dependencias

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Enviar datos sensibles en metadata | Baja | Medio | Limitar a provider/model/max_iterations |
| Depender de atributos no garantizados del LLM | Media | Bajo | `getattr(..., "model_name", "unknown")` |

## 11. Dudas abiertas (Clarify)

- [x] ¿Qué metadata enviar? → **Resuelta:** `provider`, `model` y
  `max_iterations`; son identificadores del turno, no contenido del usuario.
- [x] ¿Debe cambiar el comportamiento sin credenciales? → **Resuelta:** no; el
  camino `langfuse is None` se mantiene.

## 12. Plan de validación

| CA | Evidencia prevista | Tipo |
|---|---|---|
| CA-1 | `tests/core/test_agent_loop.py::test_loop_stream_sends_dict_metadata_to_langfuse` | unitario |
| CA-2 | `tests/core/test_agent_loop.py::test_loop_stream_without_langfuse_skips_observation` | unitario |
| Prueba TUI | `/trace` con `LLM_PROVIDER=fake` y Langfuse desactivado | manual |

## 13. Trazabilidad al cerrar

- [x] **CA-1:** `tests/core/test_agent_loop.py::test_loop_stream_sends_dict_metadata_to_langfuse`.
- [x] **CA-2:** `tests/core/test_agent_loop.py::test_loop_stream_without_langfuse_skips_observation`.
- [x] **Prueba TUI:** `AgentHarnessApp().run_test()` con `LLM_PROVIDER=fake`, `MEMORY_BACKEND=memory`, `DATA_DIR` temporal y claves de Langfuse vacías: `/trace` mostró la traza del turno (100/20/120) sin errores; con un Langfuse simulado, la observación recibió `{'provider': 'openrouter', 'model': 'fake-model', 'max_iterations': 3}`.
- [x] `tasks/completadas.md` registra la evidencia.
- [x] Spec actualizado a `done`.
- [x] Sin cambios de arquitectura ni ADR.
- [x] `docs/herramientas.md` describe la metadata de la generación.
