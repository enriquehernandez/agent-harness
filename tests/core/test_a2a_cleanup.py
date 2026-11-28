"""Los LLMs específicos de un agente A2A se cierran al terminar su ejecución."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.harness.a2a.base import AgentCard
from app.core.harness.a2a.strategies.parallel import ParallelStrategy
from app.core.harness.a2a.strategies.sequential import SequentialStrategy
from app.core.harness.a2a.strategies.supervisor import SupervisorStrategy
from app.core.harness.a2a.strategies.swarm import SwarmStrategy
from app.core.harness.permissions import PermissionGate
from app.core.harness.tool import ToolRegistry
from app.core.llm.base import LLMResponse


@pytest.fixture
def mock_llm():
    llm = MagicMock()
    llm.chat = AsyncMock(return_value=LLMResponse(content="analyst"))
    return llm


def _card(model="modelo-agente"):
    return AgentCard(
        name="analyst",
        description="Analiza código",
        system_prompt="Eres un analista",
        tools=ToolRegistry(),
        model=model,
    )


def _owned_llm():
    llm = MagicMock()
    llm.close = AsyncMock()
    return llm


def _gate():
    return PermissionGate(ask_user=None)


@pytest.mark.asyncio
async def test_parallel_closes_only_the_agent_llm(mock_llm):
    agent_llm = _owned_llm()
    strategy = ParallelStrategy(
        mock_llm, {"analyst": _card()}, permissions=_gate(),
        agents_to_run=["analyst"],
    )

    with patch("app.core.harness.a2a.strategies.parallel.get_llm",
               return_value=agent_llm), \
            patch("app.core.harness.a2a.strategies.parallel.AgentLoop") as MockLoop:
        MockLoop.return_value.run = AsyncMock(
            return_value=MagicMock(final_answer="Hecho"))
        result = await strategy.execute("Tarea")

    assert result.success is True
    agent_llm.close.assert_awaited_once_with()
    mock_llm.close.assert_not_called()


@pytest.mark.asyncio
async def test_sequential_closes_only_the_agent_llm(mock_llm):
    agent_llm = _owned_llm()
    strategy = SequentialStrategy(
        mock_llm, {"analyst": _card()}, permissions=_gate(),
        sequence=["analyst"],
    )

    with patch("app.core.harness.a2a.strategies.sequential.get_llm",
               return_value=agent_llm), \
            patch("app.core.harness.a2a.strategies.sequential.AgentLoop") as MockLoop:
        MockLoop.return_value.run = AsyncMock(
            return_value=MagicMock(final_answer="Hecho"))
        result = await strategy.execute("Tarea")

    assert result.success is True
    agent_llm.close.assert_awaited_once_with()
    mock_llm.close.assert_not_called()


@pytest.mark.asyncio
async def test_supervisor_closes_only_the_agent_llm(mock_llm):
    agent_llm = _owned_llm()
    mock_llm.chat = AsyncMock(return_value=LLMResponse(content="analyst"))
    strategy = SupervisorStrategy(
        mock_llm, {"analyst": _card()}, permissions=_gate())

    with patch("app.core.harness.a2a.strategies.supervisor.get_llm",
               return_value=agent_llm), \
            patch("app.core.harness.a2a.strategies.supervisor.AgentLoop") as MockLoop:
        MockLoop.return_value.run = AsyncMock(
            return_value=MagicMock(final_answer="Hecho"))
        result = await strategy.execute("Tarea")

    assert result.success is True
    agent_llm.close.assert_awaited_once_with()
    mock_llm.close.assert_not_called()


@pytest.mark.asyncio
async def test_swarm_closes_only_the_agent_llm(mock_llm):
    agent_llm = _owned_llm()
    mock_llm.chat = AsyncMock(return_value=LLMResponse(content="Hecho"))
    strategy = SwarmStrategy(
        mock_llm, {"analyst": _card()}, permissions=_gate(),
        start_agent="analyst",
    )

    with patch("app.core.harness.a2a.strategies.swarm.get_llm",
               return_value=agent_llm), \
            patch("app.core.harness.a2a.strategies.swarm.AgentLoop") as MockLoop:
        MockLoop.return_value.run = AsyncMock(
            return_value=MagicMock(final_answer="Hecho"))
        result = await strategy.execute("Tarea")

    assert result.success is True
    agent_llm.close.assert_awaited_once_with()
    mock_llm.close.assert_not_called()
