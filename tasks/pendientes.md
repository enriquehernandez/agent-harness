# Tareas Pendientes

> Inventario de funcionalidad pendiente. Las tareas en ejecución están en `tasks/actual.md`; las completadas, en `tasks/completadas.md`.
> La auditoría de los commits del 16–24 de noviembre de 2026 quedó cerrada. El inventario siguiente sale de la revisión completa del 27 de noviembre de 2026 y está ordenado por prioridad: **P0** (bloqueantes), **P1** (funcionales/estabilidad), **P2** (calidad y tooling).
> La Definition of Done (tests, cobertura, pasos en TUI y puerta de commit) está en `tasks/DEFINITION_OF_DONE.md`, con plantillas para pendiente, en curso y completada. Las tareas P0 ya traen `Prueba en TUI prevista`; el resto la añade al pasar a `tasks/actual.md`.
> Las referencias son a archivos y símbolos, nunca a números de línea: el código cambia y esas referencias se quedan obsoletas.

## P0 — Bloqueantes (seguridad e integridad de datos)

Sin tareas pendientes.

## P1 — Funcionales y estabilidad

Sin tareas pendientes.

## P2 — Calidad, tests y tooling

### P2.1 Sanear la suite de tests (seguimiento)
- Quedan smoke tests sin assert explícito donde el contrato es “no lanza excepción”; revisar caso a caso si merece una aserción observable. Las definiciones duplicadas y las referencias a números de línea en los archivos señalados ya se limpiaron.
