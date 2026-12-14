# Specs — Spec-Driven Development (SDD)

> Carpeta de especificaciones del Agent Harness. Cada cambio relevante empieza aquí antes de tocar código.
> El método completo, el porqué y los diagramas están en `PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md`. La guía operativa corta está en `docs/sdd/README.md`.

## Siglas

| Sigla | Significado |
|---|---|
| **SDD** | Spec-Driven Development (desarrollo guiado por especificaciones) |
| **CA** | Criterio de Aceptación (`CA-1`, `CA-2`, …) |
| **RF** | Requisito Funcional |
| **RNF** | Requisito No Funcional |
| **DoR** | Definition of Ready (definición de preparada) |
| **DoD** | Definition of Done (definición de terminada) |
| **ADR** | Architecture Decision Record (registro de decisión de arquitectura) |
| **TDD** | Test-Driven Development (desarrollo guiado por tests) |
| **TUI** | Terminal User Interface (interfaz de usuario de terminal) |

> El resto de siglas del proyecto están en el [glosario](../PRODUCT_BLUEPRINT/00_FOUNDATION/02_glosario.md).

## 1. Qué es SDD en este proyecto

**Spec-Driven Development** es una metodología *spec-first*: la especificación (qué y para quién) se escribe y se acuerda antes de implementar, y luego se usa como fuente de verdad para el diseño, el código, los tests y la validación. No es documentación decorativa: es el contrato que permite que humanos y agentes de IA trabajen sobre la misma intención.

Adoptamos el nivel **spec-anchored**:

- La spec se escribe **antes** de implementar.
- La spec **evoluciona** con el software (es un artefacto vivo, versionado en Git).
- Los **tests** son el puente entre la spec y el código.
- **No** usamos *spec-as-source*: cambiar la spec no regenera código automáticamente.

Esto sigue las recomendaciones de Microsoft ("right-size the process", "spec quality = output quality") y de IBM (espectro spec-first / spec-anchored / spec-as-source, evitar la ingeniería excesiva).

## 2. Estructura

```text
specs/
├── README.md                 # este archivo: método, convenciones e índice
├── CONSTITUTION.md           # principios estables y quality gates
├── _templates/
│   ├── spec.md               # plantilla principal (obligatoria)
│   ├── plan.md               # diseño técnico (nivel medio/alto)
│   └── tasks.md              # desglose de implementación (nivel medio/alto)
└── NNNN-slug-corto/
    ├── spec.md               # qué y para qué (siempre)
    ├── plan.md               # cómo (solo nivel medio/alto)
    └── tasks.md              # unidades de trabajo (solo nivel medio/alto)
```

## 3. Convenciones

- **Nombre de carpeta:** `NNNN-slug-corto`, con `NNNN` global y cuatro dígitos (`0001`, `0002`, …). Es independiente de los IDs de tarea (`P0.1`, `P1.2`, …).
- **Vínculo con la tarea:** el front-matter del `spec.md` incluye `task: P0.1`. La tarea de `tasks/pendientes.md` incluye `Spec: SPEC-0001`.
- **Idioma:** español, coherente con el resto de la documentación del proyecto.
- **Referencias:** archivos y símbolos, nunca números de línea.
- **Un spec por cambio:** no se mezclan dos funcionalidades no relacionadas en el mismo spec.

## 4. Estados de un spec

| Estado | Significado | Puede implementarse |
|---|---|---|
| `draft` | Se está escribiendo; puede faltar información | ❌ |
| `clarified` | Objetivo, alcance, CA y casos borde resueltos | ✅ |
| `planned` | Existe `plan.md` (nivel medio/alto) | ✅ |
| `in-progress` | Hay implementación en curso | ✅ |
| `done` | Todos los CA verificados y trazados a tests | — |
| `obsolete` | Reemplazado por otro spec o ya no aplica | — |

Regla: **no se empieza a codificar con un spec en `draft`**. Primero se resuelven las dudas (sección *Clarify*) y se pasa a `clarified`.

