# Decisiones de Arquitectura y Patrones

## 1. Registry Pattern y Polimorfismo (SOLID - Open/Closed)
**Problema:** Queremos que el Harness sea agnóstico al LLM.
**Solución:** No usamos `if/elif` para instanciar modelos. Usamos un `_PROVIDER_REGISTRY` en `app/core/llm/registry.py`.
**Beneficio:** Si mañana queremos añadir Anthropic (Claude) nativo, solo creamos un archivo `anthropic_provider.py` que herede de `BaseLLM` y lo registramos en una línea de código, sin tocar el `AgentLoop`.

## 2. Strategy Pattern (Compactación)
**Problema:** Las conversaciones largas superan el límite de tokens.
**Solución:** La clase `ContextManager` delega la tarea a una interfaz `CompactionStrategy`.
**Beneficio:** Las implementaciones reales en `app/core/harness/compaction.py` son `SummarizationStrategy` (resumir los mensajes antiguos), `SlidingWindowStrategy` (conservar solo los últimos N mensajes, 6 por defecto) y `NoneStrategy` (no compactar). `ContextManager.set_strategy()` permite cambiar entre `summarization`, `sliding` y `none` en caliente.

## 3. MCP (Model Context Protocol)
**Problema:** Crear herramientas locales es útil, pero limita al agente al filesystem local.
**Solución:** Implementación de `MCPClient` usando transporte `stdio`. El Harness descubre las herramientas en tiempo de ejecución mediante `session.list_tools()` y las adapta a `BaseTool` usando un patrón **Proxy**.
**Beneficio:** El agente puede usar herramientas escritas en otros lenguajes (Node.js, Go) o conectarse a APIs externas complejas (ej. GitHub, bases de datos) de forma estandarizada.

## 4. Spec-Driven Development (proceso)
**Problema:** la intención de un cambio se pierde entre la conversación, la tarea y el código, sobre todo cuando implementa un agente de IA.
**Solución:** cada cambio relevante empieza con una spec versionada en `specs/` (spec-anchored), con criterios de aceptación verificables y trazabilidad a tests. El proceso se dimensiona en tres niveles para no convertirse en burocracia.
**Beneficio:** menos ambigüedad y retrabajo, validación ligada a la intención y una fuente de verdad compartida entre humanos y agentes. El método completo está en [`04_PROCESO/01_spec_driven_development.md`](../04_PROCESO/01_spec_driven_development.md).