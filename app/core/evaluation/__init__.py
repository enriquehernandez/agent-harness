"""Evaluación offline de respuestas del agente contra un golden set."""

from .golden import (
    CaseResult,
    EvaluationReport,
    GoldenCase,
    GoldenSet,
    GoldenSetError,
    check_answer,
    run_evaluation,
)

__all__ = [
    "CaseResult",
    "EvaluationReport",
    "GoldenCase",
    "GoldenSet",
    "GoldenSetError",
    "check_answer",
    "run_evaluation",
]
