# ADR 0003: Separar `context_window` de `max_output_tokens` en el provider OpenAI-compatible

- **Estado:** Aceptada
- **Fecha:** 2026-12-10 (documentada)

## Contexto

`OpenAICompatibleProvider` necesita dos límites distintos:

- **Ventana de contexto**: cuántos tokens puede considerar el modelo en total
  (entrada + salida). El harness la usa para decisiones locales como
  compactación/contabilidad (`max_context_window`).
- **Límite de salida (`max_tokens`)**: tope de tokens que la API debe generar
  en una respuesta.

Antes, `max_tokens` se usaba como ventana de contexto. Eso mezclaba dos
conceptos: el valor servía para lógica interna, pero enviarlo a la API como
`max_tokens` podía limitar artificialmente la salida o contradecir el límite
real del modelo.

## Decisión

`OpenAICompatibleProvider` separa ambos parámetros:

- `context_window` (por defecto `128000`) representa la ventana de contexto y
  se expone por `max_context_window`.
- `max_output_tokens` (por defecto `None`) representa el límite de salida y
  solo se envía a la API (`max_tokens`) cuando está configurado.
- Por compatibilidad, `max_tokens` en `client_kwargs` se interpreta como alias
  legado de `context_window` y se consume para no pasarlo al cliente HTTP.
- Un `max_tokens` pasado explícitamente por llamada (`kwargs`) prevalece sobre
  `max_output_tokens` configurado.

## Alternativas consideradas

- **Mantener un solo `max_tokens` para ambos usos**: simple, pero ambiguo y
  propenso a errores (confunde límite de salida con capacidad de contexto).
- **Enviar siempre `max_tokens=context_window` a la API**: hace visible el
  valor, pero puede restringir respuestas o ser inválido según proveedor/modelo.
- **No exponer límite de salida configurable**: menos parámetros, pero quita
  control cuando un despliegue necesita acotar coste/latencia de salida.
- **Romper compatibilidad y eliminar el alias `max_tokens`**: API más limpia,
  pero rompe callers existentes.

## Consecuencias

- Positivas: el modelo de tokens es explícito; la ventana de contexto no limita
  la salida por accidente; se puede configurar un tope de salida solo cuando se
  necesita; callers antiguos siguen funcionando por el alias.
- Negativas: hay dos conceptos que documentar; el alias legado puede seguir
  siendo ambiguo si alguien lee código antiguo.
- Seguimiento: mantener el alias mientras existan callers legados; si se elimina
  en el futuro, hacerlo con una migración explícita.