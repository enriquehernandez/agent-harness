# Spec-Driven Development (SDD) en el Agent Harness

> **Estado:** adoptado el 2026-12-11 (ADR [0004](../../docs/adr/0004-adoptar-spec-driven-development.md)).
> **Documentos operativos:** [`specs/README.md`](../../specs/README.md), [`specs/CONSTITUTION.md`](../../specs/CONSTITUTION.md), [`docs/sdd/README.md`](../../docs/sdd/README.md).
> **Plantillas:** [`specs/_templates/`](../../specs/_templates/).
> Este documento explica el método, por qué se eligió y **cómo se está usando** en el proyecto.

---

## 0. Siglas

| Sigla | Significado |
|---|---|
| **SDD** | Spec-Driven Development |
| **CA** | Criterio de Aceptación |
| **RF** | Requisito Funcional |
| **RNF** | Requisito No Funcional |
| **DoR** | Definition of Ready |
| **DoD** | Definition of Done |
| **ADR** | Architecture Decision Record |
| **TDD** | Test-Driven Development |
| **TUI** | Terminal User Interface |
| **KPI** | Key Performance Indicator |

---

## 1. Resumen

El Agent Harness adopta **Spec-Driven Development (SDD)** en su variante **spec-anchored**: cada cambio relevante empieza con una especificación versionada que captura la intención (qué, para quién, criterios de aceptación y casos borde), y esa especificación evoluciona junto al código. Los tests son el puente que demuestra que lo implementado cumple lo especificado.

La adopción es **gradual y dimensionada**: no todos los cambios necesitan el ciclo completo. Un typo no lleva spec; un bugfix acotado lleva una spec ligera; una feature o un cambio arquitectónico lleva spec, plan, tareas y, si procede, ADR.

```text
Intención  →  Spec  →  Plan  →  Tareas  →  Código + Tests  →  Validación
   (humano)     (specs/)   (plan.md)   (tasks.md)      (TDD)        (DoD + TUI)
```

---

## 2. El problema que resuelve

Sin un artefacto compartido que preserve la intención, cada traspaso es una interpretación:

- de la necesidad del usuario a los requisitos;
- de los requisitos al diseño;
- del diseño a la implementación;
- de la implementación a la validación.

En un proyecto donde el trabajo lo aceleran agentes de IA, esa pérdida de significado se amplifica: el agente rellena huecos con suposiciones. Los síntomas típicos son:

| Síntoma | Consecuencia |
|---|---|
| Requisitos solo en la conversación | El agente implementa de más o de menos |
| Criterios de aceptación implícitos | No hay forma objetiva de saber si terminó |
| Casos borde no escritos | Se descubren en producción |
| Decisiones sin registrar | Se rediscuten una y otra vez |
| Alcance que crece sin control | Retrabajo y deuda |

SDD ataca la causa: **alinear primero, ejecutar después**.

---

## 3. Fuentes y modelo elegido

### 3.1 El espectro de SDD (IBM)

IBM describe tres niveles. No hay uno "mejor" en abstracto; depende del equipo y del riesgo.

| Nivel | Qué mantiene | Ventaja | Riesgo | ¿Elegido? |
|---|---|---|---|---|
| **Spec-first** | Spec antes de codificar; puede quedar obsoleta | Claridad inicial, poco mantenimiento | La spec miente con el tiempo | ❌ |
| **Spec-anchored** | Spec viva, sincronizada por tests | Equilibrio estructura/flexibilidad | Disciplina de mantenimiento | ✅ |
| **Spec-as-source** | La spec genera el código | Automatización máxima | No determinismo, rigidez | ❌ |

### 3.2 El ciclo de Microsoft (GitHub Spec Kit)

Microsoft propone siete pasos. El proyecto los mapea a su estructura existente:

