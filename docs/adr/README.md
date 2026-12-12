# Architecture Decision Records (ADRs)

Registro corto de decisiones de arquitectura del Agent Harness. Cada ADR captura
el contexto, la decisión tomada, las alternativas consideradas y sus
consecuencias, para que una decisión futura no tenga que redescubrir el porqué.

## Formato

- Un archivo numerado por decisión: `NNNN-titulo-corto.md`.
- Estados usados: `Aceptada`, `Reemplazada`, `Obsoleta`.
- Las referencias apuntan a archivos/símbolos, no a números de línea.

## Índice

| ADR | Estado | Título |
|---|---|---|
| [0001](0001-cryptography-pin-macos-intel.md) | Aceptada | Fijar `cryptography==48.0.0` en uvx para macOS Intel |
| [0002](0002-critic-usa-a2a-reviewer-model.md) | Aceptada | El crítico de auto-reflexión reutiliza `A2A_REVIEWER_MODEL` |
| [0003](0003-context-window-separado-de-max-output-tokens.md) | Aceptada | Separar `context_window` de `max_output_tokens` en el provider OpenAI-compatible |
| [0004](0004-adoptar-spec-driven-development.md) | Aceptada | Adoptar Spec-Driven Development (SDD) con specs vivos |
| [0005](0005-roles-permission-gate.md) | Aceptada | Restricciones reales por rol en el Permission Gate |
