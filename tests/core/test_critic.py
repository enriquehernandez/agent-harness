import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.tools.critic import CriticTool
from app.core.llm.base import LLMResponse


@pytest.mark.asyncio
async def test_critic_approves():
    """Verifica que el crítico aprueba una respuesta válida."""
    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=LLMResponse(content="APPROVED"))

    tool = CriticTool(llm=mock_llm)
    result = await tool.run("print('hola')", "No uses print")

    assert result.success is True
    assert result.content == "APPROVED"


@pytest.mark.asyncio
async def test_critic_rejects():
    """Verifica que el crítico rechaza una respuesta inválida."""
    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=LLMResponse(
        content="REJECTED\nUsa logger en lugar de print."))

    tool = CriticTool(llm=mock_llm)
    result = await tool.run("print('hola')", "No uses print")

    assert result.success is True
    assert result.content.startswith("REJECTED")
    assert "Usa logger" in result.content


@pytest.mark.asyncio
async def test_critic_llm_error():
    """Un error del LLM es un rechazo, nunca una aprobación implícita."""
    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(side_effect=Exception("Error de API"))

    tool = CriticTool(llm=mock_llm)
    result = await tool.run("print('hola')", "No uses print")

    assert result.success is False
    assert result.content.startswith("REJECTED")
    assert "Error de API" in result.content
    assert "Error en el crítico" in result.error
    assert mock_llm.chat.await_count == 1  # sin reintentos que sumen coste


@pytest.mark.asyncio
async def test_critic_approves_only_exact_verdict():
    """`APPROVED` rodeado de espacios es válido; con texto añadido, no."""
    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=LLMResponse(content="  APPROVED\n"))

    result = await CriticTool(llm=mock_llm).run("respuesta", "reglas")

    assert result.success is True
    assert result.content == "APPROVED"


@pytest.mark.asyncio
@pytest.mark.parametrize("content", [
    "NOT APPROVED",
    "I think this is APPROVED",
    "APPROVED with caveats",
    "APPROVED\nBuen trabajo",
    "approved",
    "APROBADO",
    "",
])
async def test_critic_rejects_non_exact_approval(content):
    """Cualquier texto que no sea exactamente APPROVED fail-closed."""
    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=LLMResponse(content=content))

    result = await CriticTool(llm=mock_llm).run("respuesta", "reglas")

    assert result.success is True
    assert result.content.startswith("REJECTED")
    assert mock_llm.chat.await_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("raw,reason", [
    ("REJECTED\nUsa logger en lugar de print.", "Usa logger en lugar de print."),
    ("REJECTED: revisa el tono", "revisa el tono"),
])
async def test_critic_keeps_rejection_reason(raw, reason):
    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(return_value=LLMResponse(content=raw))

    result = await CriticTool(llm=mock_llm).run("respuesta", "reglas")

    assert result.success is True
    assert result.content == f"REJECTED: {reason}"


@pytest.mark.asyncio
async def test_critic_rejects_unexpected_verdict():
    """Un veredicto inventado se rechaza con motivo, sin otra llamada."""
    mock_llm = MagicMock()
    mock_llm.chat = AsyncMock(
        return_value=LLMResponse(content="PARCIAL: casi"))
    tool = CriticTool(llm=mock_llm)

    result = await tool.run("respuesta", "reglas")

    assert result.content.startswith("REJECTED:")
    assert "Veredicto inesperado" in result.content
    assert "PARCIAL" in result.content
    assert mock_llm.chat.await_count == 1