| Paso | Qué produce | Dónde vive en este proyecto |
|---|---|---|
| **Constitution** | Principios y guardrails | `specs/CONSTITUTION.md` + `AGENTS.md` + DoD |
| **Specify** | Requisitos, escenarios, CA | `specs/NNNN-slug/spec.md` |
| **Clarify** | Dudas resueltas, dependencias | Sección 11 del spec (`Clarify`) |
| **Plan** | Arquitectura, flujos, restricciones | `specs/NNNN-slug/plan.md` (nivel medio/alto) |
| **Tasks** | Unidades implementables | `specs/NNNN-slug/tasks.md` + `tasks/pendientes.md` |
| **Implement** | Código y tests | `app/`, `tests/` (TDD) |
| **Validate** | Verificación contra la spec | `uv run tom test`, TUI, DoD |

### 3.3 Decisión

- **Modelo:** spec-anchored con **tres niveles** de proceso.
- **Idioma:** español.
- **Alcance:** cambios de comportamiento, features, seguridad, datos y arquitectura. Los typos y refactors mecánicos quedan fuera.
- **Herramienta:** no se añade dependencia; se replica el flujo con Markdown y la estructura actual. GitHub Spec Kit queda como referencia.

---

## 4. Ciclo de vida

```mermaid
flowchart TD
    A[Necesidad o bug] --> B{¿Nivel del cambio?}
    B -->|Typo / docs / mecánico| Z[Implementar directo]
    B -->|Bugfix acotado| C[Spec ligera]
    B -->|Feature / arquitectura| D[Spec completa]
    C --> E[Clarify: resolver dudas]
    D --> E
    E --> F[Plan técnico opcional]
    F --> G[Tareas atómicas]
    G --> H[Implementar con TDD]
    H --> I[Validar CA contra tests y TUI]
    I --> J{¿Todos los CA<br/>verificados?}
    J -->|No| H
    J -->|Sí| K[Spec done + DoD + completadas]
    Z --> K
```

**Regla de oro:** no se empieza a codificar con un spec en `draft`. Primero se clarifica (`clarified`).

---

## 5. Artefactos y responsabilidades

| Artefacto | Pregunta que responde | Dueño | Obligatorio |
|---|---|---|---|
| `specs/CONSTITUTION.md` | ¿Qué principios no se negocian? | Arquitectura | Sí (proyecto) |
| `spec.md` | ¿Qué y para quién? ¿Cómo sé que está bien? | Producto + ingeniería | Según nivel |
| `plan.md` | ¿Cómo lo implemento? ¿Qué alternativas hay? | Ingeniería | Nivel medio/alto |
| `tasks.md` | ¿En qué unidades lo divido? | Ingeniería | Nivel medio/alto |
| `docs/adr/` | ¿Por qué tomé esta decisión? | Arquitectura | Si hay decisión relevante |
| `tasks/pendientes.md` | ¿Qué trabajo queda? | Equipo | Sí |
| `tasks/completadas.md` | ¿Qué se hizo y cómo se verificó? | Equipo | Sí |
| `PRODUCT_BLUEPRINT` | ¿Cómo funciona el sistema? | Arquitectura | Al cambiar comportamiento |

---

## 6. Estructura de carpetas

```text
specs/
├── README.md                       # método, convenciones e índice
├── CONSTITUTION.md                 # principios y quality gates
├── _templates/
│   ├── spec.md
│   ├── plan.md
│   └── tasks.md
├── 0001-load-skill-path-traversal/
│   └── spec.md                     # piloto (P0.1)
└── 0002-edit-file-unica-ocurrencia/
    └── spec.md                     # piloto (P0.2)

docs/
├── sdd/
│   └── README.md                   # guía operativa corta
└── adr/
    └── 0004-adoptar-spec-driven-development.md
```

**Convención:** `NNNN-slug-corto`, con `NNNN` global e independiente de los IDs de tarea. El vínculo se hace con `task: P0.1` en el front-matter y `Spec: SPEC-0001` en la tarea.

---

## 7. Estados y transiciones

