import json
from typing import Any, AsyncIterator, Optional
from openai import AsyncOpenAI
from ..base import BaseLLM, LLMResponse
from app.core.logger import logger
from ..circuit_breaker import circuit_breaker_registry, CircuitBreaker


def _supports_prompt_caching(model: str) -> bool:
    """`cache_control` es una extension de los modelos Claude/Anthropic.

    El proveedor usa la API compatible con OpenAI, pero ese campo no es parte
    del contrato OpenAI: enviarlo a otros modelos puede provocar un 400.
    """
    normalized = model.lower()
    return "claude" in normalized or "anthropic" in normalized


def _parse_tool_arguments(name: str, raw: Any) -> dict[str, Any]:
    """Argumentos de una tool como objeto; JSON roto degrada a `{}`."""
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        logger.warning(f"Argumentos inválidos de la tool '{name}': se usan {{}}")
        return {}
    if not isinstance(parsed, dict):
        logger.warning(
            f"Argumentos de la tool '{name}' no son un objeto JSON: se usan {{}}")
        return {}
    return parsed


def _unique_tool_call_id(raw_id: Any, name: str, used: set[str]) -> str:
    """IDs distintos aunque el proveedor repita o omita los suyos."""
    base = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else ""
    base = base or f"call_{name or 'tool'}"
    candidate = base
    suffix = 2
    while candidate in used:
        candidate = f"{base}_{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


