import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

import pytest
from app.core.harness.loop import AgentLoop, LoopResult
from app.core.harness.tool import ToolRegistry, FunctionTool, ToolResult
from app.core.harness.permissions import PermissionGate, Decision
from app.core.harness.context import ContextManager
from app.core.llm.base import BaseLLM, LLMResponse
from app.core.harness.events import AgentEvent


class TimedLLM(BaseLLM):
    """LLM que simula una latencia conocida para probar medición de tiempo."""

    def __init__(self, delay_seconds: float = 0.05):
        self.delay_seconds = delay_seconds
        self.call_count = 0

    async def chat(self, messages, tools=None, **kwargs) -> LLMResponse:
        self.call_count += 1
        await asyncio.sleep(self.delay_seconds)
        return LLMResponse(content="Respuesta simulada", usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15})

    async def stream_chat(self, messages, tools=None, **kwargs):
        self.call_count += 1
        await asyncio.sleep(self.delay_seconds)
        yield "Respuesta simulada"
        yield {"type": "usage", "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}

    def count_tokens(self, text: str) -> int:
        return len(text) // 4

    @property
    def supports_tool_calling(self) -> bool:
        return True

    @property
    def max_context_window(self) -> int:
        return 100000


class FailingTool(FunctionTool):
    """Tool que falla siempre para probar medición de latencia en errores."""

    async def run(self, **kwargs) -> ToolResult:
        await asyncio.sleep(0.02)
        return ToolResult(success=False, content="", error="Error simulado")


@pytest.mark.asyncio
async def test_loop_result_includes_llm_latency(fake_llm):
    """LoopResult debe incluir el tiempo de la llamada LLM."""
    timed_llm = TimedLLM(delay_seconds=0.05)
    registry = ToolRegistry()
    gate = PermissionGate()
    gate.policies = {}  # todo permitido para evitar prompts de permiso

    loop = AgentLoop(llm=timed_llm, tools=registry, permissions=gate)

    result = await loop.run("Hola", context=ContextManager())

    assert isinstance(result, LoopResult)
    assert "llm_latency_ms" in result.__dict__ or hasattr(result, "llm_latency_ms")


@pytest.mark.asyncio
async def test_loop_result_tool_latency(fake_llm):
    """LoopResult debe incluir el tiempo de ejecución de herramientas."""
    timed_llm = TimedLLM(delay_seconds=0.01)
    registry = ToolRegistry()

    slow_tool = FailingTool(
        name="slow_tool",
        description="Una tool lenta",
        parameters_schema={"type": "object", "properties": {}, "required": []},
        func=lambda: "resultado",
    )
    registry.register(slow_tool)

    gate = PermissionGate()
    gate.policies = {}  # todo permitido

    loop = AgentLoop(llm=timed_llm, tools=registry, permissions=gate)

    # Forzar que el LLM pida la tool
    timed_llm.call_count = 0

    async def chat_with_tool(messages, tools=None, **kwargs):
        timed_llm.call_count += 1
        if timed_llm.call_count == 1:
            return LLMResponse(
                content="Voy a usar una tool",
                tool_calls=[{"id": "c1", "name": "slow_tool", "arguments": {}}],
            )
        return LLMResponse(content="Hecho")

    timed_llm.chat = chat_with_tool

    result = await loop.run("Usa la tool", context=ContextManager())

    assert isinstance(result, LoopResult)
    assert "tool_latencies_ms" in result.__dict__ or hasattr(result, "tool_latencies_ms")


@pytest.mark.asyncio
async def test_stream_result_includes_llm_latency(fake_llm):
    """El evento result de stream() debe incluir llm_latency_ms."""
    timed_llm = TimedLLM(delay_seconds=0.05)
    registry = ToolRegistry()
    gate = PermissionGate()
    gate.policies = {}

    loop = AgentLoop(llm=timed_llm, tools=registry, permissions=gate)

    events = []
    async for event in loop.stream("Hola", context=ContextManager()):
        events.append(event)

    result_event = [e for e in events if e.type == "result"]
    assert len(result_event) == 1
    assert "llm_latency_ms" in result_event[0].data


@pytest.mark.asyncio
async def test_stream_tool_latency_in_result(fake_llm):
    """El evento result de stream() debe incluir tool_latencies_ms si se usaron tools."""
    timed_llm = TimedLLM(delay_seconds=0.01)
    registry = ToolRegistry()

    slow_tool = FailingTool(
        name="slow_tool",
        description="Tool lenta",
        parameters_schema={"type": "object", "properties": {}, "required": []},
        func=lambda: "resultado",
    )
    registry.register(slow_tool)

    gate = PermissionGate()
    gate.policies = {}

    loop = AgentLoop(llm=timed_llm, tools=registry, permissions=gate)

    call_count = [0]

    async def chat_with_tool(messages, tools=None, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return LLMResponse(
                content="Voy a usar una tool",
                tool_calls=[{"id": "c1", "name": "slow_tool", "arguments": {}}],
            )
        return LLMResponse(content="Hecho")

    timed_llm.chat = chat_with_tool

    events = []
    async for event in loop.stream("Usa la tool", context=ContextManager()):
        events.append(event)

    result_event = [e for e in events if e.type == "result"]
    assert len(result_event) == 1
    assert "tool_latencies_ms" in result_event[0].data