```mermaid
stateDiagram-v2
    [*] --> draft: se crea desde plantilla
    draft --> clarified: dudas resueltas
    clarified --> planned: existe plan.md
    planned --> in_progress: empieza implementación
    in_progress --> done: todos los CA verificados
    draft --> obsolete: ya no aplica
    clarified --> obsolete: reemplazado
    planned --> obsolete: reemplazado
    in_progress --> obsolete: cancelado
    done --> [*]
```

| Estado | Significado | ¿Se puede implementar? |
|---|---|---|
| `draft` | En redacción | ❌ |
| `clarified` | Alcance y CA resueltos | ✅ |
| `planned` | Con plan técnico | ✅ |
| `in-progress` | En ejecución | ✅ |
| `done` | CA verificados | — |
| `obsolete` | Reemplazado o cancelado | — |

---

## 8. Anatomía de un spec

| Sección | Contenido | Por qué importa |
|---|---|---|
| 1. Contexto y problema | Dolor, actor, comportamiento observado vs esperado | Evita resolver el problema equivocado |
| 2. Objetivo y no-objetivos | Qué sí y qué **no** | Contiene el scope creep |
| 3. Escenarios | Feliz y error | Alinea el comportamiento esperado |
| 4. Requisitos funcionales | RF-1, RF-2… | Base del plan y los tests |
| 5. Requisitos no funcionales | Seguridad, rendimiento, compatibilidad | Evita sorpresas de calidad |
| 6. Criterios de aceptación | CA-1, CA-2… verificables | Define "terminado" de forma objetiva |
| 7. Casos borde | Vacíos, límites, concurrencia, red | Donde viven los bugs |
| 8. Contratos afectados | Firmas, schemas, eventos | Detecta cambios incompatibles |
| 9. Impacto técnico | Archivos/símbolos previstos | Facilita el plan y la revisión |
| 10. Riesgos | Probabilidad, impacto, mitigación | Anticipa problemas |
| 11. Clarify | Dudas y resoluciones | Cierra ambigüedad antes de codificar |
| 12. Validación | CA ↔ test/TUI | Garantiza trazabilidad |

---

## 9. Right-sizing: cuándo aplicar cada nivel

```mermaid
flowchart TD
    A[Cambio propuesto] --> B{¿Toca >1 módulo<br/>o un contrato?}
    B -->|No| C{¿Cambia comportamiento?}
    C -->|No| D[Sin spec]
    C -->|Sí| E[Spec ligera]
    B -->|Sí| F{¿Arquitectura,<br/>seguridad o datos?}
    F -->|No| G[Spec + plan + tasks]
    F -->|Sí| H[Spec + plan + tasks + ADR]
```

| Tipo de cambio | `spec.md` | `plan.md` | `tasks.md` | ADR | Blueprint |
|---|---|---|---|---|---|
| Typo/docs/refactor mecánico | ❌ | ❌ | ❌ | ❌ | ❌ |
| Bugfix acotado | Ligero | ❌ | ❌ | ❌ | Si cambia comportamiento |
| Feature pequeña | ✅ | En el spec | En el spec | ❌ | ✅ |
| Feature media/grande | ✅ | ✅ | ✅ | Si toca arquitectura | ✅ |
| Seguridad/datos/arquitectura | ✅ | ✅ | ✅ | ✅ | ✅ |

**Criterio operativo:** toca más de un módulo, define o cambia un contrato (`BaseLLM`, `BaseTool`, `MemoryStore`, `PricingSource`), añade una dependencia, afecta seguridad/datos o cruza TUI↔core ⇒ nivel medio/alto.

---

## 10. Trazabilidad

```mermaid
flowchart LR
    RF[Requisito RF-n] --> CA[Criterio CA-n]
    CA --> T[Test unitario/integración]
    CA --> U[Prueba en TUI]
    T --> V[Validación]
    U --> V
    V --> D[DoD ✅]
    D --> C[tasks/completadas.md]
```

