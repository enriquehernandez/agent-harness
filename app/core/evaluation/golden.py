"""Golden set y comparación de respuestas, sin llamadas a red.

El formato del archivo es JSON::

    {
      "name": "hechos básicos",
      "cases": [
        {"id": "capital", "question": "¿Capital de Francia?",
         "expected": "París"}
      ]
    }

`expected` admite un texto o una lista de textos. `match` puede ser
``contains`` (por defecto), ``exact`` o ``regex``; `require` (``all`` por
defecto o ``any``) decide cuántos textos deben coincidir en ``contains`` y
``regex``. La comparación ignora mayúsculas y tildes salvo que se indique
``ignore_case: false``; en ``regex`` se usa la flag ``IGNORECASE``.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

MatchMode = Literal["contains", "exact", "regex"]
Requirement = Literal["all", "any"]

_MATCH_MODES = ("contains", "exact", "regex")
_REQUIREMENTS = ("all", "any")

Responder = Callable[[str], Awaitable[str]]


class GoldenSetError(ValueError):
    """El golden set no tiene el formato esperado."""


def _fold(text: str, ignore_case: bool) -> str:
    """Normaliza mayúsculas y tildes para comparar sin depender de la forma."""
    if not ignore_case:
        return text
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(
        char for char in decomposed if not unicodedata.combining(char)
    ).casefold()


def _collapse(text: str) -> str:
    return " ".join(text.split())


@dataclass(frozen=True)
class GoldenCase:
    """Una pregunta de referencia y la respuesta (o respuestas) esperadas."""

    id: str
    question: str
    expected: tuple[str, ...]
    match: MatchMode = "contains"
    require: Requirement = "all"
    ignore_case: bool = True
    description: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GoldenCase":
        if not isinstance(data, dict):
            raise GoldenSetError("Cada caso del golden set debe ser un objeto JSON.")

        case_id = data.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise GoldenSetError("Cada caso necesita un 'id' no vacío.")

        question = data.get("question")
        if not isinstance(question, str) or not question.strip():
            raise GoldenSetError(
                f"El caso '{case_id}' necesita una 'question' no vacía.")

        expected = data.get("expected")
        if isinstance(expected, str):
            expected = [expected]
        if (not isinstance(expected, list) or not expected
                or any(not isinstance(item, str) or not item.strip()
                       for item in expected)):
            raise GoldenSetError(
                f"El caso '{case_id}' necesita 'expected' con texto no vacío.")

        match = data.get("match", "contains")
        if match not in _MATCH_MODES:
            raise GoldenSetError(
                f"El caso '{case_id}' tiene 'match' no soportado: {match!r}.")

        require = data.get("require", "all")
        if require not in _REQUIREMENTS:
            raise GoldenSetError(
                f"El caso '{case_id}' tiene 'require' no soportado: {require!r}.")

        ignore_case = data.get("ignore_case", True)
        if not isinstance(ignore_case, bool):
            raise GoldenSetError(
                f"El caso '{case_id}' tiene 'ignore_case' que no es booleano.")

        description = data.get("description", "")
        if not isinstance(description, str):
            raise GoldenSetError(
                f"El caso '{case_id}' tiene 'description' que no es texto.")

        if match == "regex":
            flags = re.IGNORECASE if ignore_case else 0
            try:
                for pattern in expected:
                    re.compile(pattern, flags)
            except re.error as exc:
                raise GoldenSetError(
                    f"El caso '{case_id}' tiene una regex inválida: {exc}") from exc

        return cls(
            id=case_id,
            question=question,
            expected=tuple(expected),
            match=match,
            require=require,
            ignore_case=ignore_case,
            description=description,
        )


@dataclass(frozen=True)
class GoldenSet:
    """Conjunto de preguntas de referencia cargado desde JSON."""

    name: str
    cases: tuple[GoldenCase, ...]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GoldenSet":
        if not isinstance(data, dict):
            raise GoldenSetError("El golden set debe ser un objeto JSON.")

        name = data.get("name", "golden")
        if not isinstance(name, str) or not name.strip():
            raise GoldenSetError("El golden set necesita un 'name' no vacío.")

        raw_cases = data.get("cases")
        if not isinstance(raw_cases, list) or not raw_cases:
            raise GoldenSetError(
                "El golden set necesita 'cases' con al menos un caso.")

        cases = tuple(GoldenCase.from_dict(case) for case in raw_cases)
        seen: set[str] = set()
        for case in cases:
            if case.id in seen:
                raise GoldenSetError(f"Hay casos con id duplicado: {case.id!r}.")
            seen.add(case.id)

        return cls(name=name, cases=cases)

    @classmethod
    def load(cls, path: str | Path) -> "GoldenSet":
        source = Path(path)
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except OSError as exc:
            raise GoldenSetError(
                f"No se pudo leer el golden set {source}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise GoldenSetError(f"JSON inválido en {source}: {exc}") from exc
        return cls.from_dict(data)


@dataclass(frozen=True)
class CaseResult:
    """Resultado de comparar la respuesta de un caso con lo esperado."""

    case_id: str
    question: str
    expected: tuple[str, ...]
    match: MatchMode
    answer: str
    passed: bool
    reason: str = ""


def check_answer(case: GoldenCase, answer: str | None) -> CaseResult:
    """Compara una respuesta con un caso y devuelve el veredicto."""
    text = answer or ""

    if case.match == "exact":
        actual = _collapse(_fold(text, case.ignore_case))
        expected = tuple(
            _collapse(_fold(value, case.ignore_case))
            for value in case.expected
        )
        passed = actual in expected
        reason = (
            "coincide exactamente" if passed
            else f"se esperaba exactamente: {' | '.join(case.expected)}"
        )
    else:
        flags = re.IGNORECASE if case.ignore_case else 0
        if case.match == "regex":
            matches = [
                re.search(value, text, flags) is not None
                for value in case.expected
            ]
        else:
            haystack = _fold(text, case.ignore_case)
            matches = [
                _fold(value, case.ignore_case) in haystack
                for value in case.expected
            ]
        passed = all(matches) if case.require == "all" else any(matches)
        if passed:
            reason = "coincide"
        else:
            missing = [
                value for value, ok in zip(case.expected, matches) if not ok
            ]
            reason = "no coincide: " + ", ".join(repr(value) for value in missing)

    return CaseResult(
        case_id=case.id,
        question=case.question,
        expected=case.expected,
        match=case.match,
        answer=text,
        passed=passed,
        reason=reason,
    )


@dataclass(frozen=True)
class EvaluationReport:
    """Resumen agregado de una ejecución del golden set."""

    name: str
    results: tuple[CaseResult, ...]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for result in self.results if result.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def ok(self) -> bool:
        return self.failed == 0

    def to_dict(self) -> dict[str, Any]:
        """Serialización estable para guardar el informe como JSON."""
        return {
            "name": self.name,
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate": round(self.pass_rate, 4),
            "ok": self.ok,
            "results": [asdict(result) for result in self.results],
        }

    def render(self) -> str:
        """Informe legible para la terminal."""
        lines = [f"Golden set: {self.name}"]
        for index, result in enumerate(self.results, 1):
            status = "PASS" if result.passed else "FAIL"
            lines.append(
                f"[{index}/{self.total}] {status} {result.case_id}: "
                f"{result.question}")
            if not result.passed:
                lines.append(
                    f"       esperado: {', '.join(result.expected)}")
                lines.append(f"       respuesta: {result.answer!r}")
                lines.append(f"       motivo: {result.reason}")
        lines.append(
            f"Resultado: {self.passed}/{self.total} ({self.pass_rate:.1%})")
        return "\n".join(lines)


async def run_evaluation(
    golden_set: GoldenSet, respond: Responder,
) -> EvaluationReport:
    """Pregunta al respondededor cada caso y acumula los resultados.

    Un error al obtener una respuesta cuenta como fallo de ese caso, no aborta
    la evaluación: así el informe muestra siempre el estado de todo el set.
    """
    results: list[CaseResult] = []
    for case in golden_set.cases:
        try:
            answer = await respond(case.question)
        except Exception as exc:
            results.append(CaseResult(
                case_id=case.id,
                question=case.question,
                expected=case.expected,
                match=case.match,
                answer="",
                passed=False,
                reason=f"error al obtener respuesta: {exc}",
            ))
            continue
        results.append(check_answer(case, answer))
    return EvaluationReport(name=golden_set.name, results=tuple(results))
