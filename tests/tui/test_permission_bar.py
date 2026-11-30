"""Tests de la barra interactiva de permisos (P1.10)."""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.tui.app import AgentHarnessApp, FileAwareInput
from app.tui.widgets.permission_bar import PermissionBar


@pytest.fixture(autouse=True)
def mock_session_manager():
    with patch("app.tui.app.SessionManager") as mock_sm:
        instance = MagicMock()
        instance.list_sessions.return_value = []
        mock_sm.return_value = instance
        mock_sm.list_sessions.return_value = []
        yield mock_sm


def _app_context():
    return patch("app.tui.app.MCPClient"), patch("app.tui.app.register_core_tools")


@pytest.mark.asyncio
async def test_permission_bar_is_visible_above_the_input(tmp_path, monkeypatch):
    """La barra debe dibujarse sobre el input, nunca solapada por él."""
    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            holder = {}

            async def ask():
                holder["decision"] = await app.gate.check("bash", {"command": "ls"})

            worker = app.run_worker(ask())
            await pilot.pause()
            bar = app.query_one("#permission-bar", PermissionBar)
            input_container = app.query_one("#input-container")

            assert bar.display is True
            assert bar.region.height > 0
            assert bar.region.y >= 0
            assert bar.region.y + bar.region.height <= input_container.region.y

            app.permission_broker.reply(
                app.permission_broker.list_pending()[0].request_id, "once")
            await worker.wait()


@pytest.mark.asyncio
async def test_permission_bar_lists_pending_and_navigates_with_arrows(tmp_path, monkeypatch):
    """↑/↓ cambia la petición seleccionada sin escribir ningún ID."""
    from app.core.harness.permissions import Decision

    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            decisions = {}

            async def ask(session, command):
                gate = app.gate.child(session_id=session)
                decisions[session] = await gate.check("bash", {"command": command})

            workers = [
                app.run_worker(ask("a2a:analyst", "ls")),
                app.run_worker(ask("a2a:reviewer", "pwd")),
            ]
            await pilot.pause()
            bar = app.query_one("#permission-bar", PermissionBar)
            label = bar.query_one("#permission-bar-text")

            assert bar.display is True
            assert len(bar.requests) == 2
            assert "a2a:analyst" in str(label.content)
            assert "1/2" in str(label.content)
            assert "y: once" in str(label.content)
            assert "a: always" in str(label.content)
            assert "n: reject" in str(label.content)

            await pilot.press("ctrl+p")
            await pilot.pause()
            assert bar.has_focus is True

            await pilot.press("down")
            await pilot.pause()
            assert "a2a:reviewer" in str(label.content)
            assert "2/2" in str(label.content)

            await pilot.press("up")
            await pilot.pause()
            assert "a2a:analyst" in str(label.content)
            assert "1/2" in str(label.content)

            for request in app.permission_broker.list_pending():
                app.permission_broker.reply(request.request_id, "once")
            for worker in workers:
                await worker.wait()

    assert decisions == {
        "a2a:analyst": Decision.ALLOW,
        "a2a:reviewer": Decision.ALLOW,
    }


@pytest.mark.asyncio
async def test_permission_bar_keys_reply_once_and_always_without_typing(tmp_path, monkeypatch):
    """`y` y `a` responden a la selección; la caja de texto no se toca."""
    from app.core.harness.permissions import Decision

    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            decisions = {}

            async def ask(session, command):
                gate = app.gate.child(session_id=session)
                decisions[session] = await gate.check("bash", {"command": command})

            workers = [
                app.run_worker(ask("a2a:analyst", "ls")),
                app.run_worker(ask("a2a:reviewer", "grep *.log")),
            ]
            await pilot.pause()
            bar = app.query_one("#permission-bar", PermissionBar)
            input_box = app.query_one("#input-box", FileAwareInput)
            input_box.value = "borrador"

            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press("y")
            await pilot.pause()
            assert input_box.value == "borrador"
            assert decisions["a2a:analyst"] == Decision.ALLOW
            assert len(bar.requests) == 1
            assert "a2a:reviewer" in str(bar.query_one("#permission-bar-text").content)

            await pilot.press("a")
            await pilot.pause()
            for worker in workers:
                await worker.wait()
            assert bar.display is False
            assert input_box.has_focus is True

    assert decisions["a2a:reviewer"] == Decision.ALLOW
    persisted = json.loads(
        (tmp_path / ".harness" / "permissions.json").read_text(encoding="utf-8"))
    assert persisted["session_allowed"] == ["bash:grep *.log"]


