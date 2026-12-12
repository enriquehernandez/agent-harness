---
spec: SPEC-NNNN
status: draft            # draft | ready | in-progress | done
created: YYYY-MM-DD
updated: YYYY-MM-DD
---

# Tareas de implementación — SPEC-NNNN

> Unidades atómicas, ordenadas y trazables a requisitos y criterios de aceptación.
> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · ADR = architecture decision record.

## 1. Desglose

- [ ] **T1** — <acción concreta> · cubre RF-1/CA-1 · depende de: —
- [ ] **T2** — <acción concreta> · cubre RF-2/CA-2 · depende de: T1
- [ ] **T3** — <acción concreta> · cubre CA-3 · depende de: T1
- [ ] **T4** — Actualizar docs/blueprint/ADR si aplica.

## 2. Definición de done por tarea

- [ ] Test escrito y en verde.
- [ ] Sin regresiones (`uv run tom test`).
- [ ] Evidencia del CA correspondiente registrada.
- [ ] Documentación actualizada si cambió comportamiento.

## 3. Estimación y dependencias

| Tarea | Estimación | Depende de | Riesgo |
|---|---|---|---|
| T1 | … | — | … |
| T2 | … | T1 | … |
