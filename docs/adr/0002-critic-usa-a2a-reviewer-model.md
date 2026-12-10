# ADR 0002: El crítico de auto-reflexión reutiliza `A2A_REVIEWER_MODEL`

- **Estado:** Aceptada
- **Fecha:** 2026-12-10 (documentada)

## Contexto

El harness tiene dos usos de “revisor”:

- El agente A2A `reviewer` (`AgentCard` en la TUI), usado por estrategias A2A.
- `CriticTool` / el hook de auto-reflexión del `AgentLoop`, que revisa la
  respuesta final antes de entregarla.

Ambos cumplen un rol similar (cuestionar/calidad), pero son componentes
distintos. La configuración ya exponía `A2A_ANALYST_MODEL`,
`A2A_WRITER_MODEL` y `A2A_REVIEWER_MODEL` para modelos por agente A2A; añadir
otra variable específica para el crítico aumentaba superficie de configuración.

## Decisión

El crítico de auto-reflexión reutiliza `A2A_REVIEWER_MODEL` cuando está
definido. Si está vacío, usa el modelo por defecto del proveedor activo
(`get_llm(provider)` sin `model`). La misma regla se aplica al construir el
`CriticTool` en la TUI y al reconstruirlo cuando cambia el proveedor
(`/provider` en `app/tui/commands.py`).

El agente A2A `reviewer` también usa `A2A_REVIEWER_MODEL`; ambos comparten la
misma perilla de configuración.

## Alternativas consideradas

- **Variable separada `CRITIC_MODEL`**: más explícita, pero duplica
  configuración para un rol casi idéntico y obliga a mantener dos valores.
- **Usar siempre el modelo principal del agente**: cero configuración extra,
  pero impide usar un modelo más barato/rápido para revisar.
- **Usar siempre un modelo barato hardcodeado**: simple, pero acopla el harness
  a un proveedor/modelo concreto.
- **No tener crítico configurable**: menos flexibilidad operativa.

## Consecuencias

- Positivas: una sola variable controla el modelo de revisión; permite bajar
  coste/latencia del crítico sin tocar el modelo principal; el valor vacío
  mantiene el comportamiento por defecto.
- Negativas: no se puede elegir un modelo distinto para el crítico y para el
  agente reviewer A2A sin introducir una nueva variable; el nombre
  `A2A_REVIEWER_MODEL` no deja obvio que también afecta al crítico.
- Seguimiento: si aparece la necesidad de afinarlos por separado, añadir una
  variable específica del crítico con fallback a `A2A_REVIEWER_MODEL`.