Cada `CA-n` debe poder responderse con evidencia. En el test se referencia el CA (`# CA-1`) o se documenta en `tasks/completadas.md`. Un spec no pasa a `done` si queda un CA sin evidencia.

---

## 11. Cómo se está usando en el proyecto

### 11.1 Flujo real de una tarea

1. La tarea está en `tasks/pendientes.md` con su `Spec: SPEC-NNNN` (o se crea el spec al arrancar).
2. Se copia `specs/_templates/spec.md` a `specs/NNNN-slug/spec.md`.
3. Se rellenan contexto, objetivo, fuera de alcance, CA y casos borde.
4. Se resuelven dudas y se pasa a `clarified`.
5. Si es nivel medio/alto, se crea `plan.md` (y `tasks.md` si aporta).
6. Se implementa con TDD: test de regresión primero.
7. Se valida contra `uv run tom test`, `uv run tom test-integration` (si aplica) y la TUI.
8. Se registra la evidencia en `tasks/completadas.md` y se marca el spec como `done`.

### 11.2 Relación con los documentos existentes

| Documento | Rol en SDD | No duplica |
|---|---|---|
| `AGENTS.md` | Reglas de comportamiento del agente; exige SDD | No repite el método, lo ordena |
| `tasks/DEFINITION_OF_DONE.md` | Puerta de cierre + Definition of Ready | No repite la plantilla del spec |
| `checks/tests.md` | Checklist operativo de validación | No repite el ciclo |
| `specs/README.md` | Método, convenciones e índice | No repite principios |
| `PRODUCT_BLUEPRINT` | Cómo funciona el sistema | No repite tareas ni IDs |

### 11.3 Ejemplo aplicado: SPEC-0001

El primer piloto es [`0001-load-skill-path-traversal`](../../specs/0001-load-skill-path-traversal/spec.md), que corresponde a la tarea **P0.1**:

| Elemento | Contenido |
|---|---|
| Problema | `LoadSkillTool` construye la ruta con un `skill_name` no confiable |
| Objetivo | Validar el nombre y contener la ruta en `.agents/skills` |
| CA | Nombre válido carga; `..`, ruta absoluta y separadores se rechazan |
| Nivel | Bugfix de seguridad → spec ligera |
| Validación | Tests unitarios de CA-1..CA-4 |
| Estado | `clarified` (pendiente de implementar) |

El segundo piloto es [`0002-edit-file-unica-ocurrencia`](../../specs/0002-edit-file-unica-ocurrencia/spec.md) (**P0.2**), que fija la semántica de edición atómica y única.

### 11.4 Ejemplo de frontera entre spec y plan

- **Spec (qué):** "una edición solo se aplica si `old_text` aparece exactamente una vez".
- **Plan (cómo):** "contar ocurrencias, rechazar 0 o >1, aplicar la lista de forma atómica y devolver `ToolResult(success=False)`".

La spec no impone la implementación; el plan sí la concreta.

---

## 12. Roles y responsabilidades

| Rol | Responsabilidad en SDD |
|---|---|
| **Producto / usuario** | Definir problema, escenarios y prioridad |
| **Arquitectura** | Constitution, plan, ADR y coherencia con el blueprint |
| **Ingeniería** | Spec, plan, tasks, TDD y validación |
| **Agente de IA** | Ejecutar el ciclo, respetar la constitución y no inventar requisitos |
| **Revisión** | Verificar que la implementación cumple los CA, no solo que compila |

---

## 13. Quality gates

| Gate | Cuándo | Evidencia |
|---|---|---|
| Spec clarificada | Antes de implementar | `status: clarified` |
| Plan técnico | Nivel medio/alto | `plan.md` revisado |
| TDD | Antes del código | test en rojo → verde |
| Tests + cobertura | Al cerrar | `uv run tom test` al 100% |
| Integración | Si toca MCP/A2A/HTTP | `uv run tom test-integration` |
| TUI | Si hay superficie visible | pasos y resultado en `tasks/completadas.md` |
| Trazabilidad | Al cerrar | CA ↔ test ↔ completadas |
| Docs/ADR | Si cambia arquitectura/comportamiento | blueprint/ADR actualizados |
| Commit | Solo con aprobación | `git diff` revisado |