@pytest.mark.asyncio
async def test_permission_bar_once_approves_all_pending_with_same_signature(
        tmp_path, monkeypatch):
    """`y` resuelve las pendientes iguales y no vuelve a preguntar en el turno."""
    from app.core.harness.permissions import Decision

    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            decisions = {}
            sessions = ("a2a:analyst", "a2a:reviewer", "a2a:writer")

            async def ask(session):
                gate = app.gate.child(session_id=session)
                decisions[session] = await gate.check(
                    "bash", {"command": "ls"})

            workers = [app.run_worker(ask(session)) for session in sessions]
            await pilot.pause()
            bar = app.query_one("#permission-bar", PermissionBar)
            assert len(bar.requests) == 3

            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press("y")
            await pilot.pause()
            for worker in workers:
                await worker.wait()

            assert bar.display is False
            assert bar.requests == []
            assert app.permission_broker.turn_allowed == {"bash:ls"}
            assert await app.gate.check("bash", {"command": "ls"}) == Decision.ALLOW
            assert app.permission_broker.list_pending() == []

    assert decisions == {
        "a2a:analyst": Decision.ALLOW,
        "a2a:reviewer": Decision.ALLOW,
        "a2a:writer": Decision.ALLOW,
    }


@pytest.mark.asyncio
async def test_permission_bar_reject_closes_only_the_selected_session(tmp_path, monkeypatch):
    """`n` cierra las peticiones de esa sesión y deja vivas las demás."""
    from app.core.harness.permissions import Decision

    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            decisions = {}

            async def ask(session, command):
                gate = app.gate.child(session_id=session)
                decisions[session + ":" + command] = await gate.check(
                    "bash", {"command": command})

            workers = [
                app.run_worker(ask("a2a:analyst", "ls")),
                app.run_worker(ask("a2a:reviewer", "pwd")),
                app.run_worker(ask("a2a:reviewer", "date")),
            ]
            await pilot.pause()
            bar = app.query_one("#permission-bar", PermissionBar)

            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press("down")
            await pilot.pause()
            await pilot.press("n")
            await pilot.pause()

            assert decisions["a2a:reviewer:pwd"] == Decision.DENY
            assert decisions["a2a:reviewer:date"] == Decision.DENY
            assert len(bar.requests) == 1
            assert "a2a:analyst" in str(bar.query_one("#permission-bar-text").content)

            await pilot.press("y")
            await pilot.pause()
            for worker in workers:
                await worker.wait()

    assert decisions["a2a:analyst:ls"] == Decision.ALLOW


@pytest.mark.asyncio
async def test_permission_bar_shows_diff_and_hides_when_queue_empties(tmp_path, monkeypatch):
    """La barra muestra la primera línea del diff y desaparece al responder."""
    from app.core.harness.permissions import Decision

    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            bar = app.query_one("#permission-bar", PermissionBar)
            assert bar.display is False

            holder = {}

            async def ask():
                holder["decision"] = await app.gate.check("write_file", {
                    "path": str(tmp_path / "nota.txt"), "content": "nuevo\n",
                })

            worker = app.run_worker(ask())
            await pilot.pause()
            text = str(bar.query_one("#permission-bar-text").content)
            assert "diff:" in text
            assert "nota.txt" in text

            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press("y")
            await pilot.pause()
            await worker.wait()

            assert bar.display is False
            assert holder["decision"] == Decision.ALLOW


@pytest.mark.asyncio
async def test_ctrl_p_without_pending_requests_does_not_focus_hidden_bar(tmp_path, monkeypatch):
    """Ctrl+P avisa cuando no hay cola en lugar de enfocar un widget oculto."""
    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            bar = app.query_one("#permission-bar", PermissionBar)

            await pilot.press("ctrl+p")
            await pilot.pause()

            assert bar.has_focus is False
            assert bar.display is False
            assert "No hay peticiones pendientes" in " ".join(
                str(getattr(child, "content", getattr(child, "renderable", "")))
                for child in app.query_one("#chat-scroll").children
            )


@pytest.mark.asyncio
async def test_permission_bar_ignores_unknown_and_empty_queue_keys(tmp_path, monkeypatch):
    """Teclas ajenas y una cola vacía no cambian nada ni consumen el evento."""
    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            bar = app.query_one("#permission-bar", PermissionBar)

            empty_event = MagicMock(key="y")
            await bar.on_key(empty_event)
            empty_event.prevent_default.assert_not_called()

            holder = {}

            async def ask():
                holder["decision"] = await app.gate.check("bash", {"command": "ls"})

            worker = app.run_worker(ask())
            await pilot.pause()
            await pilot.press("ctrl+p")
            await pilot.pause()
            await pilot.press("x")
            await pilot.pause()

            assert len(bar.requests) == 1
            app.permission_broker.reply(bar.requests[0].request_id, "once")
            await worker.wait()


@pytest.mark.asyncio
async def test_permission_bar_refreshes_after_permissions_command(tmp_path, monkeypatch):
    """Una respuesta por `/permissions reply` también actualiza la barra."""
    from app.core.harness.permissions import Decision

    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    patches = _app_context()
    with patches[0], patches[1]:
        async with app.run_test() as pilot:
            await app.initialize_agent()
            holder = {}

            async def ask():
                holder["decision"] = await app.gate.check("bash", {"command": "ls"})

            worker = app.run_worker(ask())
            await pilot.pause()
            bar = app.query_one("#permission-bar", PermissionBar)
            assert bar.display is True

            request = app.permission_broker.list_pending()[0]
            app.process_permission_command(
                f"/permissions reply {request.request_id} once")
            await pilot.pause()
            await worker.wait()

            assert bar.display is False
            assert holder["decision"] == Decision.ALLOW
