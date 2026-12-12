---
spec: SPEC-0004
status: done
created: 2026-12-11
updated: 2026-12-12
---

# Tareas de implementación — SPEC-0004

> **Siglas:** RF = requisito funcional · CA = criterio de aceptación.

## 1. Desglose

- [x] **T1** — Tests de recolección de diff, prompt y subagente aislado · cubre CA-2..CA-5 · depende de: —
- [x] **T2** — Implementar `app/tui/review.py` · cubre RF-2..RF-7 · depende de: T1
- [x] **T3** — Enrutar `/review` y actualizar ayuda/autocompletado · cubre RF-1/CA-1 · depende de: T2
- [x] **T4** — Crear `.agents/commands/review.md` · cubre RF-8/CA-4 · depende de: T2
- [x] **T5** — Documentación, blueprint y cierre (`uv run tom test`, TUI) · cubre CA-7 · depende de: T1–T4

## 2. Definición de done por tarea

- [ ] Test escrito y en verde.
- [ ] Sin regresiones (`uv run tom test`).
- [ ] Evidencia del CA correspondiente registrada.
- [ ] Documentación actualizada si cambió comportamiento.

## 3. Estimación y dependencias

| Tarea | Estimación | Depende de | Riesgo |
|---|---|---|---|
| T1 | 30 min | — | bajo |
| T2 | 45 min | T1 | medio |
| T3 | 15 min | T2 | bajo |
| T4 | 15 min | T2 | bajo |
| T5 | 20 min | T1–T4 | bajo |