## 5. Ciclo de trabajo

1. **Specify** — copia `_templates/spec.md` a `specs/NNNN-slug/spec.md` y rellena contexto, objetivo, escenarios, requisitos, CA, fuera de alcance y casos borde.
2. **Clarify** — resuelve dudas y dependencias en la sección 11; cambia el estado a `clarified`.
3. **Plan** — si el cambio es medio/alto, crea `plan.md` con el enfoque técnico, alternativas, archivos afectados y estrategia de tests.
4. **Tasks** — si aplica, crea `tasks.md` con unidades atómicas enlazadas a requisitos y CA.
5. **Implement** — TDD: test primero, luego código.
6. **Validate** — verifica cada CA contra un test o una prueba de TUI y registra la evidencia en `tasks/completadas.md`.

## 6. Niveles (right-sizing)

No todo necesita el ciclo completo. La tabla evita convertir SDD en burocracia.

| Tipo de cambio | `spec.md` | `plan.md` | `tasks.md` | ADR | Ejemplo |
|---|---|---|---|---|---|
| Typo, docs, refactor mecánico | ❌ | ❌ | ❌ | ❌ | Corregir un texto |
| Bugfix acotado | Ligero | ❌ | ❌ | ❌ | validar `skill_name` |
| Feature pequeña (1 módulo) | ✅ | Sección en el spec | Checklist en el spec | ❌ | Nueva tool simple |
| Feature media/grande | ✅ | ✅ | ✅ | Si toca arquitectura | agregar coste A2A |
| Cambio arquitectónico / seguridad / datos | ✅ | ✅ | ✅ | ✅ + blueprint | dividir `PermissionGate` |

**Criterio práctico:** si el cambio toca más de un módulo, define o modifica un contrato (`BaseLLM`, `BaseTool`, `MemoryStore`, `PricingSource`), añade una dependencia, afecta seguridad/datos o cruza la frontera TUI↔core, entra en nivel medio/alto.

## 7. Trazabilidad

Cada criterio de aceptación (`CA-n`) debe poder responderse con evidencia:

```text
CA-n  →  test (unitario/integración) o prueba de TUI  →  tasks/completadas.md
```

En el test se referencia el CA (`# CA-1`) o se documenta en `tasks/completadas.md`. Un spec no pasa a `done` si algún CA no tiene evidencia.

## 8. Índice de specs

| Spec | Título | Estado | Tarea | Plan |
|---|---|---|---|---|
| [0001](0001-load-skill-path-traversal/spec.md) | Validar `skill_name` en `LoadSkillTool` | `done` | P0.1 | — |
| [0002](0002-edit-file-unica-ocurrencia/spec.md) | Edición de una sola ocurrencia en `EditFileTool` | `done` | P0.2 | — |
| [0003](0003-roles-permisos-reales/spec.md) | Restricciones reales por rol en `PermissionGate` | `done` | P0.3 | [plan](0003-roles-permisos-reales/plan.md) |
| [0004](0004-comando-review/spec.md) | Comando `/review` con subagente aislado | `done` | P1.0 | [plan](0004-comando-review/plan.md) |
| [0005](0005-metadata-langfuse-dict/spec.md) | Enviar metadata real en la observación de Langfuse | `done` | P1.1 | — |

> Los specs nuevos se añaden a esta tabla al crearse. El estado se actualiza al cambiar de fase.

## 9. Plantillas y referencias

- Plantilla principal: [`_templates/spec.md`](_templates/spec.md)
- Plan técnico: [`_templates/plan.md`](_templates/plan.md)
- Desglose de tareas: [`_templates/tasks.md`](_templates/tasks.md)
- Principios y gates: [`CONSTITUTION.md`](CONSTITUTION.md)
- Guía corta: [`docs/sdd/README.md`](../docs/sdd/README.md)
- Documentación detallada en el blueprint: [`PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md`](../PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md)
