import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.llm.circuit_breaker import CircuitBreaker
from app.core.llm.base import LLMResponse


class CircuitBreakerOpenError(Exception):
    """El circuit breaker está abierto y rechaza la ejecución."""
    pass


class FailingLLM:
    """LLM simulado que falla las primeras N llamadas."""

    def __init__(self, fail_count: int):
        self.fail_count = fail_count
        self.call_count = 0

    async def chat(self, messages, tools=None, **kwargs) -> LLMResponse:
        self.call_count += 1
        if self.call_count <= self.fail_count:
            raise Exception("Provider down")
        return LLMResponse(content="ok")


def test_circuit_breaker_starts_closed():
    """Un circuit breaker nuevo empieza en estado cerrado."""
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10.0)
    assert cb.state == "closed"
    assert cb.can_execute() is True


def test_circuit_breaker_opens_after_threshold_failures():
    """Tras N fallos, el circuit breaker se abre y rechaza ejecuciones."""
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10.0)
    for _ in range(3):
        cb.record_failure()
    assert cb.state == "open"
    assert cb.can_execute() is False


def test_circuit_breaker_allows_one_call_below_threshold():
    """Menos de N fallos no abre el circuit breaker."""
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10.0)
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "closed"
    assert cb.can_execute() is True


def test_circuit_breaker_resets_on_success():
    """Un éxito después de fallos reinicia el contador."""
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10.0)
    cb.record_failure()
    cb.record_failure()
    cb.record_success()
    assert cb.state == "closed"
    assert cb.failure_count == 0


def test_circuit_breaker_half_open_after_recovery_timeout():
    """Tras el timeout de recuperación, pasa a medio abierto y permite una llamada."""
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.1)
    cb.record_failure()
    assert cb.state == "open"
    assert cb.can_execute() is False

    time.sleep(0.15)
    assert cb.can_execute() is True
    assert cb.state == "half_open"


def test_circuit_breaker_half_open_failure_reopens():
    """Una llamada fallida en medio abierto vuelve a abrir el circuit breaker."""
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.1)
    cb.record_failure()
    time.sleep(0.15)
    cb.can_execute()  # pasa a half_open
    cb.record_failure()
    assert cb.state == "open"


@pytest.mark.asyncio
async def test_circuit_breaker_blocks_llm_calls_when_open():
    """El circuit breaker integrado con un LLM rechaza llamadas cuando está abierto."""
    llm = FailingLLM(fail_count=5)
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)

    # Las primeras 3 llamadas fallan y abren el circuit breaker
    for i in range(3):
        try:
            await llm.chat([{"role": "user", "content": "hola"}])
        except Exception:
            cb.record_failure()

    assert cb.state == "open"

    # La 4ª llamada no debe llegarse al LLM porque el circuit breaker está abierto
    assert cb.can_execute() is False
    assert llm.call_count == 3  # no se incrementó más


@pytest.mark.asyncio
async def test_circuit_breaker_allows_calls_when_closed():
    """Cuando el circuit breaker está cerrado, las llamadas al LLM funcionan normalmente."""
    llm = FailingLLM(fail_count=0)
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10.0)

    assert cb.can_execute() is True
    response = await llm.chat([{"role": "user", "content": "hola"}])
    assert response.content == "ok"
    cb.record_success()
    assert cb.state == "closed"


def test_circuit_breaker_rejects_invalid_failure_threshold():
    """failure_threshold debe ser >= 1."""
    with pytest.raises(ValueError, match="failure_threshold debe ser >= 1"):
        CircuitBreaker(failure_threshold=0, recovery_timeout=10.0)

    with pytest.raises(ValueError, match="failure_threshold debe ser >= 1"):
        CircuitBreaker(failure_threshold=-1, recovery_timeout=10.0)


def test_circuit_breaker_rejects_invalid_recovery_timeout():
    """recovery_timeout debe ser >= 0."""
    with pytest.raises(ValueError, match="recovery_timeout debe ser >= 0"):
        CircuitBreaker(failure_threshold=3, recovery_timeout=-1.0)


def test_circuit_breaker_half_open_allows_execution():
    """En medio abierto, can_execute() permite una llamada de prueba."""
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=60.0)
    cb.state = "half_open"  # forzar estado directamente
    assert cb.can_execute() is True