class OpenAICompatibleProvider(BaseLLM):
    """Works with OpenAI, OpenRouter, Groq, etc. (same API)."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: Optional[str] = None,
        context_window: int = 128000,
        max_output_tokens: Optional[int] = None,
        circuit_breaker: CircuitBreaker | None = None,
        **client_kwargs: Any,
    ):
        # `max_tokens` era antes la ventana de contexto, no el límite de
        # salida de la API. Se acepta como alias por compatibilidad.
        if "max_tokens" in client_kwargs:
            context_window = client_kwargs.pop("max_tokens")
        self.model = model
        self._context_window = context_window
        self._max_output_tokens = max_output_tokens
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            **client_kwargs,
        )
        self.model_name = model
        # Circuit breaker compartido por nombre de proveedor. Si no se pasa
        # uno explícito, se usa el del registro global.
        self._circuit_breaker = circuit_breaker or circuit_breaker_registry.get_or_create(
            model
        )

    def _request_kwargs(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        """Añade el límite de salida solo si se configuró explícitamente."""
        request = dict(kwargs)
        if self._max_output_tokens is not None:
            request.setdefault("max_tokens", self._max_output_tokens)
        return request

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]] = None,
        **kwargs: Any,
    ) -> LLMResponse:

        # 🔥 PROMPT CACHING LOGIC
        from app.core.config import settings
        if (
            getattr(settings, "ENABLE_PROMPT_CACHING", False)
            and _supports_prompt_caching(self.model)
            and messages
        ):
            messages = [dict(m) for m in messages]
            if messages[0].get("role") == "system" and isinstance(messages[0].get("content"), str):
                messages[0] = {
                    **messages[0],
                    "content": [
                        {
                            "type": "text",
                            "text": messages[0]["content"],
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                }

        # 🔥 CIRCUIT BREAKER: rechazar inmediatamente si el proveedor está bloqueado.
        cb = self._circuit_breaker
        if not cb.can_execute():
            raise Exception(
                f"⚠️ Circuit breaker abierto para {self.model}. "
                f"Proveedor temporalmente no disponible tras "
                f"{cb.failure_count} fallos consecutivos. "
                f"Intenta de nuevo más tarde o cambia de modelo con /model."
            )

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools,
                **self._request_kwargs(kwargs),
            )
        except Exception as e:
            cb.record_failure()
            error_str = str(e)
            if "503" in error_str or "Provider returned error" in error_str:
                raise Exception(
                    f"⚠️ El proveedor del LLM ({self.model}) está caído o sobrecargado. "
                    f"Intenta de nuevo en unos segundos o cambia de modelo con /model."
                )
            raise e

        cb.record_success()

        choice = response.choices[0]
        msg = choice.message

        tool_calls = []
        used_ids: set[str] = set()
        for tc in msg.tool_calls or []:
            name = tc.function.name or ""
            tool_calls.append({
                "id": _unique_tool_call_id(tc.id, name, used_ids),
                "name": name,
                "arguments": _parse_tool_arguments(
                    name, tc.function.arguments),
            })

        usage = {}
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }
            if hasattr(response.usage, "prompt_tokens_details"):
                cached = getattr(
                    response.usage.prompt_tokens_details, "cached_tokens", 0)
                usage["cached_tokens"] = cached
                if cached > 0:
                    logger.debug(f"✅ Cache Hit: {cached} tokens saved.")

        return LLMResponse(
            content=msg.content,
            tool_calls=tool_calls,
            usage=usage,
            raw=response,
        )

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: Optional[list[dict[str, Any]]] = None,
        **kwargs: Any,
    ) -> AsyncIterator[Any]:
        # Sin `asyncio.wait_for` aquí: sólo cubría la creación del stream, no
        # la recepción de tokens, y creaba un Task propio que rompía el contexto
        # de OTel/Langfuse al cancelarse. Los timeouts reales están en
        # AgentLoop.stream y en la TUI.

        # 🔥 CIRCUIT BREAKER: rechazar inmediatamente si el proveedor está bloqueado.
        cb = self._circuit_breaker
        if not cb.can_execute():
            raise Exception(
                f"⚠️ Circuit breaker abierto para {self.model}. "
                f"Proveedor temporalmente no disponible tras "
                f"{cb.failure_count} fallos consecutivos. "
                f"Intenta de nuevo más tarde o cambia de modelo con /model."
            )

        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools,
                stream=True,
                stream_options={"include_usage": True},
                **self._request_kwargs(kwargs),
            )
        except Exception as e:
            cb.record_failure()
            raise e

        try:
            # 🔥 Acumulamos los tool_calls mientras llegan por partes. Un dict
            # por índice admite proveedores que omiten `index` o que lo dejan
            # con huecos; una lista daba por hecho que llegaban en orden.
            current_tool_calls: dict[int, dict[str, str]] = {}
            used_ids: set[str] = set()
            last_index: int | None = None
            final_usage = {}

            def slot_for(tc: Any) -> int:
                """Resuelve el call al que pertenece un delta, con o sin índice."""
                nonlocal last_index
                index = tc.index if isinstance(tc.index, int) else None
                function = getattr(tc, "function", None)
                raw_id = getattr(tc, "id", None)
                raw_id = raw_id if isinstance(raw_id, str) and raw_id else None
                name = getattr(function, "name", None)
                name = name if isinstance(name, str) and name else None

                if index is None and raw_id:
                    for existing, entry in current_tool_calls.items():
                        if entry["id"] == raw_id:
                            index = existing
                            break
                # Sin id ni nombre, el fragmento continúa el último call abierto.
                if index is None and not name and last_index is not None:
                    index = last_index
                if index is None:
                    index = max(current_tool_calls, default=-1) + 1

                entry = current_tool_calls.setdefault(
                    index, {"id": raw_id or "", "name": name or "",
                            "arguments": ""})
                if raw_id:
                    entry["id"] = raw_id
                if name:
                    entry["name"] = name
                arguments = getattr(function, "arguments", None)
                if arguments:
                    entry["arguments"] += arguments
                last_index = index
                return index

            async for chunk in stream:
                if hasattr(chunk, "usage") and chunk.usage:
                    final_usage = {
                        "prompt_tokens": chunk.usage.prompt_tokens,
                        "completion_tokens": chunk.usage.completion_tokens,
                        "total_tokens": chunk.usage.total_tokens,
                    }

                delta = chunk.choices[0].delta if chunk.choices else None
                if not delta:
                    continue

                # 1. Emitimos texto
                if delta.content:
                    yield delta.content

                # 2. Acumulamos tool_calls
                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        slot_for(tc)

            # 🔥 Al terminar el stream sin excepciones, registramos éxito.
            cb.record_success()

            # 🔥 Emitimos los tool_calls completos
            for index in sorted(current_tool_calls):
                tc = current_tool_calls[index]
                if not tc["name"]:
                    continue
                yield {
                    "type": "tool_call",
                    "id": _unique_tool_call_id(tc["id"], tc["name"], used_ids),
                    "name": tc["name"],
                    "arguments": _parse_tool_arguments(tc["name"], tc["arguments"]),
                }

            # 🔥 Emitimos el usage final (para el AgentLoop)
            if final_usage:
                yield {"type": "usage", "usage": final_usage}
        except Exception as e:
            cb.record_failure()
            raise e

    async def close(self) -> None:
        """Libera la conexión HTTP del cliente OpenAI subyacente."""
        await self.client.close()

    async def aclose(self) -> None:
        """Alias para los callers que usan el protocolo de cierre asíncrono."""
        await self.close()

    def count_tokens(self, text: str) -> int:
        return len(text) // 4

    @property
    def supports_tool_calling(self) -> bool:
        return True

    @property
    def max_context_window(self) -> int:
        return self._context_window
