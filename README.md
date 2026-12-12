# 🤖 Agent Harness: Multi-Tool, MCP, Subagents & TUI

[![codecov](https://codecov.io/github/enriquehernandez/agent-harness/graph/badge.svg?token=NXCPH1ESNN)](https://codecov.io/github/enriquehernandez/agent-harness)

![Python](https://img.shields.io/badge/Python-3.11--3.12-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Textual](https://img.shields.io/badge/Textual-TUI-FF4B4B?style=for-the-badge&logo=textual&logoColor=white)
![OpenRouter](https://img.shields.io/badge/OpenRouter-Provider--Agnostic-6467F2?style=for-the-badge) 
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Coverage](https://img.shields.io/badge/coverage-100%25-brightgreen?style=for-the-badge) ![Skills](https://img.shields.io/badge/Skills-Markdown-blue?style=for-the-badge)
![Memory](https://img.shields.io/badge/Memory-SQLite-green?style=for-the-badge)

Un **Agent Harness** de nivel producción construido desde cero. Este proyecto no es solo un "chatbot con herramientas"; es un motor de ejecución que gestiona el ciclo de vida completo de un agente autónomo: razonamiento, ejecución de herramientas locales y remotas (**MCP**), delegación a **subagentes**, multimodalidad (**imágenes**), gestión de permisos con **diff-first**, streaming en tiempo real, auto-reflexión con un crítico, observabilidad con **Langfuse** y una interfaz de terminal (**TUI**) moderna construida con Textual.

Diseñado para ser **100% agnóstico al proveedor de IA**, altamente extensible y con **cobertura de tests del 100%**.

## ✨ Características Principales

- **🧠 LLM Agnóstico (Registry Pattern):** Conecta `openai`, `openrouter` o `groq` modificando una sola variable de entorno. `fake` está disponible para pruebas locales sin coste.
- **🛠️ Tool Calling Local & Remoto (MCP):** Herramientas locales (`bash`, `read_file`, `write_file`, `edit_file`, `read_document`) e integración nativa con el **Model Context Protocol**. Las tools MCP se registran con el prefijo `mcp_<servidor>_` y ejecutan con `TOOL_TIMEOUT` (30 s por defecto).
- **🤖 Subagentes Delegados:** El agente principal puede delegar tareas complejas a subagentes aislados con sus propias herramientas.
- **🛡️ Permission Gate con Diff-First:** Interfaz visual que muestra un *diff* de los cambios propuestos antes de aprobar.
- **🔄 Context Compaction (Estrategias):** Tres estrategias (`summarize`, `sliding`, `none`) para mantener la conversación viva sin exceder el límite de tokens.
- **💾 Memoria Persistente:** Por defecto usa SQLite con FTS5 en `.harness/memory.db`. `summary.md` solo se genera en los backends `files` y `fanout`.
- **🚀 Streaming en Tiempo Real:** `AgentLoop.stream` emite eventos `AgentEvent` (`text_chunk`, `tool_start`, `tool_end`, `result`, `error`) y la TUI renderiza el texto token por token.
- **🖼️ Multimodalidad:** Soporte para arrastrar y pegar imágenes (codificadas en Base64) que el LLM puede analizar.
- **💻 TUI con Textual:** Una interfaz moderna con temas oscuros, autocompletado, peticiones de permiso por chat y una barra interactiva que se responde con las flechas y `y`/`a`/`n` sin copiar identificadores, panel de debug (F1) y barra de adjuntos.
- **🧪 100% de Cobertura:** Suite de tests robusta con `pytest` y `textual.pilot`.
- **💰 Telemetría de Costes:** Calcula el coste real en USD de cada llamada usando la API del proveedor (OpenRouter) o un JSON manual (OpenAI/Groq). Caché configurable por `.env`.
- **🔍 Búsqueda Semántica:** Backend de memoria vectorial (`sqlite-vec` + `fastembed`). Encuentra recuerdos por significado, no por palabra exacta.
- **🎨 Renderizado Rico:** La TUI renderiza tablas, árboles y bloques de código con Rich, no solo Markdown.
- **🛡️ MCP Resiliente:** Reconexión automática con backoff exponencial si un servidor MCP cae.
- **🤖 Agent-to-Agent (A2A):** Orquestación multi-agente con 4 estrategias (supervisor, sequential, parallel, swarm) configurable via `.env`.
- **🖼️ Renderizado de Imágenes:** Las imágenes pegadas/arrastradas se muestran en el chat con `HalfcellImage` si `TERM_PROGRAM=WarpTerminal`, y con `TerminalImage` en el resto de terminales.
- **📄 Lectura de Documentos:** `read_document` extrae texto de `.pdf`, `.docx`, `.xlsx` y `.pptx`, y también de los formatos antiguos `.doc`, `.xls` y `.ppt` (estos últimos con `olefile`/`xlrd`, de forma best-effort), con un límite de `MAX_DOCUMENT_CHARS=15000`.
- **🪞 Auto-Reflexión con Crítico:** La tool `critic_review` revisa la respuesta propuesta contra las reglas del proyecto y puede forzar hasta 2 reintentos, inyectando el feedback del crítico en el contexto. Usa `A2A_REVIEWER_MODEL` como modelo del crítico si está configurado.
- **🔬 Observabilidad con Langfuse:** Si hay `LANGFUSE_PUBLIC_KEY` y `LANGFUSE_SECRET_KEY`, cada stream se registra como una generación con su entrada, uso de tokens y coste.
- **📂 Rutas Centralizadas:** `DATA_DIR` (por defecto `.harness`) es la raíz de `memory.db`, `vector.db`, `permissions.json`, `logs/` (con el log diario `yyyy_MM_dd_harness.log`, rotado por tamaño con `LOG_MAX_BYTES`/`LOG_BACKUP_COUNT` y con secretos redactados), `sessions/` y `pricing_cache.json`.
- **💡 Skill `token-budget-guard`:** Primera skill vendible del proyecto: analiza el consumo de tokens y costes por sesión/modelo, avisa al superar presupuestos y sugiere modelos más baratos o prompt caching.


### 📦 Skills (Habilidades)
El Harness puede cargar **skills** desde `.agents/skills/`. Son manuales en Markdown
(`SKILL.md`) que le enseñan al agente a realizar tareas complejas (ej. auditar la
arquitectura, generar reportes HTML, etc.).

- **Descubrimiento automático:** El agente detecta las skills al arrancar.
- **Carga con `@`:** Escribe `@nombre-de-skill` en el input para cargarla.
- **Autocompletado:** Tras escribir `@`, la sugerencia se acepta con la **flecha derecha**.
- **`token-budget-guard`:** Incluida en el repositorio como primera skill vendible; se invoca con `@token-budget-guard` y guarda sus informes en `.harness/token-budget-guard/reports/`.

**Ejemplo:**
```text
🐚 > @improve-codebase-architecture ¿Cómo está la arquitectura de mi proyecto?
```

### 💾 Memoria Persistente (SQLite + Vectores)

El agente recuerda hechos importantes entre sesiones. Backends soportados:

- **`sqlite`** (por defecto): FTS5 en `DATA_DIR/memory.db` (`.harness/memory.db` con el `DATA_DIR` por defecto). La consulta se tokeniza y exige todas las palabras en cualquier orden («Python Hello» encuentra «Hello world de Python»); comillas y operadores FTS5 se neutralizan. El backend crea `DATA_DIR` si no existe, así que el primer arranque funciona también en un directorio nuevo.
- **`vector`**: Búsqueda semántica usando `sqlite-vec` + `fastembed`. Guarda en `DATA_DIR/vector.db` (`.harness/vector.db`). Solo devuelve recuerdos dentro del umbral de distancia (`VectorStore.MAX_DISTANCE = 0.85`), así que una consulta sin relación no rellena el cupo con ruido.
- **`files`**: Archivos Markdown legibles por humanos en `DATA_DIR/memory/`; mantiene un `summary.md` agregado.
- **`memory`**: RAM (se pierde al reiniciar).
- **`fanout`**: Escribe en archivos y SQLite a la vez; también genera `summary.md` en la parte de archivos.

Todas estas rutas cuelgan de `DATA_DIR`, configurable en `.env`.

### 📁 Sesiones Guardadas
El Harness guarda el historial completo de cada conversación en `DATA_DIR/sessions/` (`.harness/sessions/` por defecto)
como archivos JSON. Al reiniciar la TUI, **carga automáticamente la última sesión**.

Comandos: `/session list`, `/session load <id>` (sustituye el historial visible), `/session save`, `/session delete <id>` (si borras la activa, se crea otra para no resucitarla al salir) y `/session new`. Los IDs nuevos llevan microsegundos para que dos sesiones creadas en el mismo segundo no compartan archivo.

### 💰 Pricing y Costes

El coste se calcula por llamada y se acumula en la sesión. Comandos:

- `/cost`: Muestra el coste real de entrada y salida del último turno (desglose del catálogo, no una regla de tres) y el total acumulado. El consumo suma todas las llamadas del turno, porque cada paso con tools reenvía el contexto.
- `/tokens`: Separa el contexto real enviado en la última llamada (incluye tools y system prompt) del consumo acumulado del turno; si aún no hay datos del proveedor, usa la estimación local.
- `pricing_config.json`: Define qué fuente usa cada proveedor (API para OpenRouter, JSON para OpenAI/Groq).
- `pricing.json`: Precios manuales para proveedores sin API pública.
- `PRICING_CACHE_TTL_DAYS`: Días que dura la caché de precios (por defecto 1).

## 🏗️ Arquitectura

El Harness sigue una arquitectura hexagonal donde el núcleo (`AgentLoop`) está completamente desacoplado de los proveedores de IA y de las herramientas.

```mermaid
graph TD
    User([Usuario]) -->|Texto / Imágenes| TUI[Textual TUI]
    TUI -->|Input| Loop[AgentLoop]
    
    subgraph Core ["Core del Harness"]
        Loop -->|1. Streaming| LLM[BaseLLM]
        Loop -->|2. Permisos| Gate[PermissionGate]
        Loop -->|3. Ejecución| Tools[ToolRegistry]
        Loop <-->|4. Memoria| Context[ContextManager]
        Context <-->|Compactación| Compactor[SummarizationStrategy]
        Loop -.->|5. Auto-reflexión| Critic[critic_review]
    end
    
    subgraph Adaptadores
        LLM -.->|Registry| Providers[OpenAI / OpenRouter / Groq]
        Tools -.->|Local| LocalTools[Bash, File, Memory]
        Tools -.->|MCP Client| MCP[Servidores MCP Externos]
        Tools -.->|Delegate| Subagent[Subagente Reviewer]
        Loop -.->|Observabilidad| Langfuse[Langfuse]
    end
```

*📐 Documentación Profunda: Para entender el diseño de cada componente (Agent Loop, Permission Gate, MCP) y las decisiones de arquitectura, consulta el Product Blueprint.*

## 🛠️ Stack Tecnológico

- **Lenguaje**: Python 3.11–3.12 (`>=3.11,<3.13`)
- **Gestión de paquetes**: `uv` (ultrarrápido y reproducible)
- **Integración IA**: `openai` SDK (compatible con OpenRouter/Groq)
- **Protocolo de Herramientas**: `mcp` (Model Context Protocol)
- **Interfaz de Terminal**: `textual` (>=8.2.8), `rich`, `textual-image`
- **Orquestación**: `AgentLoop` + A2A (Supervisor, Sequential, Parallel, Swarm)
- **Memoria Vectorial**: `sqlite-vec`, `fastembed`
- **Observabilidad**: `langfuse`
- **Resiliencia**: `tenacity`
- **Testing**: `pytest`, `pytest-asyncio`, `pytest-cov`
- **Contenedores**: Docker, Docker Compose
- **Document Parsing**: `pypdf`, `python-docx`, `openpyxl`, `python-pptx`

## 🚀 Quick Start

1. Clonar e instalar dependencias:

```bash
git clone https://github.com/enriquehernandez/agent-harness.git
cd agent-harness
uv sync
```

2. Configurar variables de entorno:

Copia el archivo de ejemplo. El proveedor por defecto es `fake`, tanto en `app/core/config.py` como en `.env.example`, así que la TUI arranca sin API key. Para usar un proveedor real, cambia `LLM_PROVIDER` y añade su clave:

```bash
cp .env.example .env
```

Edita el `.env`:

```env
# Puedes usar openai, openrouter, groq o fake; `fake` no necesita API key
LLM_PROVIDER=fake

# Para usar OpenRouter, cambia lo anterior y rellena la key:
# LLM_PROVIDER=openrouter
# OPENROUTER_API_KEY=sk-or-v1-tu_api_key_aqui
# OPENROUTER_MODEL=openai/gpt-4o
```

3. Levantar la TUI:

```bash
uv run tom dev
# o
uv run python -m app.main
```

## 🐳 Docker
Si prefieres no instalar dependencias locales, puedes usar Docker:

```bash
mkdir -p .harness
docker compose build
docker compose run --rm agent-harness
```

La imagen corre como usuario sin privilegios (`appuser`, UID 1000) e incluye
uv y Node.js 20 con versiones fijadas. Compose solo monta `mcp_config.json`
(lectura) y `.harness/` (datos); **no** monta el repositorio completo para no
pisar el `.venv` de la imagen. Necesitas un `.env` local y, si usas tools MCP,
un `mcp_config.json`.

## 💻 Uso de la TUI

Una vez dentro del Harness, puedes interactuar con el agente o usar los comandos del sistema:

```text
🤖 Agent Harness iniciado.
Escribe /help para ver los comandos.

🐚 > /help
Comandos disponibles:
  /help                  Muestra esta ayuda
  /shortcuts             Muestra los atajos de teclado (alias: /hotkeys)
  /model [nombre]        Muestra o cambia el LLM actual
  /provider [nombre]     Muestra o cambia el proveedor (openai/openrouter/groq/fake)
  /tools                 Lista las herramientas disponibles en el Registry
  /subagents             Lista los subagentes registrados
  /skills                Lista tools, subagentes y skills instaladas
  /tokens                Muestra el contexto real y el consumo del último turno
  /cost                  Muestra el coste real (USD) del último turno
  /compact [estrategia]  Fuerza la compactación (sliding/summarize/none)
  /verbose [on/off]      Muestra/oculta los detalles de la compactación
  /clear                 Limpia el historial de conversación
  /debug [on/off/clear]  Controla el panel de debug
  /review [foco]         Revisa el diff en un subagente aislado de solo lectura
  /permissions [pending|reply <requestID> <once|always|reject>|role <admin|operator|viewer>]
                         Gestiona permisos, peticiones pendientes y el rol actual
  /export [formato]      Exporta la conversación (markdown/json)
  /memory [clear/migrate [backend]]      Gestiona la memoria persistente
  /session [list/load/delete/save/new]   Gestiona las sesiones guardadas
  /doctor                🩺 Diagnóstico del estado del sistema
  /trace                 📊 Muestra el uso real de tokens del último turno
  /quit                  Sale del programa (alias: /exit)

  Códigos de respuesta (solo la pregunta siguiente):
  /truth                 Sin cortesía; crítica honesta y fallas
  /human                 Tono natural y cercano
  /nofluff               Sin saludos, rodeos ni relleno
  /devil                 Abogado del diablo; busca puntos débiles
  /decode                Traduce lenguaje técnico o legal
  /genius                Muestra pasos verificables antes de concluir

🐚 > ¿Qué ves en esta imagen?
[Arrastra una imagen a la terminal]
🖼️ Imagen adjunta: rejected_invoice.png
🤖 Agente: Veo una factura comercial con un sello de "RECHAZADO"...
```

`/session new` guarda la sesión actual y crea una nueva; `/memory migrate sqlite` cambia el backend de memoria; `/reload [skills|permissions|tools]` recarga las skills, los permisos persistidos o las herramientas y conexiones MCP (conservando el contexto).

Los códigos de respuesta cambian solo el estilo de la siguiente pregunta y se consumen automáticamente: escribe `/devil` y luego tu pregunta, o `/devil ¿Qué fallos tiene este plan?` en una sola línea. No hay que desactivarlos; la pregunta siguiente vuelve al tono normal. No modifican las reglas de `AGENTS.md` ni los permisos.

## 🪝 Hooks del ciclo de vida

Puedes ejecutar tus propios comandos cuando ocurre un evento (envío de un prompt, antes y después de usar una herramienta, antes y después de compactar, fin del turno). Se configuran una vez en `.harness/hooks.json` y se disparan solos; no hay que escribir ningún comando en la TUI:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "bash",
        "hooks": [{ "type": "command", "command": "python3 .harness/hooks/no_delete.py" }]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "edit_file|write_file",
        "hooks": [{ "type": "command", "command": "python3 .harness/hooks/audit.py" }]
      }
    ]
  }
}
```

Los hooks `command` reciben el evento como JSON por stdin con timeout de `TOOL_TIMEOUT`; también hay hooks `http`, `prompt` y `agent`. Los comandos no admiten operadores de shell (ni encadenamiento, expansión ni sustitución) y las URLs `http` solo pueden apuntar a loopback, sin credenciales incrustadas; los handlers rechazados se descartan y `/hooks` explica el motivo. `matcher` acepta nombres, alternativas `|`, glob (`bash*`, `mcp__*`) y regex (`mcp__.*`), y `if` filtra por firma `herramienta:detalle`. `/hooks` lista la configuración activa y sus errores; `/hooks reload` la recarga (también se recarga sola si cambia el archivo). Los hooks incluidos hacen dos cosas: `audit.py` centraliza el registro en `.harness/hooks/audit.log` (ediciones y bloqueos), y `no_delete.py` importa su función `log_event()` para dejar constancia del borrado intentado antes de devolver el `deny`. Cuando un hook devuelve `deny` (JSON con `hookSpecificOutput.permissionDecision`, o código 2 con el motivo en stderr), la herramienta **no se ejecuta** y el chat muestra `🚫 Bloqueado por un hook` con el motivo, aunque los permisos la hubieran permitido. Si el hook falla o devuelve una salida no válida, el agente sigue (fail-open). `decision: block` en `Stop` o `PostToolUse` añade un mensaje de feedback al contexto y, en `Stop`, hace que el agente siga iterando en lugar de cerrar el turno. Los hooks de `UserPromptSubmit` corren en paralelo después de mostrar tu mensaje, para que un hook lento no retrase la respuesta visual; si uno devuelve `deny`, el prompt no se envía al modelo y el chat muestra el motivo. Con F1 (panel de debug) puedes ver el ciclo de vida de cada hook: evento, tipo, matcher, entrada, salida, estado y duración; al pulsar una entrada se abre el detalle JSON. `additionalContext` se concatena entre hooks en `UserPromptSubmit`/`PreToolUse`/`PostToolUse`, se muestra al modelo como un mensaje temporal antes de cada llamada al LLM y se retira al terminar el turno (nunca se guarda en la sesión). `disableAllHooks: true` los apaga todos. Ver `PRODUCT_BLUEPRINT/02_COMPONENTS/11_hooks.md`.

## 🛡️ El Guardián de Seguridad (Permission Gate)

Si el agente intenta ejecutar una herramienta sensible, la llamada se detiene y se encola una petición con un `requestID` y el `sessionID` de quien la pide (`main`, `a2a:<agente>`, `delegate:<nombre>` o `hook:agent`). El chat avisa, el panel de debug (F1) lista la cola y una barra abajo muestra la petición seleccionada con su sesión, herramienta, firma y diff. El trabajo del subagente queda esperando, pero el resto de la TUI sigue usable y puedes responder sin cancelar al padre:

```text
🔐 1/2 · a2a:analyst · bash: bash:ls · diff: --- a/nota.txt
   ↑/↓ elegir · y: once · a: always · n: reject · Ctrl+P enfoca
```

- `Ctrl+P` enfoca la barra (la paleta de comandos pasa a `Ctrl+Shift+P`); `↑`/`↓` eligen la petición.
- `y` permite esa firma durante el turno actual: resuelve las pendientes iguales y no vuelve a preguntar dentro del mismo prompt; al empezar o terminar el turno caduca y un prompt nuevo vuelve a pedir permiso. No se guarda nada.
- `a` guarda la firma **literal** en `.harness/permissions.json` (o `DATA_DIR/permissions.json`) y persiste entre sesiones: aprobar `bash:grep *.log` no autoriza `bash:grep secrets.log`.
- `n` deniega la petición seleccionada y cierra todas las pendientes de la misma sesión; el subagente recibe un `deny` y no vuelve a preguntar en esa sesión.
- `/permissions pending` muestra las mismas peticiones en el chat; `/permissions reply <requestID> once|always|reject` sigue disponible para scripts y para quien prefiera escribir el comando. Las respuestas de la barra y del comando pasan por el mismo `PermissionBroker`.

Un `deny` configurado gana siempre, incluso a una firma guardada con `always`. En background o headless no hay cliente que responda: la petición queda pendiente o se rechaza según la política, pero nunca se aprueba automáticamente.

## 🔌 Integración con MCP (Model Context Protocol)

El Harness puede conectarse a cualquier servidor MCP. El archivo `mcp_config.json` permite definir los servidores externos:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem@2.4.1", "/ruta/al/proyecto"]
    }
  }
}
```

Al arrancar la TUI, el agente descubrirá e integrará automáticamente las herramientas expuestas por el servidor, con nombres `mcp_<servidor>_<tool>`. Cada llamada remota usa `TOOL_TIMEOUT` (30 s por defecto) y, si el servidor cae, se reconecta con backoff exponencial. Los servidores externos se fijan a una versión concreta y solo reciben un entorno mínimo de ejecución: las credenciales del Harness nunca se heredan. Si un servidor necesita una variable del proceso, declárala en `"allowed_env": ["NOMBRE"]` dentro de su configuración.

Los servidores `uvx` se lanzan con `scripts/uvx_mcp_wrapper.sh`. En macOS Intel ese wrapper fija `cryptography==48.0.0`, la última versión con wheel `universal2`: desde la 49 solo hay wheels `arm64` y `uvx` compilaría la dependencia desde el sdist (~40 s), agotando el handshake y retrasando el arranque más de un minuto. `MCP_CONNECT_TIMEOUT` es de 30 s para absorber la primera instalación de un servidor.

## 📐 Spec-Driven Development (SDD)

> **Siglas:** SDD = Spec-Driven Development · CA = criterio de aceptación · ADR = architecture decision record · TDD = Test-Driven Development.

El proyecto adopta **Spec-Driven Development** en su variante *spec-anchored*: los cambios relevantes empiezan con una especificación versionada en `specs/`, que captura intención, criterios de aceptación y casos borde, y evoluciona junto al código. Los tests son el puente de validación.

- [`specs/README.md`](specs/README.md) — método, niveles (ligero/estándar/completo) e índice de specs.
- [`specs/CONSTITUTION.md`](specs/CONSTITUTION.md) — principios y quality gates.
- [`docs/sdd/README.md`](docs/sdd/README.md) — guía operativa corta.
- [`PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md`](PRODUCT_BLUEPRINT/04_PROCESO/01_spec_driven_development.md) — método completo con diagramas y tablas.

| Tipo de cambio | `spec.md` | `plan.md` | `tasks.md` | ADR |
|---|---|---|---|---|
| Typo, docs, refactor mecánico | ❌ | ❌ | ❌ | ❌ |
| Bugfix acotado | Ligero | ❌ | ❌ | ❌ |
| Feature pequeña | ✅ | En el spec | En el spec | ❌ |
| Feature media/grande | ✅ | ✅ | ✅ | Si toca arquitectura |
| Arquitectura / seguridad / datos | ✅ | ✅ | ✅ | ✅ |

La decisión está registrada en [`docs/adr/0004-adoptar-spec-driven-development.md`](docs/adr/0004-adoptar-spec-driven-development.md).

## 🧪 Testing y Calidad

El proyecto cuenta con una suite de pruebas robusta. Para evitar el consumo de tokens y la dependencia de red, se utiliza un `FakeLLM` inyectable.

```bash
# Suite completa con cobertura real (incluye tests/integration):
uv run tom test

# Equivalente directo (la configuración de pyproject.toml ya incluye integración):
uv run pytest tests/ --cov=app --cov-report=term-missing

# Solo los tests de integración (MCP local y búsqueda semántica):
uv run tom test-integration
```

La configuración no silencia `RuntimeWarning` y la cobertura solo excluye los patrones que el intérprete no puede ejecutar (`pragma: no cover`, bloques `if __name__ == ...` y cuerpos `...`). Los manejadores de eventos, watchers y ramas de error se miden y se cubren con tests.

🧑‍💻 Autor
Enrique Hernández Leiva
* [LinkedIn](https://www.linkedin.com/in/enrique-hernandez-leiva/)
* [GitHub](https://github.com/enriquehernandez)