def test_circuit_breaker_registry_reset():
    """El registro puede eliminar el circuit breaker de un proveedor."""
    from app.core.llm.circuit_breaker import circuit_breaker_registry

    cb = circuit_breaker_registry.get_or_create("test_provider")
    cb.record_failure()
    assert "test_provider" in circuit_breaker_registry._breakers

    circuit_breaker_registry.reset("test_provider")
    assert "test_provider" not in circuit_breaker_registry._breakers


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_stream_create_failure_records_failure(
    mock_async_openai,
):
    """stream_chat() registra fallo si create() lanza excepción."""
    from app.core.llm.providers.openai_provider import OpenAICompatibleProvider

    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=60.0)
    mock_async_openai.return_value.chat.completions.create = AsyncMock(
        side_effect=Exception("Connection error")
    )

    provider = OpenAICompatibleProvider(
        api_key="fake_key", model="test_model", circuit_breaker=cb
    )

    with pytest.raises(Exception, match="Connection error"):
        async for _ in provider.stream_chat([{"role": "user", "content": "hola"}]):
            pass

    assert cb.state == "open"
    assert cb.failure_count == 1


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_stream_iteration_failure_records_failure(
    mock_async_openai,
):
    """stream_chat() registra fallo si la iteración del stream lanza excepción."""
    from app.core.llm.providers.openai_provider import OpenAICompatibleProvider

    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=60.0)

    async def failing_stream():
        chunk = MagicMock()
        chunk.choices = [MagicMock()]
        chunk.choices[0].delta.content = "partial"
        chunk.choices[0].delta.tool_calls = None
        chunk.usage = None
        yield chunk
        raise Exception("Stream cut off")

    mock_async_openai.return_value.chat.completions.create = AsyncMock(
        return_value=failing_stream()
    )

    provider = OpenAICompatibleProvider(
        api_key="fake_key", model="test_model", circuit_breaker=cb
    )

    chunks = []
    with pytest.raises(Exception, match="Stream cut off"):
        async for c in provider.stream_chat([{"role": "user", "content": "hola"}]):
            chunks.append(c)

    assert cb.state == "open"
    assert cb.failure_count == 1
    assert any(isinstance(c, str) and c == "partial" for c in chunks)


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_chat_circuit_breaker_open(mock_async_openai):
    """chat() lanza excepción sin llamar al proveedor cuando el circuit breaker está abierto."""
    from app.core.llm.providers.openai_provider import OpenAICompatibleProvider

    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=60.0)
    cb.record_failure()  # abre el circuit breaker

    provider = OpenAICompatibleProvider(
        api_key="fake_key", model="test_model", circuit_breaker=cb
    )

    with pytest.raises(Exception, match="Circuit breaker abierto"):
        await provider.chat([{"role": "user", "content": "hola"}])

    # El mock nunca debió llamarse
    mock_async_openai.return_value.chat.completions.create.assert_not_called()


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_stream_chat_circuit_breaker_open(mock_async_openai):
    """stream_chat() lanza excepción sin llamar al proveedor cuando el circuit breaker está abierto."""
    from app.core.llm.providers.openai_provider import OpenAICompatibleProvider

    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=60.0)
    cb.record_failure()  # abre el circuit breaker

    provider = OpenAICompatibleProvider(
        api_key="fake_key", model="test_model", circuit_breaker=cb
    )

    with pytest.raises(Exception, match="Circuit breaker abierto"):
        async for _ in provider.stream_chat([{"role": "user", "content": "hola"}]):
            pass

    # El mock nunca debió llamarse
    mock_async_openai.return_value.chat.completions.create.assert_not_called()


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_chat_records_success(mock_async_openai):
    """chat() exitoso registra éxito en el circuit breaker."""
    from app.core.llm.providers.openai_provider import OpenAICompatibleProvider

    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)

    mock_message = MagicMock()
    mock_message.content = "ok"
    mock_message.tool_calls = None
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_usage = MagicMock()
    mock_usage.prompt_tokens = 10
    mock_usage.completion_tokens = 5
    mock_usage.total_tokens = 15
    mock_usage.prompt_tokens_details.cached_tokens = 0
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_response.usage = mock_usage
    mock_async_openai.return_value.chat.completions.create = AsyncMock(
        return_value=mock_response
    )

    provider = OpenAICompatibleProvider(
        api_key="fake_key", model="test_model", circuit_breaker=cb
    )
    result = await provider.chat([{"role": "user", "content": "hola"}])

    assert result.content == "ok"
    assert cb.state == "closed"
    assert cb.failure_count == 0


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_stream_chat_records_success(mock_async_openai):
    """stream_chat() exitoso registra éxito en el circuit breaker."""
    from app.core.llm.providers.openai_provider import OpenAICompatibleProvider

    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)

    async def mock_stream_generator():
        chunk = MagicMock()
        chunk.choices = [MagicMock()]
        chunk.choices[0].delta.content = "chunk"
        chunk.choices[0].delta.tool_calls = None
        chunk.usage = None
        yield chunk

    mock_async_openai.return_value.chat.completions.create = AsyncMock(
        return_value=mock_stream_generator()
    )

    provider = OpenAICompatibleProvider(
        api_key="fake_key", model="test_model", circuit_breaker=cb
    )
    chunks = [c async for c in provider.stream_chat([{"role": "user", "content": "hola"}])]

    assert any(isinstance(c, str) and c == "chunk" for c in chunks)
    assert cb.state == "closed"
    assert cb.failure_count == 0
