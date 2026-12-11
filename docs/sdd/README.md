# Guía operativa de SDD

> Cómo aplicamos **Spec-Driven Development** en el Agent Harness. Documento corto para el día a día; el método completo y los diagramas están en [`PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md`](../../PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md).

## Siglas

| Sigla | Significado |
|---|---|
| **SDD** | Spec-Driven Development |
| **CA** | Criterio de Aceptación |
| **DoR** | Definition of Ready |
| **DoD** | Definition of Done |
| **ADR** | Architecture Decision Record |
| **TDD** | Test-Driven Development |
| **TUI** | Terminal User Interface |

## En 30 segundos

1. Elige el nivel del cambio (tabla de abajo).
2. Si es nivel medio/alto, crea `specs/NNNN-slug/spec.md` desde la plantilla.
3. Rellena objetivo, fuera de alcance, CA verificables y casos borde.
4. Resuelve dudas y pasa el spec a `clarified`.
5. Implementa con TDD.
6. Valida cada CA y registra la evidencia en `tasks/completadas.md`.

## Niveles

| Cambio | Spec | Plan | Tasks | ADR |
|---|---|---|---|---|
| Typo/docs/refactor mecánico | ❌ | ❌ | ❌ | ❌ |
| Bugfix acotado | Ligero | ❌ | ❌ | ❌ |
| Feature pequeña | ✅ | En el spec | En el spec | ❌ |
| Feature media/grande | ✅ | ✅ | ✅ | Si toca arquitectura |
| Arquitectura/seguridad/datos | ✅ | ✅ | ✅ | ✅ |

## Comandos y rutas

```text
specs/README.md                         método, convenciones e índice
specs/CONSTITUTION.md                   principios y quality gates
specs/_templates/spec.md                plantilla principal
specs/_templates/plan.md                plan técnico
specs/_templates/tasks.md               desglose de tareas
specs/NNNN-slug/spec.md                 spec concreto
```

## Checklist antes de codificar

- [ ] Existe spec (o justificación de nivel ligero).
- [ ] Objetivo y fuera de alcance escritos.
- [ ] CA verificables (cada uno mapeable a test o TUI).
- [ ] Casos borde identificados.
- [ ] Contratos/interfaces afectados listados.
- [ ] Dudas resueltas (`status: clarified`).
- [ ] Tarea enlazada en `tasks/pendientes.md` con `Spec: SPEC-NNNN`.

## Checklist al cerrar

- [ ] Todos los CA verificados y trazados.
- [ ] `uv run tom test` al 100%.
- [ ] `uv run tom test-integration` si toca MCP/A2A/HTTP.
- [ ] Prueba en TUI documentada en `tasks/completadas.md`.
- [ ] Spec actualizado si cambió el alcance.
- [ ] Blueprint/ADR actualizados si cambió la arquitectura.

## Principios que no se negocian

- La spec describe **qué** y **para quién**; el plan describe **cómo**.
- Una spec es un artefacto vivo: si cambia el alcance, se actualiza.
- La calidad de la spec condiciona la calidad del resultado.
- No se sobre-especifica: el coste de refinar la spec debe ser menor que el de corregir un malentendido.
