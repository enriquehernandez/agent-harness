import os
import subprocess
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, call

import pytest

from app.core.harness.loop import LoopResult
from app.core.harness.permissions import Decision
from app.core.harness.tool import FunctionTool, ToolRegistry
from app.tui import review
from app.tui.review import (
    ReviewError,
    collect_review_diff,
    load_review_prompt,
    run_review,
)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@e",
             "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@e"},
    )


def _init_repo(repo: Path) -> None:
    _git(repo, "init", "-q")
    _git(repo, "commit", "--allow-empty", "-qm", "init")


def test_collect_review_diff_includes_staged_unstaged_and_untracked(tmp_path):
    _init_repo(tmp_path)
    tracked = tmp_path / "tracked.txt"
    tracked.write_text("uno\n")
    _git(tmp_path, "add", "tracked.txt")
    _git(tmp_path, "commit", "-qm", "tracked")

    tracked.write_text("dos\n")
    (tmp_path / "staged.txt").write_text("staged\n")
    _git(tmp_path, "add", "staged.txt")
    (tmp_path / "nuevo.txt").write_text("contenido nuevo\n")

    diff = collect_review_diff(tmp_path)

    assert "### Cambios en el índice" in diff
    assert "staged.txt" in diff
    assert "### Cambios sin preparar" in diff
    assert "tracked.txt" in diff and "dos" in diff
    assert "### Archivo nuevo: `nuevo.txt`" in diff
    assert "contenido nuevo" in diff


def test_collect_review_diff_returns_empty_without_changes(tmp_path):
    _init_repo(tmp_path)

    assert collect_review_diff(tmp_path) == ""


def test_collect_review_diff_rejects_non_git_directory(tmp_path):
    with pytest.raises(ReviewError, match="repositorio git"):
        collect_review_diff(tmp_path)


def test_collect_review_diff_rejects_false_work_tree(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "_git", lambda *args, **kwargs: "false\n")

    with pytest.raises(ReviewError, match="repositorio git"):
        collect_review_diff(tmp_path)


def test_collect_review_diff_wraps_git_failures(tmp_path, monkeypatch):
    def fake_git(*args, **kwargs):
        if args[1] == "rev-parse":
            return "true\n"
        raise ReviewError("boom")

    monkeypatch.setattr(review, "_git", fake_git)

    with pytest.raises(ReviewError, match="No se pudo leer el diff: boom"):
        collect_review_diff(tmp_path)


def test_collect_review_diff_wraps_git_unavailable_after_rev_parse(
        tmp_path, monkeypatch):
    def fake_git(*args, **kwargs):
        if args[1] == "rev-parse":
            return "true\n"
        raise OSError("sin git")

    monkeypatch.setattr(review, "_git", fake_git)

    with pytest.raises(ReviewError, match="No se pudo leer el diff: sin git"):
        collect_review_diff(tmp_path)


def test_collect_review_diff_includes_files_inside_new_directories(tmp_path):
    """`git status` colapsa carpetas nuevas; hay que pedir todos los archivos."""
    _init_repo(tmp_path)
    (tmp_path / "carpeta").mkdir()
    (tmp_path / "carpeta" / "dentro.txt").write_text("contenido")

    diff = collect_review_diff(tmp_path)

    assert "### Archivo nuevo: `carpeta/dentro.txt`" in diff
    assert "contenido" in diff


def test_collect_review_diff_skips_unreadable_untracked(tmp_path, monkeypatch):
    _init_repo(tmp_path)
    (tmp_path / "ilegible.txt").write_text("x")

    def boom(self, *args, **kwargs):
        raise OSError("permiso denegado")

    monkeypatch.setattr(Path, "open", boom)

    assert collect_review_diff(tmp_path) == ""


