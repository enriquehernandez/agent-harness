# Pricing (Costes)

## El Problema
Los LLMs cuestan dinero por token. Sin telemetría, el usuario no sabe cuánto gasta.

## La Solución: PricingProvider
El `PricingProvider` calcula el coste usando una `PricingSource`:

- **APIPricingSource**: Consulta la API del proveedor (OpenRouter) y cachea en `.harness/pricing_cache.json` con TTL configurable.
- **JSONPricingSource**: Lee un archivo local (`pricing.json`) para proveedores sin API pública (OpenAI, Groq).
- **FakePricingSource**: Sin coste (tests).

## Integración
El coste se calcula **al terminar el bucle**, no en cada step: `AgentLoop._calculate_cost()` consulta al provider (`get_cost_pricing()`) al devolver la respuesta final y al agotar `max_iterations`, tanto en `run()` como en `stream()`. Devuelve el desglose `{"input_cost": ..., "output_cost": ...}`; `_calculate_total_cost()` es la suma de ambas partes y no aplica una segunda fórmula. El evento `result` publica `cost_usd` junto a `cost_breakdown` y `last_call_usage` (el uso de la última llamada, no el acumulado), y la observación de Langfuse recibe esos mismos importes en `cost_details` (`input`, `output` y `total`), sin repartos proporcionales.

La TUI guarda el desglose del último turno (`last_cost_breakdown`) y `/cost` muestra la fila de entrada y la de salida con el importe real del catálogo, además del total y el acumulado de la sesión; el consumo suma todas las llamadas del turno porque cada paso con tools reenvía el contexto. `/tokens` usa `last_call_usage.prompt_tokens` como contexto real de la última llamada y muestra aparte el consumo acumulado del turno, de modo que sus cifras coinciden con `/cost`; solo si no hay datos del proveedor cae en `ContextManager.estimate_tokens()`. Si un evento antiguo o un mock no trae `cost_breakdown`, `/cost` cae en la estimación proporcional por tokens, marcada como tal en el propio código.

`/provider` reconstruye el `PricingProvider` del `AgentLoop` con el nuevo proveedor (`get_pricing(provider)`), para que los costes posteriores no se calculen con la configuración anterior.