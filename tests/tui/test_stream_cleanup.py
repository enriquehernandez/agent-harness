"""El TUI debe cerrar el generador de stream en todas las rutas de salida."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.harness.events import AgentEvent
from app.tui.app import AgentHarnessApp


@pytest.fixture(autouse=True)
def mock_session_manager():
    with patch("app.tui.app.SessionManager") as mock_sm:
        instance = MagicMock()
        instance.list_sessions.return_value = []
        mock_sm.return_value = instance
        mock_sm.list_sessions.return_value = []
        yield mock_sm


class TrackedStream:
    """Generador con cierre observable; delega la iteración al generador real."""

    def __init__(self, events, error=None, delay=0.0, aclose_error=None):
        self.events = list(events)
        self.error = error
        self.delay = delay
        self.aclose_error = aclose_error
        self.closed = 0
        self.finalized = 0

    async def _generate(self):
        try:
            for event in self.events:
                if self.delay:
                    await asyncio.sleep(self.delay)
                yield event
            if self.error is not None:
                raise self.error
        finally:
            self.finalized += 1

    def __aiter__(self):
        self._iterator = self._generate()
        return self._iterator.__aiter__()

    async def __anext__(self):
        return await self._iterator.__anext__()

    async def aclose(self):
        self.closed += 1
        if self.aclose_error is not None:
            raise self.aclose_error
        await self._iterator.aclose()


def _result_event():
    return AgentEvent(type="result", data={
        "final_answer": "ok",
        "steps": 1,
        "tools_used": [],
        "usage_total": {"total_tokens": 1},
        "cost_usd": 0.0,
    })


async def _run_stream(stream, timeout=None):
    app = AgentHarnessApp()
    with patch.object(app, "initialize_agent", new_callable=AsyncMock):
        async with app.run_test() as pilot:
            if timeout is None:
                await app.stream_to_chat(stream)
            else:
                with patch("app.tui.app.settings.LLM_STREAM_TIMEOUT", timeout):
                    await app.stream_to_chat(stream)
            await pilot.pause()
    return stream


@pytest.mark.asyncio
async def test_stream_to_chat_closes_generator_on_result():
    """El `break` del evento `result` no debe abandonar el generador abierto."""
    stream = TrackedStream([_result_event()])

    await _run_stream(stream)

    assert stream.closed == 1
    assert stream.finalized == 1


@pytest.mark.asyncio
async def test_stream_to_chat_closes_generator_on_error_event():
    """El `break` del evento `error` también cierra el generador."""
    stream = TrackedStream([
        AgentEvent(type="error", data={"message": "falló"}),
    ])

    await _run_stream(stream)

    assert stream.closed == 1
    assert stream.finalized == 1


@pytest.mark.asyncio
async def test_stream_to_chat_closes_generator_when_it_ends_without_result():
    """Agotar el stream sin evento `result` también debe cerrarlo."""
    stream = TrackedStream([
        AgentEvent(type="text_chunk", data={"text": "hola"}),
    ])

    await _run_stream(stream)

    assert stream.closed == 1
    assert stream.finalized == 1


@pytest.mark.asyncio
async def test_stream_to_chat_closes_generator_on_timeout():
    """Un timeout debe cerrar el generador para ejecutar su `finally`."""
    stream = TrackedStream([
        AgentEvent(type="text_chunk", data={"text": "hola"}),
    ], delay=0.5)

    await _run_stream(stream, timeout=0.05)

    assert stream.closed == 1
    assert stream.finalized == 1


@pytest.mark.asyncio
async def test_stream_to_chat_closes_generator_on_exception():
    """Una excepción del LLM no debe dejar el generador sin cerrar."""
    stream = TrackedStream([], error=ValueError("fallo del LLM"))

    await _run_stream(stream)

    assert stream.closed == 1
    assert stream.finalized == 1


@pytest.mark.asyncio
async def test_stream_to_chat_logs_and_survives_aclose_error():
    """Si el cierre falla, se registra y no rompe la respuesta ya mostrada."""
    stream = TrackedStream(
        [_result_event()], aclose_error=RuntimeError("cierre roto"))
    app = AgentHarnessApp()
    with patch.object(app, "initialize_agent", new_callable=AsyncMock), \
            patch("app.tui.app.logger.warning") as warn:
        async with app.run_test():
            await app.stream_to_chat(stream)

    assert stream.closed == 1
    assert any("No se pudo cerrar el stream" in str(call)
               for call in warn.call_args_list)


@pytest.mark.asyncio
async def test_stream_to_chat_runs_agent_loop_finally_after_result():
    """El `break` del TUI ejecuta el `finally` real de `AgentLoop.stream()`."""
    from app.core.harness.context import ContextManager
    from app.core.harness.loop import AgentLoop
    from app.core.harness.tool import ToolRegistry
    from app.core.llm.base import LLMResponse
    from app.core.llm.providers.fake import FakeLLM

    app = AgentHarnessApp()
    original_finish = AgentLoop._finish_hook_context
    with patch.object(app, "initialize_agent", new_callable=AsyncMock), \
            patch("app.core.harness.loop.emit_hook", new_callable=AsyncMock), \
            patch.object(AgentLoop, "_finish_hook_context",
                         wraps=original_finish) as finish:
        async with app.run_test():
            loop = AgentLoop(
                llm=FakeLLM(responses=[LLMResponse(content="hola")]),
                tools=ToolRegistry(),
                provider_name="fake",
                critic_tool=None,
            )
            app.agent_loop = loop
            stream = loop.stream(
                "hola", context=ContextManager(), timeout_seconds=5)

            await app.stream_to_chat(stream)

            finish.assert_called_once()
