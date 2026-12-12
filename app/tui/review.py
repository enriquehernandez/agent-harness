"""Revisión independiente del diff de trabajo para el comando `/review`.

El objetivo es que un subagente con contexto limpio revise los cambios sin
heredar la conversación que los originó y sin poder editarlos: solo recibe
tools de lectura y devuelve hallazgos.
"""

import subprocess
from pathlib import Path

from app.core.config import settings
from app.core.harness.compaction import NoneStrategy
from app.core.harness.context import ContextManager
from app.core.harness.loop import AgentLoop
from app.core.harness.permissions import Decision, PermissionGate
from app.core.harness.tool import ToolRegistry
from app.core.llm import close_llm, get_llm
from app.core.llm.base import BaseLLM

REVIEW_PROMPT_PATH = Path(".agents/commands/review.md")
# Subconjunto de lectura de archivos para revisar el diff. No incluye
# `load_skill` ni `memory_recall`: el revisor no debe cargar skills ni memoria.
REVIEW_TOOL_NAMES = (
    "read_file",
    "read_text_file",
    "list_dir",
    "list_directory",
    "read_document",
)
_FORBIDDEN_TOOL_NAMES = ("bash", "write_file", "edit_file")
MAX_DIFF_CHARS = 200_000
MAX_UNTRACKED_BYTES = 200_000
GIT_TIMEOUT_SECONDS = 20


class ReviewError(Exception):
    """Error esperado de `/review`: se muestra en el chat sin traza."""


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        timeout=GIT_TIMEOUT_SECONDS,
        check=False,
    )
    # Decodificamos a mano: un diff puede contener bytes que no sean UTF-8 y
    # `text=True` abortaría con `UnicodeDecodeError`, fuera de los errores que
    # el comando convierte en mensaje de chat.
    stdout = result.stdout.decode("utf-8", errors="replace")
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise ReviewError(stderr or f"git {' '.join(args)} falló")
    return stdout


def _untracked_paths(status: str) -> list[str]:
    """Extrae rutas `??` del `git status --porcelain -z`.

    Con `-z` git no entrecomilla ni escapa rutas (a diferencia del modo con
    `core.quotePath`), así que nombres con espacios, comillas o UTF-8 llegan
    intactos. Las entradas de rename/copy ocupan dos campos: el destino y el
    origen; el origen se descarta para no confundirlo con un archivo nuevo.
    """
    entries = status.split("\0")
    paths: list[str] = []
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if not entry:
            continue
        if entry[0] in ("R", "C"):
            index += 1
            continue
        if entry.startswith("?? "):
            paths.append(entry[3:])
    return paths


def collect_review_diff(root: Path | None = None) -> str:
    """Devuelve el diff de trabajo: índice, worktree y archivos nuevos.

    Git se ejecuta fuera del `PermissionGate` a propósito: es una lectura local
    que inicia el usuario con `/review`, no una tool que pida el LLM. Por eso no
    hay petición ni auditoría de permiso; la escritura sigue sin existir.
    """
    base = Path(root) if root is not None else Path.cwd()

    try:
        inside = _git(base, "rev-parse", "--is-inside-work-tree").strip()
    except ReviewError as exc:
        raise ReviewError(f"No es un repositorio git: {base}") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise ReviewError(f"No se pudo leer el diff: {exc}") from exc

    if inside != "true":
        raise ReviewError(f"No es un repositorio git: {base}")

    try:
        status = _git(
            base, "status", "--porcelain", "-z", "--untracked-files=all")
        staged = _git(base, "diff", "--cached", "--no-color")
        unstaged = _git(base, "diff", "--no-color")
    except ReviewError as exc:
        raise ReviewError(f"No se pudo leer el diff: {exc}") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise ReviewError(f"No se pudo leer el diff: {exc}") from exc

    sections: list[str] = []
    if staged.strip():
        sections.append(
            "### Cambios en el índice (git diff --cached)\n\n"
            + staged.rstrip()
        )
    if unstaged.strip():
        sections.append(
            "### Cambios sin preparar (git diff)\n\n"
            + unstaged.rstrip()
        )

    untracked = _untracked_paths(status)
    resolved_base = base.resolve()
    for relative in untracked:
        path = base / relative
        try:
            if not path.is_file():
                continue
            # Contención en un solo punto: `resolve()` cubre symlinks finales e
            # intermedios; `is_symlink()` descarta además enlaces aunque apunten
            # dentro del repositorio. No separar estas comprobaciones.
            resolved = path.resolve()
            if path.is_symlink() or not resolved.is_relative_to(resolved_base):
                continue
            # Leemos como mucho un byte de más: el tope no debe cargar en
            # memoria un archivo enorme solo para recortarlo después.
            with path.open("rb") as handle:
                raw = handle.read(MAX_UNTRACKED_BYTES + 1)
        except OSError:
            continue
        truncated_file = len(raw) > MAX_UNTRACKED_BYTES
        raw = raw[:MAX_UNTRACKED_BYTES]
        if b"\x00" in raw:
            sections.append(
                f"### Archivo nuevo (binario, omitido): `{relative}`")
            continue
        content = raw.decode("utf-8", errors="replace")
        suffix = "\n\n[ARCHIVO TRUNCADO]" if truncated_file else ""
        sections.append(
            f"### Archivo nuevo: `{relative}`\n\n{content}{suffix}")

    diff = "\n\n".join(sections).strip()
    if not diff:
        return ""
    if len(diff) > MAX_DIFF_CHARS:
        diff = diff[:MAX_DIFF_CHARS] + "\n\n[...diff truncado...]"
    return diff


