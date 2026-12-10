"""Evalúa las respuestas del agente contra un golden set.

Uso::

    uv run python scripts/check_golden_set.py [golden.json] \
        [--provider fake] [--output informe.json]

El script redirige ``DATA_DIR`` a un directorio temporal para no tocar los
datos reales, imprime el informe y devuelve 0 si todos los casos aciertan, 1
si hay fallos y 2 si el golden set no es válido.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Awaitable, Callable

from app.core.config import settings
from app.core.evaluation import GoldenSet, GoldenSetError, run_evaluation
from app.core.harness import AgentLoop, ContextManager, PermissionGate, ToolRegistry
from app.core.llm import close_llm, get_llm
from scripts._isolated_data import isolated_data_dir

DEFAULT_GOLDEN_SET = (
    Path(__file__).resolve().parent.parent / "evals" / "golden_set.json"
)

Responder = Callable[[str], Awaitable[str]]


def _agent_responder(provider: str) -> tuple[Responder, object]:
    """Construye un respondedor con el AgentLoop y devuelve su LLM."""
    llm = get_llm(provider)
    loop = AgentLoop(
        llm=llm,
        tools=ToolRegistry(),
        permissions=PermissionGate(policies={}),
        provider_name=provider,
    )

    async def respond(question: str) -> str:
        result = await loop.run(question, context=ContextManager())
        return result.final_answer

    return respond, llm


async def main(
    golden_set_path: Path = DEFAULT_GOLDEN_SET,
    *,
    provider: str | None = None,
    output: Path | None = None,
    data_dir: Path | None = None,
    responder: Responder | None = None,
) -> int:
    """Ejecuta la evaluación y devuelve el código de salida del script."""
    try:
        golden_set = GoldenSet.load(golden_set_path)
    except GoldenSetError as exc:
        print(f"❌ Golden set inválido: {exc}")
        return 2

    with isolated_data_dir(data_dir):
        llm = None
        if responder is None:
            responder, llm = _agent_responder(provider or settings.LLM_PROVIDER)
        try:
            report = await run_evaluation(golden_set, responder)
        finally:
            if llm is not None:
                await close_llm(llm)

    print(report.render())
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"Informe JSON escrito en {output}")
    return 0 if report.ok else 1


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evalúa respuestas del agente contra un golden set.")
    parser.add_argument(
        "golden_set", nargs="?", type=Path, default=DEFAULT_GOLDEN_SET,
        help=f"JSON con el golden set (por defecto: {DEFAULT_GOLDEN_SET})")
    parser.add_argument(
        "--provider", default=None,
        help="Proveedor LLM a evaluar (por defecto, settings.LLM_PROVIDER)")
    parser.add_argument(
        "--output", type=Path, default=None,
        help="Ruta donde escribir el informe JSON")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    sys.exit(asyncio.run(main(
        args.golden_set, provider=args.provider, output=args.output)))
