import inspect
from typing import Any

from .registry import register_provider, get_llm, list_providers
from .base import BaseLLM, LLMResponse
from .providers.openai_provider import OpenAICompatibleProvider
from .providers.fake import FakeLLM
from app.core.config import settings
from app.core.logger import logger


async def close_llm(llm: Any) -> None:
    """Cierra un LLM si expone `close()`, tolerando providers sin cliente.

    No exigimos el método en `BaseLLM` para no cambiar su contrato: los mocks
    y los providers en memoria no tienen conexión que liberar. Un fallo al
    cerrar se registra pero no rompe el flujo que ya terminó.
    """
    close = getattr(llm, "close", None)
    if close is None:
        return
    try:
        result = close()
        if inspect.isawaitable(result):
            await result
        logger.debug(f"Cliente LLM cerrado: {type(llm).__name__}")
    except Exception as e:
        logger.warning(f"No se pudo cerrar el cliente LLM: {e}")

# Registrar OpenAI directo
register_provider(
    "openai",
    lambda **kw: OpenAICompatibleProvider(
        api_key=settings.OPENAI_API_KEY,
        model=kw.pop("model", settings.OPENAI_MODEL),
        **kw,
    ),
)

# Registrar OpenRouter
register_provider(
    "openrouter",
    lambda **kw: OpenAICompatibleProvider(
        api_key=settings.OPENROUTER_API_KEY,
        model=kw.pop("model", settings.OPENROUTER_MODEL),
        base_url="https://openrouter.ai/api/v1",
        **kw,
    ),
)

# Registrar Groq
register_provider(
    "groq",
    lambda **kw: OpenAICompatibleProvider(
        api_key=settings.GROQ_API_KEY,
        model=kw.pop("model", settings.GROQ_MODEL),
        base_url="https://api.groq.com/openai/v1",
        **kw,
    ),
)

# Registrar FakeLLM para tests. La TUI pasa `model` al crear el crítico; el
# provider fake lo traduce a `model_name` en lugar de rechazarlo.
def _fake_provider(**kwargs):
    model = kwargs.pop("model", None)
    if model:
        kwargs.setdefault("model_name", model)
    return FakeLLM(**kwargs)


register_provider("fake", _fake_provider)

__all__ = ["BaseLLM", "LLMResponse", "get_llm", "close_llm",
           "list_providers", "register_provider"]
