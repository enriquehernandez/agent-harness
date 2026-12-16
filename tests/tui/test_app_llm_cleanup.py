"""La TUI libera los clientes LLM propios al apagarse o al sustituirlos."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.tui.app import AgentHarnessApp


def _owned_llm():
    llm = MagicMock()
    llm.close = AsyncMock()
    return llm


@pytest.mark.asyncio
async def test_on_unmount_closes_all_owned_llms(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    main_llm = _owned_llm()
    critic_llm = _owned_llm()
    delegate_llm = _owned_llm()
    orchestrator_llm = _owned_llm()
    tools = {
        "delegate_to_reviewer": MagicMock(llm=delegate_llm),
        "delegate_task": MagicMock(llm=orchestrator_llm),
    }
    app.ctx = MagicMock()
    app.agent_loop = MagicMock(llm=main_llm)
    app.critic_tool = MagicMock(llm=critic_llm)
    app.registry = MagicMock()
    app.registry.get.side_effect = tools.get
    app.mcp_clients = []

    with patch.object(app.session_manager, "save"):
        await app.on_unmount()

    for llm in (main_llm, critic_llm, delegate_llm, orchestrator_llm):
        llm.close.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_on_unmount_closes_shared_llm_once(tmp_path, monkeypatch):
    """Un mismo cliente compartido no se cierra dos veces."""
    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    shared = _owned_llm()
    app.ctx = MagicMock()
    app.agent_loop = MagicMock(llm=shared)
    app.critic_tool = MagicMock(llm=shared)
    app.registry = MagicMock()
    app.registry.get.return_value = None
    app.mcp_clients = []

    with patch.object(app.session_manager, "save"):
        await app.on_unmount()

    shared.close.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_on_unmount_tolerates_partial_initialization(tmp_path, monkeypatch):
    """Salir antes de inicializar el agente no debe lanzar excepciones."""
    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    app.ctx = None
    app.agent_loop = None
    app.critic_tool = None
    app.registry = None
    app.mcp_clients = []

    await app.on_unmount()
    assert True  # desmontar sin inicializar no lanza excepción


@pytest.mark.asyncio
async def test_close_llms_tolerates_close_errors(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = AgentHarnessApp()
    bad_llm = MagicMock()
    bad_llm.close = AsyncMock(side_effect=RuntimeError("boom"))
    app.agent_loop = MagicMock(llm=bad_llm)
    app.critic_tool = None
    app.registry = None

    with patch("app.tui.app.close_llm", AsyncMock(side_effect=RuntimeError("boom"))):
        await app._close_llms()  # no debe lanzar

