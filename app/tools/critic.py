# app/tools/critic.py
from app.core.harness.tool import BaseTool, ToolResult
from app.core.llm.base import BaseLLM
from app.core.logger import logger

_APPROVED = "APPROVED"
_REJECTED = "REJECTED"


def _rejection(reason: str) -> ToolResult:
    """Normaliza cualquier no-aprobación al formato que entiende el loop."""
    return ToolResult(success=True, content=f"{_REJECTED}: {reason}")


def _parse_verdict(content: str) -> ToolResult:
    """Solo el veredicto exacto aprueba; todo lo demás se rechaza.

    `REJECTED` puede ir seguido de `:` y el motivo en la misma primera línea
    o en las siguientes. Un veredicto inventado, vacío o con texto añadido a
    `APPROVED` se rechaza con un motivo explícito (fail-closed).
    """
    text = (content or "").strip()
    if text == _APPROVED:
        return ToolResult(success=True, content=_APPROVED)

    lines = text.splitlines()
    first = lines[0].strip() if lines else ""
    if first == _REJECTED or first.startswith(f"{_REJECTED}:"):
        reason = first[len(_REJECTED):].lstrip(":").strip()
        parts = [reason, *(line.strip() for line in lines[1:])]
        reason = " ".join(part for part in parts if part).strip()
        return _rejection(reason or "El crítico rechazó la respuesta sin motivo.")

    logger.warning(f"Veredicto inesperado del crítico: {text!r}")
    return _rejection(
        f"Veredicto inesperado del crítico: {text or '(vacío)'} "
        f"(se esperaba '{_APPROVED}' o '{_REJECTED}').")


class CriticTool(BaseTool):
    def __init__(self, llm: BaseLLM):
        self.name = "critic_review"
        self.description = "Revisa una respuesta propuesta para detectar errores o violaciones de las reglas del AGENTS.md."
        self.llm = llm
        self.parameters_schema = {
            "type": "object",
            "properties": {
                "proposed_response": {"type": "string"},
                "agent_rules": {"type": "string"}
            },
            "required": ["proposed_response", "agent_rules"]
        }

    async def run(self, proposed_response: str, agent_rules: str) -> ToolResult:
        prompt = (
            "You are a strict Quality Assurance Reviewer for an AI Agent.\n"
            "Your job is to review the agent's proposed response based on the project rules.\n\n"
            f"### PROJECT RULES:\n{agent_rules}\n\n"
            f"### PROPOSED RESPONSE:\n{proposed_response}\n\n"
            "REVIEW INSTRUCTIONS:\n"
            "1. If the user's request is related to software engineering, coding, or modifying files, the response MUST strictly comply with the PROJECT RULES.\n"
            "2. If the user's request is casual (e.g., a joke, a greeting, a general question), DO NOT enforce software engineering rules. Just verify that the response is coherent and follows basic safety.\n\n"
            "If the response is correct and does not violate the logical context, reply EXACTLY with: APPROVED\n"
            "If the response has serious errors, hallucinations, or breaks the rules when it shouldn't, reply EXACTLY with: REJECTED\n"
            "If rejected, on the next line, briefly explain the reason and how to fix it."
        )

        try:
            # Una sola llamada: reintentar el crítico añadiría coste sin
            # garantizar un veredicto mejor.
            response = await self.llm.chat(
                messages=[{"role": "user", "content": prompt}])
            return _parse_verdict(response.content or "")
        except Exception as e:
            logger.warning(f"Error en el crítico: {e}")
            return ToolResult(
                success=False,
                content=f"{_REJECTED}: No se pudo verificar la respuesta ({e})",
                error=f"Error en el crítico: {e}",
            )
