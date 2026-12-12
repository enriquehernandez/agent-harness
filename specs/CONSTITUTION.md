# Constitución del Agent Harness

> Principios estables que toda spec, plan e implementación deben respetar. Es la referencia del paso **Constitution** del ciclo SDD. No duplica `AGENTS.md` ni `tasks/DEFINITION_OF_DONE.md`: los consolida y enlaza.

## Siglas

| Sigla | Significado |
|---|---|
| **SDD** | Spec-Driven Development |
| **CA** | Criterio de Aceptación |
| **ADR** | Architecture Decision Record |
| **TDD** | Test-Driven Development |
| **TUI** | Terminal User Interface |
| **DoD** | Definition of Done |
| **A2A** | Agent-to-Agent |

## 1. Principios de producto

1. **Agnosticismo de proveedor.** El núcleo no conoce OpenAI, OpenRouter ni Groq; habla con `BaseLLM`. Cualquier acoplamiento directo a un SDK en el núcleo es un defecto.
2. **Seguridad por defecto.** Las tools sensibles pasan por `PermissionGate` con diff-first. Los hooks y subagentes no amplían permisos ni ignoran un `deny`.
3. **Intención explícita.** Un cambio relevante empieza con una spec; el código es una consecuencia de la spec, no al revés.
4. **Fuente única de verdad.** Configuración en `settings`, decisiones en ADRs, comportamiento en specs y blueprint, trabajo en `tasks/`.
5. **Simplicidad primero.** Se prefiere la solución más pequeña que cumpla los criterios de aceptación. La ingeniería excesiva también es deuda.

## 2. Principios de arquitectura

- **Puertos y adaptadores:** `BaseLLM`, `BaseTool`, `MemoryStore`, `PricingSource`, `CompactionStrategy`, `A2AStrategy`.
- **Composición sobre herencia** y **Registry + Strategy** para extensión (proveedores, backends, fuentes de pricing).
- **Inversión de dependencias:** el núcleo depende de abstracciones; los adaptadores, de detalles.
- **Open/Closed:** añadir una variante no debe obligar a editar el despachador central. Si lo obliga, el diseño se revisa.
- **Contratos honestos:** una interfaz declara exactamente lo que sus implementaciones entregan (incluido streaming).
- **SRP/ISP:** si una clase acumula evaluación, cola, auditoría y persistencia, se divide.

## 3. Principios de calidad

- **TDD:** test de regresión antes del código cuando cambia el comportamiento.
- **Cobertura significativa:** el 100% es la puerta, no el objetivo; se miden comportamientos, no líneas.
- **Specs vivos:** si cambia el alcance, se actualiza la spec en el mismo cambio.
- **Trazabilidad:** cada `CA-n` tiene evidencia (test o prueba de TUI).
- **Documentación = comportamiento:** `README.md`, `docs/` y blueprint describen comportamiento, sin IDs de tarea ni números de línea.

## 4. Invariantes del proyecto

- ❌ Nunca secretos hardcodeados, en logs, en hooks ni en argumentos impresos.
- ❌ Nunca `print()` en código de producción.
- ❌ Nunca commit sin aprobación explícita del usuario.
- ❌ Nunca romper las firmas de `BaseLLM`/`BaseTool` ni el diseño de la TUI sin aprobación.
- ✅ Siempre `uv` para dependencias.
- ✅ Siempre `logger` para diagnóstico.
- ✅ Siempre tests y verificación en TUI documentados en `tasks/completadas.md`.

## 5. Quality gates

| Gate | Cuándo | Evidencia |
|---|---|---|
| **Spec clarificada** | Antes de implementar | `spec.md` con `status: clarified` |
| **Plan técnico** | Nivel medio/alto | `plan.md` revisado |
| **TDD** | Antes del código | test de regresión en rojo y luego verde |
| **Tests + cobertura** | Al cerrar | `uv run tom test` al 100% |
| **Integración** | Si toca MCP/A2A/HTTP | `uv run tom test-integration` |
| **TUI** | Si hay superficie visible | pasos y resultado en `tasks/completadas.md` |
| **Trazabilidad CA** | Al cerrar | CA ↔ test ↔ completadas |
| **Docs/ADR** | Si cambia arquitectura o comportamiento | blueprint/ADR actualizados |
| **Commit** | Solo con aprobación | `git diff` revisado |

## 6. Cómo se enmienda

Un cambio en esta constitución requiere:

1. Un ADR en `docs/adr/` que explique contexto, decisión y consecuencias.
2. Actualizar este archivo y los documentos enlazados (`AGENTS.md`, `tasks/DEFINITION_OF_DONE.md`).
3. Aprobación explícita del usuario antes de commit.
