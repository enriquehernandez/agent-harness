import asyncio
import json
from datetime import datetime
from pathlib import Path

from app.core.config import settings
from app.core.logger import logger
from app.core.harness.context import ContextManager
from app.core.harness.hooks import hook_manager
from app.core.harness.permissions import UserRole
from app.tui.review import ReviewError, run_review
from app.core.llm.registry import list_providers
from app.core.llm.base import BaseLLM
from app.core.llm import close_llm, get_llm
from app.core.pricing import get_pricing
from app.mcp.client import MCPClient
from app.core.harness.export_import import export_harness, import_harness


# Códigos de respuesta de un solo uso: se inyectan en la siguiente pregunta y
# se consumen automáticamente. Son instrucciones de estilo, no permisos.
MODE_INSTRUCTIONS = {
    "/truth": (
        "Modo TRUTH: sé directo y crítico. Apaga la cortesía, señala fallas y "
        "evita dar la razón cuando los hechos no la respaldan."
    ),
    "/human": (
        "Modo HUMAN: responde con un tono natural y cercano, como una persona "
        "hablando con otra; evita el estilo de manual corporativo."
    ),
    "/nofluff": (
        "Modo NOFLUFF: ve al grano. Omite saludos, rodeos y relleno; entrega "
        "solo lo esencial."
    ),
    "/devil": (
        "Modo DEVIL: actúa como abogado del diablo. Cuestiona la idea y enumera "
        "sus puntos débiles, riesgos y alternativas."
    ),
    "/decode": (
        "Modo DECODE: traduce el lenguaje técnico o legal a lenguaje claro; "
        "explica la letra pequeña y los términos complejos."
    ),
    "/genius": (
        "Modo GENIUS: razona paso a paso y muestra pasos verificables antes de "
        "concluir, especialmente en problemas lógicos, matemáticos o análisis profundo."
    ),
}


def mode_message(command: str) -> str:
    """Texto del mensaje temporal que se inyecta antes de la pregunta."""
    return (
        f"{MODE_INSTRUCTIONS[command]}\n\n"
        "Estas instrucciones son de estilo para esta pregunta: no cambian las "
        "reglas de AGENTS.md ni los permisos."
    )


def _role_summary(gate) -> str:
    """Rol actual y matriz de permisos para `/permissions`."""
    role = getattr(gate, "user_role", None)
    current = role.value.upper() if isinstance(role, UserRole) else "DESCONOCIDO"
    return (
        "### 👤 Rol de permisos\n\n"
        f"**Rol actual:** `{current}`\n\n"
        "**Matriz por rol:**\n\n"
        "| Grupo | ADMIN | OPERATOR | VIEWER |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| Lectura | ALLOW | ALLOW | ALLOW |\n"
        "| Sensibles (`bash`, `write_file`, `edit_file`) | ALLOW | ASK | DENY |\n"
        "| Resto / MCP / desconocidas | ALLOW | ALLOW | DENY |\n\n"
        "*El rol fija el techo. Una política `ASK` puede pedir aprobación aunque "
        "el techo sea `ALLOW`.*\n\n"
        "*`/permissions role <admin|operator|viewer>` cambia el rol local; "
        "no es autenticación.*"
    )


AVAILABLE_COMMANDS = [
    "/help", "/shortcuts", "/model", "/provider", "/tools", "/subagents",
    "/skills", "/hooks", "/reload", "/tokens", "/compact", "/verbose", "/clear", "/debug",
    "/review",
    "/permissions", "/export", "/config", "/session", "/memory", "/doctor", "/trace", "/cost", "/quit",
    *MODE_INSTRUCTIONS,
]