def load_review_prompt(path: Path | None = None) -> str:
    """Carga las instrucciones versionadas del revisor."""
    prompt_path = Path(path) if path is not None else REVIEW_PROMPT_PATH
    try:
        prompt = prompt_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise ReviewError(
            f"Falta el prompt de revisión en `{prompt_path}`.") from exc
    if not prompt:
        raise ReviewError(
            f"El prompt de revisión está vacío: `{prompt_path}`.")
    return prompt


def build_review_tools(registry) -> ToolRegistry:
    """Registra solo tools de lectura; nunca bash ni escritura."""
    tools = ToolRegistry()
    if registry is None:
        return tools
    for name in REVIEW_TOOL_NAMES:
        if name in registry:
            tools.register(registry.get(name))
    return tools


def _build_review_gate(app) -> PermissionGate:
    parent = getattr(app, "gate", None)
    if parent is not None:
        child = parent.child(allow=REVIEW_TOOL_NAMES, session_id="review")
    else:
        child = PermissionGate(
            policies={name: Decision.ALLOW for name in REVIEW_TOOL_NAMES},
            session_id="review",
        )
    # El gate hijo copia las políticas del padre: aunque el revisor no tenga
    # esas tools registradas, las marcamos DENY para que el gate sea coherente
    # con el propósito de solo lectura y la auditoría no las vea permitidas.
    for name in _FORBIDDEN_TOOL_NAMES:
        child.policies[name] = Decision.DENY
    return child


def _resolve_provider_name(app, state: dict) -> str:
    """Proveedor para pricing: estado explícito, estado de la TUI o settings."""
    provider = (state or {}).get("provider")
    if not provider:
        app_state = getattr(app, "state", None)
        if isinstance(app_state, dict):
            provider = app_state.get("provider")
    return (provider or settings.LLM_PROVIDER).lower()


def _resolve_model_name(app, state: dict) -> str | None:
    """Modelo elegido con `/model`, si lo hay."""
    model = (state or {}).get("model")
    if not model:
        app_state = getattr(app, "state", None)
        if isinstance(app_state, dict):
            model = app_state.get("model")
    return model or None


def _select_review_llm(
    app, state: dict, llm: BaseLLM | None, provider_name: str,
) -> tuple[BaseLLM | None, BaseLLM | None]:
    """Devuelve el LLM de la revisión y, si lo creamos aquí, el que hay que cerrar.

    El `llm` que recibe la TUI se construye con el modelo por defecto del
    proveedor, así que tras `/model` no refleja el modelo elegido. `/review` no
    debe revisar con un modelo distinto del que el usuario cree que usa.
    """
    current = llm or getattr(getattr(app, "agent_loop", None), "llm", None)
    model = _resolve_model_name(app, state)
    if not model or getattr(current, "model_name", None) == model:
        return current, None
    try:
        created = get_llm(provider_name, model=model)
    except Exception as exc:
        raise ReviewError(
            f"No se pudo crear el LLM para el modelo `{model}`: {exc}") from exc
    return created, created


async def run_review(
    *,
    app,
    state: dict,
    llm: BaseLLM | None,
    focus: str = "",
    root: Path | None = None,
    prompt_path: Path | None = None,
) -> str:
    """Ejecuta la revisión en un `AgentLoop` nuevo y devuelve sus hallazgos."""
    diff = collect_review_diff(root)
    if not diff:
        raise ReviewError("No hay cambios que revisar.")

    prompt = load_review_prompt(prompt_path)
    provider_name = _resolve_provider_name(app, state)
    review_llm, created_llm = _select_review_llm(app, state, llm, provider_name)
    if review_llm is None:
        raise ReviewError("No hay un LLM disponible para la revisión.")

    tools = build_review_tools(getattr(app, "registry", None))
    gate = _build_review_gate(app)

    task = (
        "Revisa los cambios de trabajo que se incluyen al final. "
        "No edites archivos ni ejecutes comandos: solo informa de hallazgos."
    )
    if focus:
        task += f"\n\nFoco solicitado: {focus}"
    task += f"\n\n--- DIFF ---\n{diff}"

    # El diff es un único mensaje de usuario: compactarlo antes de la primera
    # llamada lo sustituiría por un resumen y el revisor perdería los cambios.
    context = ContextManager(system_prompt=prompt, strategy=NoneStrategy())
    loop = AgentLoop(
        llm=review_llm,
        tools=tools,
        permissions=gate,
        max_iterations=6,
        provider_name=provider_name,
    )
    try:
        result = await loop.run(task, context=context)
    finally:
        if created_llm is not None:
            await close_llm(created_llm)
    return result.final_answer
