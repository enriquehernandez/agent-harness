import json

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.core.llm.providers.openai_provider import OpenAICompatibleProvider


def _chat_response(tool_calls=None, content="ok"):
    message = MagicMock(content=content, tool_calls=tool_calls)
    return MagicMock(choices=[MagicMock(message=message)], usage=None)


def _tool_call(index=None, id=None, name=None, arguments=""):
    tc = MagicMock()
    tc.index = index
    tc.id = id
    tc.function.name = name
    tc.function.arguments = arguments
    return tc


def _stream_chunks(*tool_call_groups):
    chunks = []
    for group in tool_call_groups:
        chunk = MagicMock()
        chunk.choices = [MagicMock()]
        chunk.choices[0].delta.content = None
        chunk.choices[0].delta.tool_calls = list(group)
        chunk.usage = None
        chunks.append(chunk)
    return chunks


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_chat_and_stream(mock_async_openai):
    # 1. Configuramos el mock
    mock_client_instance = mock_async_openai.return_value

    # Mock para chat
    mock_message = MagicMock()
    mock_message.content = "Hello from mock"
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

    # 🔥 CRÍTICO: El mock de create debe ser AsyncMock
    mock_client_instance.chat.completions.create = AsyncMock(
        return_value=mock_response)

    provider = OpenAICompatibleProvider(api_key="fake_key", model="fake_model")
    result = await provider.chat([])

    assert result.content == "Hello from mock"
    assert result.usage["total_tokens"] == 15

    # Mock para stream
    async def mock_stream_generator():
        chunk = MagicMock()
        chunk.choices[0].delta.content = "Chunk"
        chunk.usage = None
        yield chunk

    mock_client_instance.chat.completions.create = AsyncMock(
        return_value=mock_stream_generator())

    chunks = []
    async for c in provider.stream_chat([]):
        chunks.append(c)

    # Verificamos que hay chunks de texto
    assert any(isinstance(c, str) and c == "Chunk" for c in chunks)


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_error(mock_async_openai):
    mock_client = mock_async_openai.return_value
    mock_client.chat.completions.create = AsyncMock(
        side_effect=Exception("API Error"))

    provider = OpenAICompatibleProvider(api_key="key", model="model")
    with pytest.raises(Exception, match="API Error"):
        await provider.chat([])


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_tool_calls(mock_async_openai):
    mock_client = mock_async_openai.return_value

    mock_tc = MagicMock()
    mock_tc.id = "call_1"
    mock_tc.function.name = "my_tool"
    mock_tc.function.arguments = '{"a": 1}'

    mock_message = MagicMock()
    mock_message.content = None
    mock_message.tool_calls = [mock_tc]

    mock_response = MagicMock()
    mock_response.choices = [MagicMock(message=mock_message)]
    mock_response.usage = None

    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    provider = OpenAICompatibleProvider(api_key="key", model="model")
    res = await provider.chat([])

    assert len(res.tool_calls) == 1
    assert res.tool_calls[0]["name"] == "my_tool"
    assert res.tool_calls[0]["arguments"] == {"a": 1}


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_prompt_caching_and_error(mock_async_openai):
    mock_client = mock_async_openai.return_value

    mock_message = MagicMock()
    mock_message.content = "Cached response"
    mock_message.tool_calls = None
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_usage = MagicMock()
    mock_usage.prompt_tokens = 10
    mock_usage.completion_tokens = 5
    mock_usage.total_tokens = 15
    mock_usage.prompt_tokens_details.cached_tokens = 8
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    mock_response.usage = mock_usage

    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    provider = OpenAICompatibleProvider(
        api_key="key", model="anthropic/claude-3-5-sonnet-20241022")
    messages = [{"role": "system", "content": "System prompt"}]
    original = json.dumps(messages)

    with patch("app.core.config.settings.ENABLE_PROMPT_CACHING", True):
        res = await provider.chat(messages)

    assert res.content == "Cached response"

    # ✅ El caller NO debe ver mensajes mutados
    assert json.dumps(messages) == original, (
        "messages fue mutado in-place por prompt caching (bug 13)"
    )

    # ✅ El provider SÍ debe enviar cache_control a la API
    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    sent_messages = call_kwargs["messages"]
    assert isinstance(sent_messages[0]["content"], list)
    assert sent_messages[0]["content"][0]["cache_control"]["type"] == "ephemeral"

    # Y el caller sigue teniendo el original
    assert messages[0]["content"] == "System prompt"


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_prompt_caching_skipped_for_unsupported_model(mock_async_openai):
    """Un modelo que no es Claude no debe recibir la extension cache_control."""
    mock_client = mock_async_openai.return_value
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content="Sin cache", tool_calls=None))]
    mock_response.usage = None
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    provider = OpenAICompatibleProvider(api_key="key", model="gpt-4o")
    messages = [{"role": "system", "content": "System prompt"}]
    original = json.dumps(messages)

    with patch("app.core.config.settings.ENABLE_PROMPT_CACHING", True):
        res = await provider.chat(messages)

    assert res.content == "Sin cache"
    sent_messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    assert sent_messages[0]["content"] == "System prompt"
    assert "cache_control" not in json.dumps(sent_messages)
    assert json.dumps(messages) == original


