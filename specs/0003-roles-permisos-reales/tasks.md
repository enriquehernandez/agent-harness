---
spec: SPEC-0003
status: done
created: 2026-12-11
updated: 2026-12-11
---

# Tareas de implementación — SPEC-0003

> Unidades atómicas, ordenadas y trazables a requisitos y criterios de aceptación.
> **Siglas:** RF = requisito funcional · CA = criterio de aceptación · ADR = architecture decision record.

## 1. Desglose

- [x] **T1** — Tests de regresión de roles en rojo · cubre CA-2, CA-3, CA-4, CA-5 y CA-7 · depende de: —
- [x] **T2** — Constantes de grupos y techo de rol en `PermissionGate` · cubre RF-1, RF-2, RF-3, RF-4 y RF-5 · depende de: T1
- [x] **T3** — `/permissions role` y matriz en la TUI · cubre RF-6 y CA-6 · depende de: T2
- [x] **T4** — Documentación, blueprint y ADR 0005 · cubre RF-7 y CA-1 · depende de: T2
- [x] **T5** — Cierre: `uv run tom test` (982 passed, 100 %), prueba en TUI y registro en `tasks/completadas.md` · depende de: T1–T4

## 2. Definición de done por tarea

- [x] Test escrito y en verde.
- [x] Sin regresiones (`uv run tom test`).
- [x] Evidencia del CA correspondiente registrada.
- [x] Documentación actualizada si cambió comportamiento.

## 3. Estimación y dependencias

| Tarea | Estimación | Depende de | Riesgo |
|---|---|---|---|
| T1 | 30 min | — | bajo |
| T2 | 45 min | T1 | medio |
| T3 | 30 min | T2 | bajo |
| T4 | 30 min | T2 | bajo |
| T5 | 20 min | T1–T4 | bajo |
