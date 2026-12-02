"""Los clientes LLM se cierran de forma tolerante y centralizada."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.llm import close_llm


@pytest.mark.asyncio
async def test_close_llm_awaits_async_close():
    llm = MagicMock()
    llm.close = AsyncMock()

    await close_llm(llm)

    llm.close.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_close_llm_supports_sync_close():
    llm = MagicMock()
    llm.close = MagicMock(return_value=None)

    await close_llm(llm)

    llm.close.assert_called_once_with()


@pytest.mark.asyncio
async def test_close_llm_tolerates_providers_without_close():
    """Los providers sin cliente HTTP (fake, mocks) no deben romper el cierre."""
    # object() no expone close(): close_llm debe retornar sin lanzar.
    await close_llm(object())
    assert True  # llegó hasta aquí sin excepción


@pytest.mark.asyncio
async def test_close_llm_logs_successful_close():
    """El cierre correcto se registra para poder verificarlo en F1 y en el log."""
    llm = MagicMock()
    llm.close = AsyncMock()

    with patch("app.core.llm.logger.debug") as debug:
        await close_llm(llm)

    assert any("Cliente LLM cerrado" in str(call)
               for call in debug.call_args_list)


@pytest.mark.asyncio
async def test_close_llm_logs_failure_without_raising():
    llm = MagicMock()
    llm.close = MagicMock(side_effect=RuntimeError("socket roto"))

    with patch("app.core.llm.logger.warning") as warn:
        await close_llm(llm)

    assert any("No se pudo cerrar el cliente LLM" in str(call)
               for call in warn.call_args_list)