def test_prompt_caching_model_support():
    """Solo los modelos Claude/Anthropic soportan la extension de caching."""
    from app.core.llm.providers.openai_provider import _supports_prompt_caching

    assert _supports_prompt_caching("anthropic/claude-3-5-sonnet-20241022")
    assert _supports_prompt_caching("claude-3-opus")
    assert _supports_prompt_caching("Claude-3-Haiku")
    assert not _supports_prompt_caching("gpt-4o")
    assert not _supports_prompt_caching("model")
    assert not _supports_prompt_caching("llama-3.3-70b-versatile")


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_stream_chat(mock_async_openai):
    mock_client = mock_async_openai.return_value

    # Mockeamos el stream
    async def mock_stream_generator():
        chunk = MagicMock()
        chunk.choices = [MagicMock()]
        chunk.choices[0].delta.content = "Chunk"
        chunk.usage = None
        yield chunk

        # Chunk final con usage
        chunk_end = MagicMock()
        chunk_end.choices = []
        chunk_end.usage = MagicMock()
        chunk_end.usage.prompt_tokens = 10
        chunk_end.usage.completion_tokens = 5
        chunk_end.usage.total_tokens = 15
        yield chunk_end

    mock_client.chat.completions.create = AsyncMock(
        return_value=mock_stream_generator())

    provider = OpenAICompatibleProvider(api_key="key", model="model")
    chunks = []
    async for c in provider.stream_chat([]):
        chunks.append(c)

    assert "Chunk" in chunks
    assert any(isinstance(c, dict) and c.get(
        "type") == "usage" for c in chunks)


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_stream_tool_calls(mock_async_openai):
    mock_client = mock_async_openai.return_value

    async def mock_stream():
        chunk = MagicMock()
        chunk.choices = [MagicMock()]
        chunk.choices[0].delta.content = None
        chunk.choices[0].delta.tool_calls = [
            _tool_call(index=0, id="c1", name="tool", arguments='{"a": 1}')
        ]
        chunk.usage = None
        yield chunk

    mock_client.chat.completions.create = AsyncMock(return_value=mock_stream())

    provider = OpenAICompatibleProvider(api_key="key", model="model")
    chunks = []
    async for c in provider.stream_chat([]):
        chunks.append(c)

    assert any(isinstance(c, dict) and c.get(
        "type") == "tool_call" for c in chunks)
    assert provider.supports_tool_calling is True
    assert provider.count_tokens("1234") == 1
    assert provider.max_context_window == 128000


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_503_has_actionable_message(mock_async_openai):
    """Un 503 del proveedor se traduce en una instrucción clara para el usuario."""
    mock_client = mock_async_openai.return_value
    mock_client.chat.completions.create = AsyncMock(
        side_effect=Exception("503 Provider returned error"))

    provider = OpenAICompatibleProvider(api_key="key", model="model")

    with pytest.raises(Exception, match="está caído o sobrecargado") as excinfo:
        await provider.chat([])

    assert "/model" in str(excinfo.value)


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_close_closes_http_client(mock_async_openai):
    """El proveedor debe liberar el cliente HTTP subyacente."""
    client = mock_async_openai.return_value
    client.close = AsyncMock()

    provider = OpenAICompatibleProvider(api_key="key", model="model")
    await provider.close()

    client.close.assert_awaited_once_with()


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_openai_provider_aclose_delegates_to_close(mock_async_openai):
    """`aclose` es el alias usado por los callers con protocolo asíncrono."""
    client = mock_async_openai.return_value
    client.close = AsyncMock()

    provider = OpenAICompatibleProvider(api_key="key", model="model")
    with patch.object(provider, "close", new_callable=AsyncMock) as close:
        await provider.aclose()

    close.assert_awaited_once_with()
    client.close.assert_not_awaited()


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_context_window_is_not_sent_as_output_limit(mock_async_openai):
    """La ventana de compactación no es el `max_tokens` de la API."""
    client = mock_async_openai.return_value
    client.chat.completions.create = AsyncMock(return_value=_chat_response())

    provider = OpenAICompatibleProvider(
        api_key="key", model="gpt-4o", context_window=4096)
    await provider.chat([])

    assert provider.max_context_window == 4096
    assert "max_tokens" not in client.chat.completions.create.call_args.kwargs


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_explicit_output_limit_is_sent_on_chat_and_stream(mock_async_openai):
    """Un límite de salida explícito sí llega a la API en ambos modos."""
    client = mock_async_openai.return_value
    client.chat.completions.create = AsyncMock(return_value=_chat_response())

    provider = OpenAICompatibleProvider(
        api_key="key", model="gpt-4o", max_output_tokens=512)
    await provider.chat([])
    assert client.chat.completions.create.call_args.kwargs["max_tokens"] == 512

    async def empty_stream():
        if False:
            yield

    client.chat.completions.create = AsyncMock(return_value=empty_stream())
    async for _ in provider.stream_chat([]):
        pass
    assert client.chat.completions.create.call_args.kwargs["max_tokens"] == 512
    assert provider.max_context_window == 128000


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_chat_tolerates_malformed_tool_arguments(mock_async_openai):
    """Un arguments inválido no debe tirar toda la respuesta del modelo."""
    client = mock_async_openai.return_value
    client.chat.completions.create = AsyncMock(return_value=_chat_response(
        tool_calls=[_tool_call(id="c1", name="my_tool",
                               arguments='{"a": ')]))
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    result = await provider.chat([])

    assert result.content == "ok"
    assert result.tool_calls == [{"id": "c1", "name": "my_tool",
                                  "arguments": {}}]


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_stream_tolerates_malformed_tool_arguments(mock_async_openai):
    client = mock_async_openai.return_value
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    async def stream():
        for chunk in _stream_chunks([_tool_call(
                index=0, id="c1", name="my_tool", arguments='{"a": ')]):
            yield chunk

    client.chat.completions.create = AsyncMock(return_value=stream())
    chunks = [c async for c in provider.stream_chat([])]

    assert [c for c in chunks if isinstance(c, dict)
            and c["type"] == "tool_call"] == [
        {"type": "tool_call", "id": "c1", "name": "my_tool", "arguments": {}}]


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_stream_handles_deltas_without_index_and_index_gaps(
        mock_async_openai):
    """Los deltas sin índice se asocian al call abierto; huecos no rompen."""
    client = mock_async_openai.return_value

    async def stream():
        for chunk in _stream_chunks(
                [_tool_call(id="c1", name="first", arguments='{"a": ')],
                [_tool_call(arguments='1}')],
                [_tool_call(index=2, id="c3", name="third",
                            arguments='{"b": 2}')],
                [_tool_call(id="c4", name="fourth", arguments='{}')]):
            yield chunk

    client.chat.completions.create = AsyncMock(return_value=stream())
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    chunks = [c async for c in provider.stream_chat([])]
    calls = [c for c in chunks if isinstance(c, dict)
             and c["type"] == "tool_call"]

    assert calls == [
        {"type": "tool_call", "id": "c1", "name": "first",
         "arguments": {"a": 1}},
        {"type": "tool_call", "id": "c3", "name": "third",
         "arguments": {"b": 2}},
        {"type": "tool_call", "id": "c4", "name": "fourth", "arguments": {}},
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("raw", ["", "[1, 2]"])
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_chat_tool_arguments_are_objects_or_empty(mock_async_openai, raw):
    client = mock_async_openai.return_value
    client.chat.completions.create = AsyncMock(return_value=_chat_response(
        tool_calls=[_tool_call(id="c1", name="my_tool", arguments=raw)]))
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    result = await provider.chat([])

    assert result.tool_calls[0]["arguments"] == {}


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_legacy_max_tokens_remains_the_context_window(mock_async_openai):
    """`max_tokens` seguía siendo la ventana; nunca se envió como límite."""
    client = mock_async_openai.return_value
    client.chat.completions.create = AsyncMock(return_value=_chat_response())
    provider = OpenAICompatibleProvider(
        api_key="key", model="model", max_tokens=2048)

    await provider.chat([])

    assert provider.max_context_window == 2048
    assert "max_tokens" not in client.chat.completions.create.call_args.kwargs


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_stream_merges_indexless_delta_by_id(mock_async_openai):
    client = mock_async_openai.return_value

    async def stream():
        for chunk in _stream_chunks(
                [_tool_call(index=0, id="c1", name="first",
                            arguments='{"a": ')],
                [_tool_call(id="c1", arguments='1}')]):
            yield chunk

    client.chat.completions.create = AsyncMock(return_value=stream())
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    calls = [c async for c in provider.stream_chat([])
             if isinstance(c, dict) and c["type"] == "tool_call"]

    assert calls == [{"type": "tool_call", "id": "c1", "name": "first",
                      "arguments": {"a": 1}}]


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_stream_ignores_tool_calls_without_name(mock_async_openai):
    client = mock_async_openai.return_value

    async def stream():
        for chunk in _stream_chunks(
                [_tool_call(index=0, id="c1", arguments='{}')]):
            yield chunk

    client.chat.completions.create = AsyncMock(return_value=stream())
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    chunks = [c async for c in provider.stream_chat([])]

    assert not [c for c in chunks if isinstance(c, dict)
                and c["type"] == "tool_call"]


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_chat_deduplicates_tool_call_ids(mock_async_openai):
    client = mock_async_openai.return_value
    client.chat.completions.create = AsyncMock(return_value=_chat_response(
        tool_calls=[
            _tool_call(id="", name="my_tool", arguments="{}"),
            _tool_call(id="", name="my_tool", arguments="{}"),
            _tool_call(id="call_1", name="other", arguments="{}"),
        ]))
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    result = await provider.chat([])
    ids = [call["id"] for call in result.tool_calls]

    assert len(ids) == 3
    assert len(set(ids)) == 3
    assert ids[2] == "call_1"


@pytest.mark.asyncio
@patch("app.core.llm.providers.openai_provider.AsyncOpenAI")
async def test_stream_deduplicates_tool_call_ids(mock_async_openai):
    client = mock_async_openai.return_value
    provider = OpenAICompatibleProvider(api_key="key", model="model")

    async def stream():
        for chunk in _stream_chunks(
                [_tool_call(id="", name="my_tool", arguments='{}')],
                [_tool_call(id="", name="my_tool", arguments='{}')]):
            yield chunk

    client.chat.completions.create = AsyncMock(return_value=stream())
    chunks = [c async for c in provider.stream_chat([])]
    ids = [c["id"] for c in chunks if isinstance(c, dict)
           and c["type"] == "tool_call"]

    assert len(ids) == 2
    assert len(set(ids)) == 2