def test_collect_review_diff_caps_untracked_read(tmp_path, monkeypatch):
    """El tope debe limitar la lectura, no solo recortar lo ya cargado."""
    _init_repo(tmp_path)
    (tmp_path / "grande.txt").write_text("x" * 500)
    reads: list[int] = []
    real_open = Path.open

    class SpyHandle:
        def __init__(self, handle):
            self._handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self._handle.close()

        def read(self, size=-1):
            reads.append(size)
            return self._handle.read(size)

    def spy_open(self, *args, **kwargs):
        return SpyHandle(real_open(self, *args, **kwargs))

    monkeypatch.setattr(review, "MAX_UNTRACKED_BYTES", 10)
    monkeypatch.setattr(Path, "open", spy_open)

    diff = collect_review_diff(tmp_path)

    assert reads == [11]
    assert "[ARCHIVO TRUNCADO]" in diff


def test_collect_review_diff_keeps_paths_with_spaces_and_quotes(tmp_path):
    """`git status -z` evita el entrecomillado de `core.quotePath`."""
    _init_repo(tmp_path)
    name = 'con espacio y "comillas".txt'
    (tmp_path / name).write_text("contenido")

    diff = collect_review_diff(tmp_path)

    assert f"### Archivo nuevo: `{name}`" in diff
    assert "contenido" in diff


def test_untracked_paths_skips_rename_origin():
    status = 'R  nuevo.txt\0viejo.txt\0?? real.txt\0 M modificado.txt\0'

    assert review._untracked_paths(status) == ["real.txt"]


def test_git_decodes_non_utf8_output(monkeypatch):
    completed = subprocess.CompletedProcess(
        args=["git"], returncode=0, stdout=b"\xff\xfe", stderr=b"")
    monkeypatch.setattr(review.subprocess, "run", lambda *a, **k: completed)

    assert review._git(Path("."), "diff") == "\ufffd\ufffd"


def test_git_reports_stderr_and_falls_back_without_it(monkeypatch):
    failed = subprocess.CompletedProcess(
        args=["git"], returncode=1, stdout=b"", stderr=b"fallo raro")
    monkeypatch.setattr(review.subprocess, "run", lambda *a, **k: failed)

    with pytest.raises(ReviewError, match="fallo raro"):
        review._git(Path("."), "status")

    failed.stderr = b""
    with pytest.raises(ReviewError, match="git status falló"):
        review._git(Path("."), "status")


def test_collect_review_diff_skips_untracked_symlink_outside_repo(
        tmp_path, tmp_path_factory):
    _init_repo(tmp_path)
    outside = tmp_path_factory.mktemp("outside") / "secreto.txt"
    outside.write_text("no debe salir")
    (tmp_path / "enlace.txt").symlink_to(outside)

    diff = collect_review_diff(tmp_path)

    assert diff == ""
    assert "no debe salir" not in diff


def test_collect_review_diff_skips_untracked_symlink_to_directory(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "dir").mkdir()
    (tmp_path / "enlace").symlink_to(tmp_path / "dir", target_is_directory=True)

    assert collect_review_diff(tmp_path) == ""


def test_collect_review_diff_confines_paths_even_if_not_flagged_symlink(
        tmp_path, tmp_path_factory, monkeypatch):
    """Defensa en profundidad: la contención no depende solo de `is_symlink`."""
    _init_repo(tmp_path)
    outside = tmp_path_factory.mktemp("outside2") / "secreto.txt"
    outside.write_text("no debe salir")
    (tmp_path / "enlace.txt").symlink_to(outside)
    monkeypatch.setattr(review.Path, "is_symlink", lambda self: False)

    diff = collect_review_diff(tmp_path)

    assert diff == ""
    assert "no debe salir" not in diff


def test_resolve_provider_name_prefers_state_then_app_then_settings(monkeypatch):
    monkeypatch.setattr(review.settings, "LLM_PROVIDER", "OPENROUTER")

    assert review._resolve_provider_name(
        MagicMock(), {"provider": "GROQ"}) == "groq"
    assert review._resolve_provider_name(
        MagicMock(state={"provider": "OPENAI"}), {}) == "openai"
    assert review._resolve_provider_name(MagicMock(state={}), {}) == "openrouter"


