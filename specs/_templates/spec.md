---
id: SPEC-NNNN
title: <título corto y accionable>
status: draft            # draft | clarified | planned | in-progress | done | obsolete
task: P0.N               # ID en tasks/pendientes.md (o N/A si no aplica)
created: YYYY-MM-DD
updated: YYYY-MM-DD
related_adr: null        # docs/adr/NNNN-... si hay decisión arquitectónica
---

# SPEC-NNNN — <título>

> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · RNF = requisito no funcional · TUI = terminal user interface · ADR = architecture decision record.

## 1. Contexto y problema

Qué duele, a quién afecta y por qué ahora. Sin proponer todavía la solución.
Si existe un bug, describe el comportamiento observado y el esperado.

## 2. Objetivo y no-objetivos

- **Objetivo:** qué debe ser verdad al terminar.
- **Fuera de alcance:** qué NO se va a hacer en este cambio (explícito, evita scope creep).

## 3. Escenarios de uso

- Como <actor>, quiero <comportamiento>, para <beneficio>.
- **Escenario feliz:** …
- **Escenario de error:** …

## 4. Requisitos funcionales

- **RF-1:** …
- **RF-2:** …

## 5. Requisitos no funcionales

Seguridad, rendimiento, compatibilidad, observabilidad, accesibilidad, etc.
Marca `N/A` con motivo si no aplica.

## 6. Criterios de aceptación (verificables)

Cada criterio debe poder responderse con un test o una prueba de TUI.

- **CA-1:** …
- **CA-2:** …
- **CA-3:** …

## 7. Casos borde y errores

- Entrada vacía / inválida.
- Límites y concurrencia.
- Timeout, permisos, red.
- Qué debe pasar y qué mensaje/resultado se devuelve.

## 8. Contratos e interfaces afectados

Firmas, esquemas, eventos, formato de `ToolResult`, compatibilidad.
Si no se toca ningún contrato, escribir `N/A`.

## 9. Impacto arquitectónico y alcance técnico

Archivos y símbolos previstos (sin números de línea), patrones a usar y
por qué. Si hay decisión arquitectónica, enlaza el ADR.

## 10. Riesgos y dependencias

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| … | … | … | … |

## 11. Dudas abiertas (Clarify)

- [ ] … → **Resuelta:** …
- [ ] … → **Resuelta:** …

> El spec no pasa a `clarified` hasta que no queden dudas abiertas.

## 12. Plan de validación

| CA | Evidencia prevista | Tipo |
|---|---|---|
| CA-1 | `tests/...::test_...` | unitario |
| CA-2 | prueba de TUI `/...` | manual |
| CA-3 | `tests/integration/...` | integración |

## 13. Trazabilidad al cerrar

- [ ] Todos los CA verificados y enlazados a un test o a una prueba de TUI.
- [ ] `tasks/completadas.md` registra la evidencia.
- [ ] Spec actualizado si cambió el alcance.
- [ ] Blueprint/ADR actualizados si hubo cambio de arquitectura o comportamiento.