---

## 14. Estado de adopción

| Fase | Contenido | Estado |
|---|---|---|
| **0. Estructura** | `specs/`, plantillas, constitución, guía, ADR y docs | ✅ Hecha (2026-12-11) |
| **1. Piloto** | Specs de P0.1 y P0.2 como ejemplo real | ✅ Hecha |
| **2. Adopción** | DoR y `Spec:` en tareas nuevas de nivel medio/alto | 🔄 En curso |
| **3. Automatización** | `spec-check` y validación en CI/pre-commit | ⛔ Pendiente (P2.22) |
| **4. Dogfooding** | Skill `spec-driven-development` y comando `/spec` | ⛔ Pendiente (P2.22) |
| **5. Revisión** | Ajustar granularidad tras 2–3 tareas | ⛔ Pendiente |

---

## 15. Anti-patrones

| Anti-patrón | Por qué duele | Qué hacer |
|---|---|---|
| **Spec de 20 páginas para un typo** | Burocracia y abandono del método | Usar la tabla de right-sizing |
| **Spec que describe la solución** | Bloquea alternativas y mezcla qué con cómo | El *qué* en el spec; el *cómo* en el plan |
| **CA no verificables** ("debe ser rápido") | No se puede saber si se cumplió | Métrica observable o test |
| **Spec que se abandona tras implementar** | Deja de ser fuente de verdad | Actualizarla en el mismo cambio |
| **Spec sin fuera de alcance** | Scope creep | Escribir explícitamente qué no se hace |
| **Duplicar la constitución en cada spec** | Deriva y contradicciones | Enlazar `CONSTITUTION.md` |
| **Un spec para todo el backlog** | No es accionable | Un spec por cambio |

---

## 16. Métricas de salud (cualitativas)

- % de tareas de nivel medio/alto con spec `clarified` antes de implementar.
- % de CA con evidencia registrada al cerrar.
- Nº de specs que cambian de alcance después de `planned` (si es alto, el clarify es débil).
- Nº de reaperturas por malentendido de requisitos.
- Tiempo medio de spec vs tiempo ahorrado en retrabajo.

> No se persiguen como KPIs rígidos; sirven para revisar si el nivel de detalle es el adecuado.

---

## 17. Preguntas frecuentes

**¿Todo cambio necesita spec?**
No. Typos, docs y refactors mecánicos no. La tabla de right-sizing decide.

**¿Dónde vive la spec?**
En `specs/NNNN-slug/spec.md`, versionada en Git junto al código.

**¿La spec puede cambiar?**
Sí, es un artefacto vivo. Si cambia el alcance, se actualiza en el mismo cambio y se registra en `tasks/completadas.md`.

**¿Quién valida que se cumplió?**
Los tests y la prueba de TUI, con trazabilidad CA ↔ evidencia.

**¿Esto ralentiza?**
Al principio añade un paso; el objetivo es reducir retrabajo. Si el coste de mantener la spec supera el de aclarar el malentendido, se baja de nivel.

---

## 18. Referencias

- Microsoft Developer Blog: [Spec-Driven Development: A Spec-First Approach to AI-Native Engineering](https://developer.microsoft.com/blog/spec-driven-development-ai-native-engineering/)
- IBM Think: [¿Qué es el desarrollo basado en especificaciones?](https://www.ibm.com/mx-es/think/topics/spec-driven-development)
- GitHub Spec Kit: [github/spec-kit](https://github.com/github/spec-kit)
- ADR del proyecto: [`docs/adr/0004-adoptar-spec-driven-development.md`](../../docs/adr/0004-adoptar-spec-driven-development.md)
- Guía operativa: [`docs/sdd/README.md`](../../docs/sdd/README.md)
- Índice de specs: [`specs/README.md`](../../specs/README.md)