async def handle_command(command: str, ctx: ContextManager, state: dict, llm: BaseLLM, app) -> bool:
    parts = command.strip().split()
    cmd = parts[0].lower()

    if cmd in ("/quit", "/exit"):
        await app.write_to_chat("👋 Saliendo del Harness...", type="system")
        app.exit()
        return True

    elif cmd in MODE_INSTRUCTIONS:
        question = " ".join(parts[1:]).strip()
        app.pending_mode = cmd
        app.pending_question = question or None
        suffix = f" y enviaré `{question}`" if question else ""
        await app.write_to_chat(
            f"🎮 Modo `{cmd}` activado para una sola pregunta{suffix}.", type="system")
        return True

    elif cmd == "/help":
        help_text = (
            "### 🛠️ Comandos Disponibles\n\n"
            "| Comando | Descripción |\n"
            "| :--- | :--- |\n"
            "| `/help` | Muestra esta ayuda |\n"
            "| `/shortcuts` | Muestra los atajos de teclado |\n"
            "| `/model [nombre]` | Muestra o cambia el LLM actual |\n"
            "| `/provider [nombre]` | Muestra o cambia el proveedor (openai/openrouter/etc) |\n"
            "| `/tools` | Lista las herramientas disponibles en el Registry |\n"
            "| `/subagents` | Lista los subagentes registrados |\n"
            "| `/skills` | Lista todas las habilidades (tools + subagents) |\n"
            "| `/hooks [reload]` | Lista los hooks activos y sus errores; `reload` recarga la config |\n"
            "| `/reload [skills/permissions/tools]` | Recarga `skills`, `permissions` o `tools` |\n"
            "| `/tokens` | Muestra el contexto real y el consumo del último turno |\n"
            "| `/cost` | 💰 Muestra el coste real (USD) del último turno |\n"
            "| `/compact [estrategia]` | Fuerza la compactación (sliding/summarize/none) |\n"
            "| `/verbose [on/off]` | Muestra/oculta los detalles de la compactación |\n"
            "| `/clear` | Limpia el historial de conversación |\n"
            "| `/debug [on/off/clear]` | Controla el panel de debug |\n"
            "| `/review [foco]` | Revisa el diff en un subagente aislado de solo lectura |\n"
            "| `/permissions` | Muestra el rol actual, la matriz y los permisos guardados |\n"
            "| `/permissions role [admin/operator/viewer]` | Consulta o cambia el rol local (no es autenticación) |\n"
            "| `/permissions [pending/reply <requestID> <once/always/reject>]` | Lista o responde peticiones pendientes |\n"
            "| `/export [formato]` | Exporta la conversación (markdown/json) |\n"
            "| `/config export [ruta]` | Exporta la configuración del harness a un `.tar.gz` |\n"
            "| `/config import [--confirm] <ruta>` | Importa una configuración desde un `.tar.gz` |\n"
            "| `/memory [clear/migrate]` | Gestiona la memoria persistente |\n"
            "| `/session [list/load/delete/save/new]` | Gestiona las sesiones guardadas |\n"
            "| `/doctor` | 🩺 Diagnóstico del estado del sistema |\n"
            "| `/trace` | 📊 Muestra el uso real de tokens del último turno |\n"
            "| `/quit` | Sale del programa |\n"
            "\n### 🎮 Códigos de respuesta (un solo uso)\n\n"
            "| Código | Efecto |\n"
            "| :--- | :--- |\n"
            "| `/truth` | Sin cortesía; crítica honesta y fallas. |\n"
            "| `/human` | Tono natural y cercano. |\n"
            "| `/nofluff` | Sin saludos, rodeos ni relleno. |\n"
            "| `/devil` | Abogado del diablo; busca puntos débiles. |\n"
            "| `/decode` | Traduce lenguaje técnico o legal. |\n"
            "| `/genius` | Pasos verificables antes de concluir. |\n"
            "Ejemplo: `/devil ¿Qué fallos tiene este plan?`\n"
            "\n### 💡 Skills\n\n"
            "Escribe `@` seguido del nombre de la skill para cargarla automáticamente.\n"
            "Ejemplo: `@improve-codebase-architecture ¿Cómo está mi proyecto?`\n"
            "\n### 💵 Pricing\n\n"
            "El coste se calcula usando `pricing_config.json` y `pricing.json`.\n"
            "Puedes ajustar el TTL de la caché de precios en `.env` con `PRICING_CACHE_TTL_DAYS`.\n"
        )

        await app.write_to_chat(help_text, type="agent")
        return True

    elif cmd == "/shortcuts" or cmd == "/hotkeys":
        shortcuts = (
            "### ⌨️ Atajos de Teclado\n\n"
            "| Atajo | Acción |\n"
            "| :--- | :--- |\n"
            "| `Ctrl + U` | Limpiar la caja de texto actual |\n"
            "| `Ctrl + L` | Limpiar todo el historial del chat |\n"
            "| `Ctrl + Q` | Salir de la aplicación |\n"
            "| `F1` | Alternar panel de debug |\n"
            "| `Ctrl + P` | Enfocar la barra de permisos pendientes |\n"
            "| `↑` / `↓` | Elegir petición en la barra de permisos |\n"
            "| `y` / `a` / `n` | Responder once / always / reject desde la barra |\n"
            "| `Enter` | Enviar el mensaje o comando |\n"
        )
        await app.write_to_chat(shortcuts, type="agent")
        return True

    elif cmd == "/doctor":

        txt = "### 🩺 Diagnóstico del Sistema\n\n"
        issues = 0

        # 1. LLM Config
        txt += "#### ⚙️ Configuración del LLM\n"
        if settings.LLM_PROVIDER == "fake":
            txt += "- ⚠️ Usando `FakeLLM` (no hay conexión real a IA).\n"
        else:
            api_key = getattr(
                settings, f"{settings.LLM_PROVIDER.upper()}_API_KEY", "")
            if not api_key or "..." in api_key:
                txt += f"- ❌ Falta `{settings.LLM_PROVIDER.upper()}_API_KEY` válida en .env.\n"
                issues += 1
            else:
                txt += f"- ✅ LLM configurado: `{settings.LLM_PROVIDER}`.\n"

        # 2. MCP Config
        txt += "\n#### 🔌 Servidores MCP\n"
        config_path = Path("mcp_config.json")
        if not config_path.exists():
            txt += "- ⚠️ No existe `mcp_config.json`. El agente no tendrá tools remotas.\n"
        else:
            try:
                config = json.loads(config_path.read_text())
                servers = config.get("mcpServers", {})
                if not servers:
                    txt += "- ⚠️ No hay servidores MCP configurados.\n"
                for name, conf in servers.items():
                    cmd = conf.get("command", "")
                    args = conf.get("args", [])
                    env = conf.get("env")
                    allowed_env = conf.get("allowed_env")
                    client = MCPClient(
                        command=cmd, args=args, env=env, allowed_env=allowed_env)
                    try:
                        await client.connect()
                        txt += f"- ✅ `{name}` (`{cmd}`) conectado.\n"
                        await client.disconnect()
                    except Exception as e:
                        txt += f"- ❌ `{name}` (`{cmd}`) no responde: {e}.\n"
                        issues += 1
            except Exception as e:
                txt += f"- ❌ Error parseando `mcp_config.json`: {e}\n"
                issues += 1

        # 3. Skills
        txt += "\n#### 🧠 Skills\n"
        skills_dir = Path(".agents/skills")
        if not skills_dir.exists():
            txt += "- ⚠️ No existe el directorio `.agents/skills/`.\n"
        else:
            installed = [d.name for d in skills_dir.iterdir() if (
                d / "SKILL.md").exists()]
            if not installed:
                txt += "- ⚠️ No hay skills instaladas.\n"
            else:
                txt += f"- ✅ {len(installed)} skill(s) detectada(s): `{', '.join(installed)}`\n"

        # 4. Memoria
        txt += "\n#### 💾 Memoria\n"
        txt += f"- Backend: `{settings.MEMORY_BACKEND}`\n"

        if settings.MEMORY_BACKEND == "sqlite":
            if not settings.memory_db.exists():
                txt += "- ⚠️ La base de datos SQLite (FTS5) aún no se ha creado.\n"
            else:
                txt += f"- ✅ Base de datos FTS5 en `{settings.memory_db}`.\n"

        elif settings.MEMORY_BACKEND == "vector":
            if not settings.vector_db.exists():
                txt += "- ⚠️ La base de datos vectorial aún no se ha creado (se creará al guardar).\n"
            else:
                txt += f"- ✅ Base de datos vectorial en `{settings.vector_db}`.\n"

        elif settings.MEMORY_BACKEND == "files":
            if not settings.memory_files_dir.exists():
                txt += "- ⚠️ El directorio de archivos de memoria aún no se ha creado.\n"
            else:
                txt += f"- ✅ Archivos de memoria en `{settings.memory_files_dir}`.\n"

        else:
            txt += f"- ✅ Almacenamiento en `{settings.DATA_DIR}`.\n"

        # 5. Sesiones y Permisos
        txt += "\n#### 🔐 Seguridad y Sesiones\n"
        if settings.permissions_file.exists():
            txt += "- ✅ Archivo de permisos persistentes existe.\n"
        else:
            txt += "- ⚠️ No hay permisos guardados (todo pedirá confirmación).\n"

        sessions = app.session_manager.list_sessions(
        ) if hasattr(app, "session_manager") else []
        txt += f"- Sesiones guardadas: `{len(sessions)}`\n"

        # Resultado final
        if issues == 0:
            txt += "\n**✨ Todo en orden. Listo para trabajar.**"
        else:
            txt += f"\n**⚠️ Se encontraron {issues} problema(s) crítico(s).**"

        await app.write_to_chat(txt, type="agent")
        return True

    elif cmd == "/trace":
        usage = getattr(app, "last_usage", None)
        model = getattr(app, "last_model", "Desconocido")

        if not usage:
            await app.write_to_chat("⚠️ No hay datos de uso recientes. Envía un mensaje primero.", type="system")
            return True

        prompt = usage.get("prompt_tokens", 0)
        completion = usage.get("completion_tokens", 0)
        cached = usage.get("prompt_tokens_details", {}).get(
            "cached_tokens", 0) if isinstance(usage.get("prompt_tokens_details"), dict) else 0
        total = usage.get("total_tokens", 0)

        txt = f"### 📊 Traza del Último Turno\n\n"
        txt += f"**Modelo:** `{model}`\n\n"
        txt += "| Métrica | Tokens |\n"
        txt += "| :--- | :--- |\n"
        txt += f"| Prompt (Entrada) | `{prompt}` |\n"
        txt += f"| Completion (Salida) | `{completion}` |\n"
        if cached:
            txt += f"| 🎯 Cached (Ahorro) | `{cached}` |\n"
        txt += f"| **Total** | `{total}` |\n\n"

        if cached > 0:
            txt += f"✨ *Prompt Caching activo: {cached} tokens leídos de caché.*\n"
        else:
            txt += "💡 *Consejo: Activa `ENABLE_PROMPT_CACHING=true` en .env para ahorrar costes en prompts largos.*\n"

        await app.write_to_chat(txt, type="agent")
        return True

    elif cmd == "/cost":
        usage = getattr(app, "last_usage", None)
        cost = getattr(app, "last_cost", 0.0)
        total_cost = getattr(app, "total_cost", 0.0)
        model = getattr(app, "last_model", "Desconocido")

        if not usage:
            await app.write_to_chat("⚠️ No hay datos de coste. Envía un mensaje primero.", type="system")
            return True

        # 🔥 Comprobamos si el modelo está en el catálogo de precios
        is_known_model = False
        if app.agent_loop and app.agent_loop.pricing and app.agent_loop.pricing._prices:
            is_known_model = model in app.agent_loop.pricing._prices

        prompt = usage.get("prompt_tokens", 0)
        completion = usage.get("completion_tokens", 0)
        total = usage.get("total_tokens", 0)

        # El desglose real llega en el evento `result`; si falta (eventos
        # antiguos o mocks), se mantiene la estimación proporcional explícita.
        breakdown = getattr(app, "last_cost_breakdown", None)
        if isinstance(breakdown, dict) and "input_cost" in breakdown:
            input_cost = breakdown.get("input_cost", 0.0)
            output_cost = breakdown.get("output_cost", 0.0)
        else:
            input_cost = cost * (prompt / total) if total else 0.0
            output_cost = cost * (completion / total) if total else 0.0

        txt = f"### 💰 Coste del Último Turno\n\n"
        txt += f"**Modelo:** `{model}`\n\n"

        if not is_known_model:
            txt += "⚠️ **El modelo no se encuentra en el catálogo de precios.**\n"
            txt += "💡 *Verifica que `pricing_config.json` apunta a la API correcta y que el caché se ha generado.*\n\n"

        txt += "| Concepto | Tokens | Coste (USD) |\n"
        txt += "| :--- | :--- | :--- |\n"
        txt += f"| Entrada | `{prompt}` | `${input_cost:.6f}` |\n"
        txt += f"| Salida | `{completion}` | `${output_cost:.6f}` |\n"
        txt += f"| **Total** | `{total}` | **`${cost:.6f}`** |\n"

        txt += f"\n**Coste acumulado de la sesión:** `${total_cost:.6f}`\n"
        txt += ("*El consumo acumula todas las llamadas del turno: cada paso "
                "con tools reenvía el contexto.*\n")

        if is_known_model and cost == 0.0:
            txt += "✨ *Este modelo es **gratuito** en el proveedor actual.*\n"
        elif not is_known_model:
            txt += "❌ *No se pudo calcular el coste (modelo desconocido).*\n"

        await app.write_to_chat(txt, type="agent")
        return True

    elif cmd == "/tools":
        if not app.registry:
            await app.write_to_chat("❌ El Registry no está inicializado.", type="system")
            return True

        tools = app.registry.names()
        if not tools:
            await app.write_to_chat("No hay herramientas registradas.", type="system")
            return True

        txt = "### 🧰 Herramientas Disponibles\n\n"
        txt += "| Nombre | Origen |\n"
        txt += "| :--- | :--- |\n"
        for name in tools:
            tool = app.registry.get(name)
            origin = "MCP" if "[MCP]" in tool.description else "Local"
            txt += f"| `{name}` | {origin} |\n"

        await app.write_to_chat(txt, type="agent")
        return True

    elif cmd == "/subagents":
        if not app.registry:
            await app.write_to_chat("❌ El Registry no está inicializado.", type="system")
            return True

        subagents = [name for name in app.registry.names()
                     if name.startswith("delegate_")]

        if not subagents:
            await app.write_to_chat("No hay subagentes registrados.", type="system")
            return True

        txt = "### 🤖 Subagentes Registrados\n\n"
        txt += "| Nombre | Descripción |\n"
        txt += "| :--- | :--- |\n"
        for name in subagents:
            tool = app.registry.get(name)
            txt += f"| `{name}` | {tool.description[:80]}... |\n"

        await app.write_to_chat(txt, type="agent")
        return True

    elif cmd == "/skills":
        if not app.registry:
            await app.write_to_chat("❌ El Registry no está inicializado.", type="system")
            return True

        # Tools del registry
        tools = app.registry.names()
        subagents = [name for name in tools if name.startswith("delegate_")]
        regular_tools = [
            name for name in tools if not name.startswith("delegate_")]

        # Skills instaladas en .agents/skills/
        from app.tools.skills import LoadSkillTool
        skill_tool = LoadSkillTool()
        installed_skills = skill_tool.discover_skills()

        txt = "### 🧠 Skills Disponibles\n\n"

        txt += "#### 🛠️ Herramientas Locales\n"
        for name in regular_tools:
            tool = app.registry.get(name)
            origin = "MCP" if "[MCP]" in tool.description else "Local"
            txt += f"- `{name}` ({origin}): {tool.description[:60]}...\n"

        if subagents:
            txt += "\n#### 🤖 Subagentes\n"
            for name in subagents:
                tool = app.registry.get(name)
                txt += f"- `{name}`: {tool.description[:60]}...\n"

        if installed_skills:
            txt += "\n#### 📦 Skills Instaladas (usa `@nombre` para cargarlas)\n"
            for name in installed_skills:
                txt += f"- `@{name}`\n"
        else:
            txt += "\n_No hay skills instaladas en `.agents/skills/`._\n"

        await app.write_to_chat(txt, type="agent")
        return True

    elif cmd == "/hooks":
        target = parts[1].lower() if len(parts) > 1 else None
        if target not in (None, "reload"):
            await app.write_to_chat(
                f"❌ Objetivo desconocido: `{target}`. Uso: `/hooks [reload]`",
                type="system")
            return True

        if target == "reload":
            try:
                hook_manager.reload()
            except Exception as exc:
                logger.warning(f"No se pudieron recargar los hooks: {exc}")
                await app.write_to_chat(
                    f"❌ No se pudieron recargar los hooks: {exc}", type="system")
                return True
            header = "✅ Configuración de hooks recargada.\n\n"
        else:
            header = ""

        await app.write_to_chat(header + hook_manager.describe(), type="agent")
        return True

    elif cmd == "/reload":
        target = parts[1].lower() if len(parts) > 1 else None

        if target == "skills":
            import re
            from app.tools.skills import LoadSkillTool
            from app.tui.suggester import CombinedSuggester

            skills = LoadSkillTool().discover_skills()
            skills_list = ", ".join(
                f"'{s}'" for s in skills) if skills else "ninguna"
            if getattr(app, "ctx", None) and app.ctx.messages:
                current_prompt = app.ctx.messages[0]["content"]
                app.ctx.messages[0]["content"] = re.sub(
                    r"Available skills:.*",
                    f"Available skills: {skills_list}.",
                    current_prompt,
                    count=1,
                    flags=re.MULTILINE,
                )
            app.query_one(
                "#input-box").suggester = CombinedSuggester(AVAILABLE_COMMANDS)
            await app.write_to_chat(
                f"✅ Skills recargadas: {', '.join(skills) or 'ninguna'}", type="system")

        elif target == "permissions":
            app.gate.reload_persisted()
            await app.write_to_chat(
                f"✅ Permisos recargados desde `{settings.permissions_file}`.", type="system")

        elif target == "tools":
            previous_ctx = app.ctx
            await app._close_llms()
            for client in reversed(getattr(app, "mcp_clients", [])):
                try:
                    await client.disconnect()
                except Exception:
                    logger.warning(
                        "Error desconectando cliente MCP al recargar tools", exc_info=True)
            app.mcp_clients.clear()
            await app.initialize_agent()
            app.ctx = previous_ctx
            await app.write_to_chat(
                "✅ Herramientas y conexiones MCP recargadas (contexto conservado).", type="system")

        else:
            suffix = f" Objetivo desconocido: `{target}`." if target else ""
            await app.write_to_chat(
                f"❌{suffix} Uso: `/reload [skills|permissions|tools]`", type="system")
        return True

    elif cmd == "/tokens":
        estimate = ctx.estimate_tokens()
        limit = llm.max_context_window or 0
        last_call = getattr(app, "last_call_usage", None)
        if isinstance(last_call, dict) and last_call.get("prompt_tokens"):
            tokens = last_call["prompt_tokens"]
            context_label = "Contexto de la última llamada (real)"
        else:
            tokens = estimate
            context_label = "Contexto actual (estimado)"
        percentage = (tokens / limit) * 100 if limit else 0.0

        lines = [
            "**Uso de Tokens:**",
            "",
            f"**{context_label}:** `{tokens}` / `{limit}` "
            f"(`{percentage:.1f}%`)",
        ]

        usage = getattr(app, "last_usage", None)
        if isinstance(usage, dict) and usage:
            lines += [
                "",
                "**Consumo del último turno (acumulado):**",
                f"- Entrada: `{usage.get('prompt_tokens', 0)}`",
                f"- Salida: `{usage.get('completion_tokens', 0)}`",
                f"- Total: `{usage.get('total_tokens', 0)}`",
            ]

        await app.write_to_chat("\n".join(lines), type="agent")
        return True

    elif cmd == "/clear":
        ctx.clear()
        scroll = app.query_one("#chat-scroll")
        await scroll.remove_children()
        await app.write_to_chat("🧹 Historial de conversación limpiado.", type="system")
        return True

    elif cmd == "/provider":
        if len(parts) > 1:
            new_provider = parts[1].lower()
            created: list[BaseLLM] = []
            try:
                # Construimos todo antes de mutar: si un LLM secundario falla,
                # el proveedor anterior sigue siendo el vigente.
                new_pricing = get_pricing(new_provider)
                new_llm = None
                if app.agent_loop:
                    new_llm = get_llm(new_provider)
                    created.append(new_llm)
                critic = getattr(app, "critic_tool", None)
                new_critic_llm = None
                if critic is not None:
                    new_critic_llm = get_llm(
                        new_provider, model=settings.A2A_REVIEWER_MODEL or None)
                    created.append(new_critic_llm)
                registry = getattr(app, "registry", None)
                reviewer = (registry.get("delegate_to_reviewer")
                            if registry is not None else None)
                new_reviewer_llm = None
                if reviewer is not None:
                    new_reviewer_llm = get_llm(new_provider)
                    created.append(new_reviewer_llm)
                orchestrator = (registry.get("delegate_task")
                                if registry is not None else None)
                new_orchestrator_llm = None
                if orchestrator is not None:
                    new_orchestrator_llm = get_llm(new_provider)
                    created.append(new_orchestrator_llm)

                # Capturamos los clientes viejos antes de tocar nada: reviewer
                # y orquestador podrían compartir el mismo objeto.
                old_llms = [llm]
                if app.agent_loop:
                    old_llms.append(app.agent_loop.llm)
                if critic is not None:
                    old_llms.append(critic.llm)
                if reviewer is not None:
                    old_llms.append(reviewer.llm)
                if orchestrator is not None:
                    old_llms.append(orchestrator.llm)

                if app.agent_loop:
                    app.agent_loop.llm = new_llm
                    app.agent_loop.provider_name = new_provider
                    app.agent_loop.pricing = new_pricing
                if critic is not None:
                    critic.llm = new_critic_llm
                if reviewer is not None:
                    reviewer.llm = new_reviewer_llm
                if orchestrator is not None:
                    orchestrator.llm = new_orchestrator_llm

                state["provider"] = new_provider
                app.update_dashboard("Listo")
                await app.write_to_chat(
                    f"✅ Proveedor cambiado a: **{new_provider}**", type="system"
                )
                seen: set[int] = set()
                for old in old_llms:
                    if old is None or id(old) in seen:
                        continue
                    seen.add(id(old))
                    await close_llm(old)
            except Exception as e:
                # Si falló a mitad, no dejamos abiertos los clientes nuevos.
                for pending in created:
                    await close_llm(pending)
                await app.write_to_chat(
                    f"❌ Error al cambiar de proveedor: {e}", type="system"
                )
        else:
            current = state.get("provider", "desconocido")
            available = ", ".join(list_providers())
            model_name = getattr(llm, "model_name", getattr(
                llm, "model", "Desconocido"))
            info = (
                f"### ⚙️ Configuración Actual\n\n"
                f"**Proveedor:** `{current.upper()}`\n\n"
                f"**Modelo:** `{model_name}`\n\n"
                f"**Proveedores disponibles:**\n"
                f"`{available}`"
            )
            await app.write_to_chat(info, type="agent")
        return True

    elif cmd == "/model":
        if len(parts) > 1:
            new_model = parts[1]
            provider = state.get("provider", settings.LLM_PROVIDER)
            try:
                new_llm = get_llm(provider, model=new_model)
                state["model"] = new_model
                if app.agent_loop:
                    app.agent_loop.llm = new_llm
                app.update_dashboard("Listo")
                await app.write_to_chat(
                    f"✅ Modelo cambiado a: **{new_model}** (provider: `{provider}`)",
                    type="system",
                )
                await close_llm(llm)
            except Exception as e:
                await app.write_to_chat(
                    f"❌ Error al cambiar de modelo: {e}", type="system"
                )
        else:
            current = state.get("model", "desconocido")
            provider = state.get("provider", "desconocido")
            await app.write_to_chat(
                f"### ⚙️ Modelo Actual\n\n"
                f"**Modelo:** `{current}`\n\n"
                f"**Proveedor:** `{provider.upper()}`\n\n"
                f"Usa `/model <nombre>` para cambiarlo.",
                type="agent",
            )
        return True

    elif cmd == "/compact":
        strategy_arg = parts[1].lower() if len(parts) > 1 else "summarize"
        if strategy_arg not in ("summarize", "sliding", "none"):
            await app.write_to_chat("❌ Estrategias válidas: `summarize`, `sliding`, `none`.", type="system")
            return True

        # 🔥 Guardar la estrategia actual y restaurarla después (no permanente)
        previous_strategy = ctx.strategy
        strategy_name = ctx.set_strategy(strategy_arg)
        await app.write_to_chat(f"🗜️ **Compactando contexto** (Estrategia: `{strategy_name}`)...", type="system")

        old_len = len(ctx.messages)
        old_tokens = ctx.estimate_tokens()

        verbose = getattr(app, 'verbose_mode', False)
        try:
            summary_text = await ctx.force_compact(llm, verbose=verbose)
        finally:
            # La estrategia es un cambio temporal aunque la compactación falle.
            ctx.strategy = previous_strategy

        new_len = len(ctx.messages)
        new_tokens = ctx.estimate_tokens()

        summary = (
            f"✅ **Contexto compactado**\n\n"
            f"- Mensajes: `{old_len}` ➡️ `{new_len}`\n"
            f"- Tokens: `{old_tokens}` ➡️ `{new_tokens}`"
        )
        await app.write_to_chat(summary, type="agent")
        if verbose and summary_text:
            clean_summary = summary_text.replace("--- Summary of previous conversation ---", "").replace(
                "----------------------------------------", "").strip()
            await app.write_to_chat(
                f"🔊 **Resumen de compactación:**\n\n{clean_summary}",
                type="system"
            )

        return True

    elif cmd == "/verbose":
        if len(parts) > 1:
            subcmd = parts[1].lower()
            if subcmd == "on":
                app.verbose_mode = True
                await app.write_to_chat("🔊 **Modo verbose ACTIVADO.**", type="system")
            elif subcmd == "off":
                app.verbose_mode = False
                await app.write_to_chat("🔇 **Modo verbose DESACTIVADO.**", type="system")
            else:
                await app.write_to_chat("❌ Usa `/verbose on` o `/verbose off`.", type="system")
        else:
            status = "ACTIVADO" if getattr(
                app, 'verbose_mode', False) else "DESACTIVADO"
            await app.write_to_chat(f"🔊 **Verbose:** `{status}`", type="system")
        return True

    elif cmd == "/debug":
        if len(parts) > 1:
            subcmd = parts[1].lower()
            if subcmd == "on":
                # El panel, `debug_mode` y el nivel del logger se mueven juntos;
                # F1 usa el mismo camino.
                await app.toggle_debug_panel(True)
                await app.write_to_chat("🔔 **Debug ACTIVADO.** Panel abierto.", type="system")
            elif subcmd == "off":
                await app.toggle_debug_panel(False)
                await app.write_to_chat("🔕 **Debug DESACTIVADO.** Panel cerrado.", type="system")
            elif subcmd == "clear":
                app.clear_debug_events()
                await app.write_to_chat("🧹 **Panel de debug limpiado.**", type="system")
            else:
                await app.write_to_chat(f"❌ Subcomando desconocido: `{subcmd}`. Usa `on`, `off` o `clear`.", type="system")
        else:
            status = ("ACTIVADO" if getattr(app, "debug_mode", False)
                      else "DESACTIVADO")
            await app.write_to_chat(f"🪲 **Debug:** `{status}`\nUsa `/debug on`, `/debug off` o `/debug clear`.", type="system")
        return True

    elif cmd == "/review":
        focus = " ".join(parts[1:]).strip()
        await app.write_to_chat(
            "🔎 Revisando el diff en un subagente aislado...", type="system")
        try:
            answer = await run_review(
                app=app, state=state, llm=llm, focus=focus)
        except ReviewError as exc:
            await app.write_to_chat(f"⚠️ {exc}", type="system")
            return True
        except Exception as exc:
            await app.write_to_chat(
                f"❌ Error en la revisión: {exc}", type="system")
            return True
        finally:
            # `app.py` crea un cliente por comando; `/review` puede tenerlo vivo
            # varios minutos, así que lo cerramos al terminar (también si falla).
            await close_llm(llm)

        await app.write_to_chat(
            f"### 🔎 Revisión independiente\n\n{answer}", type="agent")
        return True

    elif cmd == "/permissions":
        subcmd = parts[1].lower() if len(parts) > 1 else None

        if subcmd == "role":
            gate = getattr(app, "gate", None)
            if gate is None:
                await app.write_to_chat(
                    "❌ El Permission Gate no está inicializado.", type="system")
                return True

            if len(parts) > 2:
                value = parts[2].lower()
                try:
                    role = UserRole(value)
                except ValueError:
                    await app.write_to_chat(
                        "❌ Rol no válido. Usa `admin`, `operator` o `viewer`.",
                        type="system",
                    )
                    return True
                gate.set_current_user(getattr(gate, "user_id", "local"), role)
                await app.write_to_chat(
                    f"✅ Rol local cambiado a `{role.value.upper()}`. "
                    "Es un cambio de sesión, no autenticación.",
                    type="system",
                )
                return True

            await app.write_to_chat(_role_summary(gate), type="agent")
            return True

        if subcmd == "pending":
            broker = getattr(app, "permission_broker", None)
            if broker is None:
                await app.write_to_chat("No hay cola de permisos activa.", type="system")
                return True

            pending = broker.list_pending()
            if not pending:
                await app.write_to_chat("No hay peticiones pendientes.", type="system")
                return True

            txt = "### ⏳ Peticiones de permiso pendientes\n\n"
            for request in pending:
                txt += (
                    f"- `{request.request_id}` · sesión `{request.session_id}` · "
                    f"`{request.tool_name}` → `{request.signature}`\n"
                )
            txt += "\nResponde con `/permissions reply <requestID> once|always|reject`."
            await app.write_to_chat(txt, type="agent")
            return True

        if subcmd == "reply":
            if len(parts) != 4:
                await app.write_to_chat(
                    "Uso: `/permissions reply <requestID> <once|always|reject>`.",
                    type="system",
                )
                return True

            broker = getattr(app, "permission_broker", None)
            if broker is None:
                await app.write_to_chat("No hay cola de permisos activa.", type="system")
                return True

            request_id, answer = parts[2], parts[3]
            try:
                applied = broker.reply(request_id, answer)
            except ValueError as e:
                await app.write_to_chat(f"❌ {e}", type="system")
                return True
            if not applied:
                await app.write_to_chat(
                    f"No hay petición pendiente `{request_id}`.", type="system")
                return True
            await app.write_to_chat(
                f"✅ Respuesta `{answer}` registrada para `{request_id}`.",
                type="system",
            )
            return True

        role_text = _role_summary(getattr(app, "gate", None))
        perm_file = settings.permissions_file
        if not perm_file.exists():
            await app.write_to_chat(
                f"{role_text}\n\nNo hay permisos guardados en `{perm_file}`.",
                type="system",
            )
            return True

        data = json.loads(perm_file.read_text())
        allowed = data.get("session_allowed", [])
        if not isinstance(allowed, list):
            allowed = list(allowed.keys()) if isinstance(allowed, dict) else []

        if not allowed:
            await app.write_to_chat(
                f"{role_text}\n\nNo hay herramientas con 'Permitir siempre'.",
                type="system",
            )
            return True

        txt = f"{role_text}\n\n### 🔐 Permisos Permanentes\n\n"
        for tool in allowed:
            txt += f"- `{tool}`\n"
        txt += f"\n*Para borrarlos, elimina el archivo `{settings.permissions_file}`.*"

        await app.write_to_chat(txt, type="agent")
        return True

    elif cmd == "/export":
        fmt = parts[1].lower() if len(parts) > 1 else "markdown"
        file_path = parts[2] if len(parts) > 2 else None

        from app.core.harness.transcript import render_transcript
        text = render_transcript(ctx.messages, fmt)

        if file_path:
            Path(file_path).write_text(text, encoding="utf-8")
            await app.write_to_chat(f"✅ Exportado a `{file_path}` en formato `{fmt}`.", type="system")
        else:
            await app.write_to_chat(f"```\n{text}\n```", type="agent")
        return True

    elif cmd == "/config":
        subcmd = parts[1].lower() if len(parts) > 1 else None
        if subcmd == "export":
            if len(parts) > 2:
                out_path = Path(parts[2]).expanduser()
            else:
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                out_path = Path.cwd() / f"harness-config-{stamp}.tar.gz"
            try:
                created = export_harness(Path.cwd(), out_path)
                await app.write_to_chat(
                    f"✅ Configuración exportada a `{created}`.", type="system")
            except Exception as e:
                await app.write_to_chat(
                    f"❌ Error exportando configuración: {e}", type="system")
            return True

        if subcmd == "import":
            args = parts[2:]
            confirm = "--confirm" in args
            paths = [a for a in args if a != "--confirm"]
            if len(paths) != 1:
                await app.write_to_chat(
                    "Uso: `/config import <ruta.tar.gz>` y luego "
                    "`/config import --confirm <ruta.tar.gz>` para confirmar.",
                    type="system")
                return True
            archive = Path(paths[0]).expanduser()
            if not confirm:
                await app.write_to_chat(
                    f"⚠️ Importar `{archive}` restaurará archivos en el directorio actual "
                    f"(`{Path.cwd()}`) y puede sobrescribir configuración existente. "
                    f"Para continuar, ejecuta: `/config import --confirm {archive}`",
                    type="system")
                return True
            try:
                restored = import_harness(archive, Path.cwd())
                await app.write_to_chat(
                    f"✅ Configuración importada desde `{archive}` en `{restored}`.",
                    type="system")
            except Exception as e:
                await app.write_to_chat(
                    f"❌ Error importando configuración: {e}", type="system")
            return True

        if subcmd is None:
            await app.write_to_chat(
                "Uso: `/config export [ruta.tar.gz]` | "
                "`/config import [--confirm] <ruta.tar.gz>`",
                type="system")
            return True

        await app.write_to_chat(
            f"❌ Subcomando desconocido: `{subcmd}`. "
            "Uso: `/config export [ruta]` | `/config import [--confirm] <ruta>`",
            type="system")
        return True

    elif cmd == "/memory":
        if len(parts) > 1:
            subcmd = parts[1].lower()
            if subcmd == "clear":
                if getattr(app, "memory_store", None) is not None:
                    await app.memory_store.clear()
                    await app.write_to_chat("🧹 Memoria limpiada.", type="system")
                else:
                    await app.write_to_chat("❌ Store no inicializado.", type="system")
            elif subcmd == "migrate":
                if getattr(app, "memory_store", None) is None:
                    await app.write_to_chat("❌ Store no inicializado.", type="system")
                    return True

                target = parts[2].lower() if len(parts) > 2 else "sqlite"
                from app.core.harness.memory.factory import create_memory_store
                from app.tools.memory import MemorySaveTool, MemoryRecallTool

                new_store = create_memory_store(target)
                old_entries = await app.memory_store.get_all()
                for entry in old_entries:
                    await new_store.save(entry)

                # Cerrar el store viejo si tiene close()
                if hasattr(app.memory_store, "close"):
                    import inspect
                    if inspect.iscoroutinefunction(app.memory_store.close):
                        await app.memory_store.close()
                    else:
                        app.memory_store.close()

                app.memory_store = new_store

                if hasattr(new_store, "close"):
                    import inspect
                    if inspect.iscoroutinefunction(new_store.close):
                        await new_store.close()
                    else:
                        new_store.close()
                elif hasattr(new_store, "commit"):
                    await new_store.commit()

                # Re-registrar tools con el nuevo store
                app.registry.register(MemorySaveTool(store=new_store))
                app.registry.register(MemoryRecallTool(store=new_store))

                if app.agent_loop:
                    app.agent_loop.tools = app.registry

                # 🔥 Actualizar el system prompt del contexto con el nuevo preamble
                if getattr(app, "ctx", None) and app.ctx.messages and app.ctx.messages[0].get("role") == "system":
                    new_preamble = new_store.preamble()
                    if new_preamble:
                        current = app.ctx.messages[0]["content"]
                        # Reemplazar la sección de memoria si existe, o añadirla al final
                        if "[Long-term memory]:" in current:
                            import re
                            current = re.sub(
                                r"\[Long-term memory\]:\n.*?(?=\n\n|\Z)",
                                f"[Long-term memory]:\n{new_preamble}",
                                current,
                                flags=re.DOTALL,
                            )
                        else:
                            current += f"\n\n[Long-term memory]:\n{new_preamble}"
                        app.ctx.messages[0]["content"] = current

                await app.write_to_chat(
                    f"✅ Memoria migrada a `{target}` y herramientas actualizadas.",
                    type="system",
                )
            else:
                await app.write_to_chat("Uso: `/memory clear` o `/memory migrate sqlite`", type="system")
        return True

    elif cmd == "/session":
        if len(parts) > 1:
            subcmd = parts[1].lower()
            if subcmd == "list":
                from app.core.harness.session import SessionManager
                sessions = SessionManager.list_sessions()
                if not sessions:
                    await app.write_to_chat("No hay sesiones guardadas.", type="system")
                    return True

                txt = "### 📁 Sesiones Guardadas\n\n"
                txt += "| ID | Fecha | Mensajes |\n"
                txt += "| :--- | :--- | :--- |\n"
                for s in sessions:
                    txt += f"| `{s['id']}` | {s['timestamp'][:19]} | {s['message_count']} |\n"

                await app.write_to_chat(txt, type="agent")
                return True

            elif subcmd == "load":
                if len(parts) > 2:
                    session_id = parts[2]
                    from app.core.harness.session import (
                        SessionManager, merge_session_history)
                    try:
                        sm = SessionManager(session_id)
                    except ValueError:
                        await app.write_to_chat(
                            f"❌ ID de sesión `{session_id}` no válido.",
                            type="system",
                        )
                        return True
                    messages = sm.load()
                    if messages:
                        app.ctx.messages = merge_session_history(
                            app.ctx.messages, messages)
                        app.session_manager = sm

                        # 🔥 Recargar repair_counts desde los metadatos
                        metadata = sm.load_metadata()
                        repair_counts = metadata.get("repair_counts", {})
                        if repair_counts and getattr(app, "agent_loop", None):
                            app.agent_loop.repair_counts = repair_counts

                        # El historial cargado sustituye al visible: sin esto
                        # la pantalla seguiría mostrando la conversación anterior.
                        try:
                            scroll = app.query_one("#chat-scroll")
                            await scroll.remove_children()
                        except Exception:
                            pass

                        await app.write_to_chat(
                            f"✅ Sesión `{session_id}` cargada ({len(messages)} mensajes, "
                            f"{len(repair_counts)} tools en reparación).",
                            type="system",
                        )
                    else:
                        await app.write_to_chat(
                            f"❌ Sesión `{session_id}` no encontrada.", type="system"
                        )
                else:
                    await app.write_to_chat("Uso: `/session load <id>`", type="system")

            elif subcmd == "delete":
                if len(parts) > 2:
                    session_id = parts[2]
                    from app.core.harness.session import SessionManager
                    if SessionManager.delete_session(session_id):
                        active = getattr(app, "session_manager", None)
                        if getattr(active, "session_id", None) == session_id:
                            # Si la sesión borrada era la activa, seguir
                            # guardando en ella la resucitaría al salir.
                            app.session_manager = SessionManager()
                            await app.write_to_chat(
                                f"✅ Sesión `{session_id}` eliminada. "
                                f"Nueva sesión activa: "
                                f"`{app.session_manager.session_id}`.",
                                type="system",
                            )
                        else:
                            await app.write_to_chat(f"✅ Sesión `{session_id}` eliminada.", type="system")
                    else:
                        await app.write_to_chat(f"❌ Sesión `{session_id}` no encontrada.", type="system")
                else:
                    await app.write_to_chat("Uso: `/session delete <id>`", type="system")

            elif subcmd == "save":
                if getattr(app, "session_manager", None) and app.ctx:
                    # 🔥 Pasamos app.agent_loop
                    file_path = app.session_manager.save(
                        app.ctx, getattr(app, "agent_loop", None))
                    await app.write_to_chat(f"✅ Sesión guardada en `{file_path}`.", type="system")
                else:
                    await app.write_to_chat("❌ No hay sesión activa.", type="system")

            elif subcmd == "new":
                from app.core.harness.session import SessionManager

                # 1. Guardar la sesión actual si existe
                if getattr(app, "session_manager", None) and app.ctx:
                    app.session_manager.save(
                        app.ctx, getattr(app, "agent_loop", None))
                    await app.write_to_chat(
                        "💾 Sesión actual guardada antes de crear la nueva.", type="system"
                    )

                # 2. Crear nueva sesión (nuevo ID y archivo JSON vacío en disco)
                sm = SessionManager.new()
                app.session_manager = sm

                # Limpiar los contadores de reparación del loop para la nueva sesión
                if getattr(app, "agent_loop", None):
                    app.agent_loop.repair_counts = {}

                # 3. Limpiar el contexto preservando el System Prompt
                # (Asumiendo que tu ContextManager guarda el system prompt en messages[0])
                if hasattr(app.ctx, "clear"):
                    # Si tu método clear() ya preserva el system prompt, está perfecto.
                    app.ctx.clear()
                else:
                    # Si no, lo preservamos manualmente:
                    system_prompt = app.ctx.messages[0] if app.ctx.messages and app.ctx.messages[0].get(
                        "role") == "system" else None
                    app.ctx.messages = [system_prompt] if system_prompt else []

                # 4. Limpiar la pantalla del chat (UI)
                if hasattr(app, "query_one"):
                    try:
                        scroll = app.query_one("#chat-scroll")
                        await scroll.remove_children()
                    except Exception:
                        pass  # Por si acaso se llama fuera de la UI

                await app.write_to_chat(
                    f"✅ Nueva sesión creada: `{sm.session_id}`. Contexto limpio.", type="system"
                )
                return True

            else:
                await app.write_to_chat("Uso: `/session [list|load|delete|save] [id]`", type="system")
        else:
            await app.write_to_chat(
                "### 💾 Comandos de Sesión\n\n"
                "- `/session list` → Lista todas las sesiones guardadas\n"
                "- `/session load <id>` → Carga una sesión\n"
                "- `/session delete <id>` → Elimina una sesión\n"
                "- `/session save` → Guarda la sesión actual\n"
                "- `/session new` → Guarda la actual y crea una nueva sesión",
                type="agent"
            )
        return True

    else:
        await app.write_to_chat(f"❌ **Comando desconocido:** `{cmd}`\nUsa `/help` para ver la lista.", type="agent")
        return True