def test_build_review_gate_uses_parent_child(tmp_path):
    from app.core.harness.permissions import PermissionGate

    parent = PermissionGate(persist_file=tmp_path / "perms.json")
    app = MagicMock()
    app.gate = parent

    child = review._build_review_gate(app)

    assert child is not parent
    assert child.session_id == "review"
    assert child.policies["read_file"] == Decision.ALLOW
    for forbidden in ("bash", "write_file", "edit_file"):
        assert child.policies[forbidden] == Decision.DENY


def test_collect_review_diff_reports_git_unavailable(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise OSError("git no está")

    monkeypatch.setattr(review.subprocess, "run", boom)

    with pytest.raises(ReviewError, match="No se pudo leer el diff"):
        collect_review_diff(tmp_path)


def test_collect_review_diff_skips_binary_untracked(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "imagen.bin").write_bytes(b"\x00\x01\x02")

    diff = collect_review_diff(tmp_path)

    assert "binario, omitido" in diff
    assert "imagen.bin" in diff
    assert "\x00" not in diff


def test_collect_review_diff_detects_null_past_initial_window(tmp_path):
    """No basta con mirar los primeros 8000 bytes para detectar binarios."""
    _init_repo(tmp_path)
    (tmp_path / "tarde.bin").write_bytes(b"a" * 9000 + b"\x00")

    diff = collect_review_diff(tmp_path)

    assert "binario, omitido" in diff
    assert "tarde.bin" in diff


def test_collect_review_diff_truncates_large_diff(tmp_path, monkeypatch):
    _init_repo(tmp_path)
    (tmp_path / "grande.txt").write_text("x" * 500)
    monkeypatch.setattr(review, "MAX_DIFF_CHARS", 80)

    diff = collect_review_diff(tmp_path)

    assert diff.startswith("### Archivo nuevo")
    assert diff.endswith("[...diff truncado...]")


def test_collect_review_diff_marks_truncated_untracked_file(tmp_path, monkeypatch):
    _init_repo(tmp_path)
    (tmp_path / "largo.txt").write_text("contenido largo")
    monkeypatch.setattr(review, "MAX_UNTRACKED_BYTES", 5)

    diff = collect_review_diff(tmp_path)

    assert "### Archivo nuevo: `largo.txt`" in diff
    assert "[ARCHIVO TRUNCADO]" in diff


def test_load_review_prompt_reads_file(tmp_path):
    prompt = tmp_path / "review.md"
    prompt.write_text("  Revisa con severidad.\n")

    assert load_review_prompt(prompt) == "Revisa con severidad."


def test_load_review_prompt_reports_missing_file(tmp_path):
    with pytest.raises(ReviewError, match="Falta el prompt"):
        load_review_prompt(tmp_path / "no-existe.md")


def test_load_review_prompt_rejects_empty_file(tmp_path):
    prompt = tmp_path / "review.md"
    prompt.write_text("   \n")

    with pytest.raises(ReviewError, match="vacío"):
        load_review_prompt(prompt)


def _tool(name: str) -> FunctionTool:
    return FunctionTool(
        name=name,
        description=name,
        parameters_schema={"type": "object", "properties": {}},
        func=lambda **kwargs: "",
    )


@pytest.mark.asyncio
async def test_run_review_uses_clean_context_and_read_only_tools(tmp_path, monkeypatch):
    _init_repo(tmp_path)
    (tmp_path / "a.txt").write_text("hola\n")
    prompt = tmp_path / "review.md"
    prompt.write_text("PROMPT DE REVISIÓN")

    registry = ToolRegistry()
    for name in ("read_file", "write_file", "edit_file", "bash", "read_document"):
        registry.register(_tool(name))

    app = MagicMock()
    app.registry = registry
    app.gate = None
    app.agent_loop = None

    fake_loop = MagicMock()
    fake_loop.run = AsyncMock(return_value=LoopResult(final_answer="SIN HALLAZGOS"))
    monkeypatch.setattr(review, "AgentLoop", MagicMock(return_value=fake_loop))

    llm = MagicMock()
    result = await run_review(
        app=app, state={"provider": "test"}, llm=llm, focus="seguridad",
        root=tmp_path, prompt_path=prompt,
    )

    assert result == "SIN HALLAZGOS"
    kwargs = review.AgentLoop.call_args.kwargs
    assert kwargs["llm"] is llm
    assert kwargs["tools"].names() == ["read_file", "read_document"]
    assert kwargs["permissions"].policies["read_file"] == Decision.ALLOW

    ctx = fake_loop.run.call_args.kwargs["context"]
    # El subagente arranca solo con su system prompt; el mensaje de usuario lo
    # añade `AgentLoop.run`, que aquí está parcheado.
    assert [message["role"] for message in ctx.messages] == ["system"]
    assert ctx.messages[0]["content"] == "PROMPT DE REVISIÓN"
    # Sin compactación: resumir el diff antes de la primera llamada lo perdería.
    assert isinstance(ctx.strategy, review.NoneStrategy)

    task = fake_loop.run.call_args.args[0]
    assert "seguridad" in task
    assert "a.txt" in task and "hola" in task


@pytest.mark.asyncio
async def test_run_review_never_registers_writing_or_shell_tools(tmp_path, monkeypatch):
    """El revisor no puede editar ni ejecutar comandos, aunque el padre los tenga."""
    from app.core.harness.permissions import PermissionGate

    _init_repo(tmp_path)
    (tmp_path / "a.txt").write_text("hola\n")
    prompt = tmp_path / "review.md"
    prompt.write_text("PROMPT")

    registry = ToolRegistry()
    for name in ("read_file", "write_file", "edit_file", "bash"):
        registry.register(_tool(name))

    app = MagicMock()
    app.registry = registry
    app.gate = PermissionGate(persist_file=tmp_path / "perms.json")
    app.agent_loop = None

    fake_loop = MagicMock()
    fake_loop.run = AsyncMock(return_value=LoopResult(final_answer="ok"))
    monkeypatch.setattr(review, "AgentLoop", MagicMock(return_value=fake_loop))

    await run_review(app=app, state={}, llm=MagicMock(), root=tmp_path,
                     prompt_path=prompt)

    kwargs = review.AgentLoop.call_args.kwargs
    registered = set(kwargs["tools"].names())
    assert registered == {"read_file"}
    assert not registered & {"bash", "write_file", "edit_file"}

    policies = kwargs["permissions"].policies
    for forbidden in ("bash", "write_file", "edit_file"):
        assert policies[forbidden] != Decision.ALLOW


@pytest.mark.asyncio
async def test_run_review_works_without_registry(tmp_path, monkeypatch):
    _init_repo(tmp_path)
    (tmp_path / "a.txt").write_text("hola\n")
    prompt = tmp_path / "review.md"
    prompt.write_text("PROMPT")

    app = MagicMock()
    app.registry = None
    app.gate = None
    app.agent_loop = None

    fake_loop = MagicMock()
    fake_loop.run = AsyncMock(return_value=LoopResult(final_answer="ok"))
    monkeypatch.setattr(review, "AgentLoop", MagicMock(return_value=fake_loop))

    await run_review(app=app, state={}, llm=MagicMock(), root=tmp_path,
                     prompt_path=prompt)

    assert review.AgentLoop.call_args.kwargs["tools"].names() == []


@pytest.mark.asyncio
async def test_run_review_rejects_empty_diff(tmp_path):
    _init_repo(tmp_path)

    with pytest.raises(ReviewError, match="No hay cambios"):
        await run_review(app=MagicMock(), state={}, llm=MagicMock(), root=tmp_path)


@pytest.mark.asyncio
async def test_run_review_requires_llm(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "a.txt").write_text("hola\n")
    prompt = tmp_path / "review.md"
    prompt.write_text("PROMPT")

    app = MagicMock()
    app.registry = ToolRegistry()
    app.gate = None
    app.agent_loop = None

    with pytest.raises(ReviewError, match="LLM"):
        await run_review(app=app, state={}, llm=None, root=tmp_path,
                         prompt_path=prompt)


def test_resolve_model_name_prefers_state_then_app():
    assert review._resolve_model_name(MagicMock(), {"model": "a"}) == "a"
    assert review._resolve_model_name(
        MagicMock(state={"model": "b"}), {}) == "b"
    assert review._resolve_model_name(MagicMock(state={}), {}) is None


def _prepare_review(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "a.txt").write_text("hola\n")
    prompt = tmp_path / "review.md"
    prompt.write_text("PROMPT")
    app = MagicMock()
    app.registry = ToolRegistry()
    app.gate = None
    app.agent_loop = None
    return app, prompt


@pytest.mark.asyncio
async def test_run_review_uses_state_model_and_closes_created_client(
        tmp_path, monkeypatch):
    """Tras `/model`, la revisión debe usar el modelo elegido, no el default."""
    app, prompt = _prepare_review(tmp_path)
    default_llm = MagicMock()
    default_llm.model_name = "por-defecto"
    created = MagicMock()
    created.model_name = "elegido"
    created.close = AsyncMock()
    monkeypatch.setattr(review, "get_llm", MagicMock(return_value=created))

    fake_loop = MagicMock()
    fake_loop.run = AsyncMock(return_value=LoopResult(final_answer="ok"))
    monkeypatch.setattr(review, "AgentLoop", MagicMock(return_value=fake_loop))

    await run_review(
        app=app, state={"provider": "fake", "model": "elegido"},
        llm=default_llm, root=tmp_path, prompt_path=prompt)

    review.get_llm.assert_called_once_with("fake", model="elegido")
    assert review.AgentLoop.call_args.kwargs["llm"] is created
    created.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_run_review_reuses_llm_when_model_matches(tmp_path, monkeypatch):
    app, prompt = _prepare_review(tmp_path)
    llm = MagicMock()
    llm.model_name = "elegido"
    monkeypatch.setattr(review, "get_llm", MagicMock())

    fake_loop = MagicMock()
    fake_loop.run = AsyncMock(return_value=LoopResult(final_answer="ok"))
    monkeypatch.setattr(review, "AgentLoop", MagicMock(return_value=fake_loop))

    await run_review(
        app=app, state={"provider": "fake", "model": "elegido"},
        llm=llm, root=tmp_path, prompt_path=prompt)

    review.get_llm.assert_not_called()
    assert review.AgentLoop.call_args.kwargs["llm"] is llm


@pytest.mark.asyncio
async def test_run_review_reports_model_client_error(tmp_path, monkeypatch):
    app, prompt = _prepare_review(tmp_path)
    monkeypatch.setattr(review, "get_llm", MagicMock(
        side_effect=ValueError("proveedor roto")))

    with pytest.raises(ReviewError, match="proveedor roto"):
        await run_review(
            app=app, state={"provider": "fake", "model": "elegido"},
            llm=MagicMock(), root=tmp_path, prompt_path=prompt)


@pytest.mark.asyncio
async def test_run_review_closes_created_client_when_loop_fails(
        tmp_path, monkeypatch):
    app, prompt = _prepare_review(tmp_path)
    created = MagicMock()
    created.close = AsyncMock()
    monkeypatch.setattr(review, "get_llm", MagicMock(return_value=created))

    fake_loop = MagicMock()
    fake_loop.run = AsyncMock(side_effect=RuntimeError("boom"))
    monkeypatch.setattr(review, "AgentLoop", MagicMock(return_value=fake_loop))

    with pytest.raises(RuntimeError, match="boom"):
        await run_review(
            app=app, state={"provider": "fake", "model": "elegido"},
            llm=MagicMock(), root=tmp_path, prompt_path=prompt)

    created.close.assert_awaited_once()
