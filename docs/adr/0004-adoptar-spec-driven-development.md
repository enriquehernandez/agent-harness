# ADR 0004: Adoptar Spec-Driven Development (SDD) con specs vivos

- **Estado:** Aceptada
- **Fecha:** 2026-12-11

## Contexto

El proyecto ya tiene buena disciplina de tests, documentación (`PRODUCT_BLUEPRINT`, `docs/`), ADRs y una Definition of Done estricta. Sin embargo, el trabajo entra por `tasks/pendientes.md` y, en la práctica, la intención de un cambio (qué, para quién, casos borde y criterios de aceptación) vive dispersa entre la descripción de la tarea, la conversación y el código. Eso provoca dos riesgos:

- **Pérdida de intención** entre la necesidad y la implementación, sobre todo cuando el trabajo lo ejecuta un agente de IA.
- **Deriva de alcance**: se implementa de más o de menos sin un contrato explícito que permita validar.

Las fuentes consultadas (Microsoft, *Spec-Driven Development: A Spec-First Approach to AI-Native Engineering*; IBM, *¿Qué es el desarrollo basado en especificaciones?*) coinciden en que una especificación estructurada, versionada y viva reduce la ambigüedad y el retrabajo, y que el proceso debe dimensionarse según el cambio para no convertirse en burocracia.

## Decisión

Adoptar **Spec-Driven Development en el nivel spec-anchored**:

1. Los cambios relevantes empiezan con un `spec.md` versionado en `specs/NNNN-slug/`.
2. La spec captura contexto, objetivo, fuera de alcance, requisitos, criterios de aceptación y casos borde.
3. La spec evoluciona con el software; no es un documento de una sola vez.
4. Los tests son el puente de validación: cada criterio de aceptación tiene evidencia.
5. El proceso se dimensiona con tres niveles (ligero, estándar, completo); no todo cambio requiere `plan.md`/`tasks.md`.
6. Se añade una **Definition of Ready** y se amplía la Definition of Done para exigir trazabilidad spec ↔ tests ↔ TUI.
7. Se documenta el método en `specs/`, `docs/sdd/` y `PRODUCT_BLUEPRINT/04_PROCESO/`.

**No** se adopta *spec-as-source* (regenerar código desde la spec): el coste y la falta de determinismo no están justificados para este proyecto.

## Alternativas consideradas

- **Mantener el modelo actual (tarea + conversación):** menos fricción, pero no resuelve la pérdida de intención ni la deriva de alcance.
- **Spec-first sin mantenimiento:** la spec se escribe y se abandona; se queda obsoleta y pierde valor como fuente de verdad.
- **Spec-as-source:** máxima automatización, pero exige una madurez y confianza que hoy no se justifican; el código generado sigue siendo no determinista.
- **Adoptar GitHub Spec Kit tal cual:** aporta el ciclo, pero añade herramientas y convenciones externas; el proyecto puede replicar el flujo con su estructura actual sin dependencia adicional.
- **Solo documentar el proceso sin artefactos:** no deja evidencia verificable ni trazabilidad.

## Consecuencias

- **Positivas:** intención explícita antes de implementar; menos retrabajo; validación ligada a criterios de aceptación; mejor colaboración humano/agente; specs reutilizables como contexto.
- **Negativas:** hay que escribir y mantener specs; riesgo de sobre-especificar si no se respeta el *right-sizing*; una spec mala da una falsa sensación de seguridad.
- **Mitigaciones:** niveles de proceso, plantillas ligeras, revisión tras 2–3 tareas y la regla de que el coste de refinar la spec debe ser menor que el de corregir un malentendido.
- **Seguimiento:** automatizar la validación de specs (`spec-check`) y evaluar la creación de una skill de SDD para el propio harness.

## Referencias

- Microsoft Developer Blog: [Spec-Driven Development: A Spec-First Approach to AI-Native Engineering](https://developer.microsoft.com/blog/spec-driven-development-ai-native-engineering/)
- IBM Think: [¿Qué es el desarrollo basado en especificaciones?](https://www.ibm.com/mx-es/think/topics/spec-driven-development)
- `PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md`
- `specs/README.md` y `specs/CONSTITUTION.md`
