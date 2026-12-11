---
spec: SPEC-NNNN
status: draft            # draft | reviewed | approved
created: YYYY-MM-DD
updated: YYYY-MM-DD
---

# Plan técnico — SPEC-NNNN

> Solo para nivel medio/alto. El plan responde *cómo* se implementa el *qué* ya acordado en `spec.md`.
> **Siglas:** CA = criterio de aceptación · TUI = terminal user interface · ADR = architecture decision record.

## 1. Enfoque técnico

Descripción del diseño elegido en 3–6 frases. Qué se toca y qué no.

## 2. Alternativas consideradas

| Alternativa | Ventajas | Inconvenientes | ¿Elegida? |
|---|---|---|---|
| A | … | … | ✅ |
| B | … | … | ❌ |

## 3. Cambios por archivo/símbolo

| Archivo | Símbolo | Cambio |
|---|---|---|
| `app/...` | `...` | … |
| `tests/...` | `...` | test de regresión |

## 4. Orden de implementación

1. Test de regresión (rojo).
2. Cambio mínimo (verde).
3. Refactor si hace falta.
4. Verificación en TUI.
5. Actualización de docs/blueprint.

## 5. Estrategia de tests

- Unitarios: …
- Integración: …
- TUI: …
- Casos borde cubiertos: …

## 6. Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| … | … |

## 7. Impacto en documentación

- [ ] `PRODUCT_BLUEPRINT` …
- [ ] `docs/` …
- [ ] ADR …
- [ ] `README.md` (si cambia el uso)
