"""P2.8: golden set y evaluación offline de respuestas."""

import json

import pytest

from app.core.evaluation import (
    CaseResult,
    EvaluationReport,
    GoldenCase,
    GoldenSet,
    GoldenSetError,
    check_answer,
    run_evaluation,
)

VALID_CASE = {
    "id": "capital-francia",
    "question": "¿Cuál es la capital de Francia?",
    "expected": "París",
}


def _write_golden(tmp_path, data):
    path = tmp_path / "golden.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def _golden(tmp_path, cases, name="smoke"):
    return _write_golden(tmp_path, {"name": name, "cases": cases})


def test_golden_case_from_dict_normalizes_expected():
    case = GoldenCase.from_dict({
        **VALID_CASE,
        "expected": ["París", "Paris"],
        "description": "capital del país",
    })

    assert case.id == "capital-francia"
    assert case.question == VALID_CASE["question"]
    assert case.expected == ("París", "Paris")
    assert case.match == "contains"
    assert case.require == "all"
    assert case.ignore_case is True
    assert case.description == "capital del país"


def test_golden_set_load_from_json(tmp_path):
    path = _golden(tmp_path, [
        VALID_CASE,
        {
            "id": "suma",
            "question": "¿Cuánto es 2 + 2?",
            "expected": ["4", "cuatro"],
            "require": "any",
            "match": "exact",
            "ignore_case": False,
        },
    ], name="hechos básicos")

    golden = GoldenSet.load(path)

    assert golden.name == "hechos básicos"
    assert len(golden.cases) == 2
    assert golden.cases[0].expected == ("París",)
    assert golden.cases[1].require == "any"
    assert golden.cases[1].match == "exact"
    assert golden.cases[1].ignore_case is False


def test_golden_set_load_accepts_string_path(tmp_path):
    path = _golden(tmp_path, [VALID_CASE])
    assert GoldenSet.load(str(path)).name == "smoke"


@pytest.mark.parametrize("payload, message", [
    ([], "objeto JSON"),
    ({"name": "x", "cases": []}, "al menos un caso"),
    ({"name": "x", "cases": "no"}, "al menos un caso"),
    ({"name": "", "cases": [VALID_CASE]}, "'name' no vacío"),
    ({"name": "x", "cases": [None]}, "objeto JSON"),
    ({"name": "x", "cases": [dict(VALID_CASE, id=" ")]}, "'id' no vacío"),
    ({"name": "x", "cases": [{k: v for k, v in VALID_CASE.items() if k != "id"}]},
     "'id' no vacío"),
    ({"name": "x", "cases": [dict(VALID_CASE, question="")]},
     "'question' no vacía"),
    ({"name": "x", "cases": [dict(VALID_CASE, expected=[])]},
     "'expected' con texto no vacío"),
    ({"name": "x", "cases": [dict(VALID_CASE, expected=42)]},
     "'expected' con texto no vacío"),
    ({"name": "x", "cases": [dict(VALID_CASE, expected=[""])]},
     "'expected' con texto no vacío"),
    ({"name": "x", "cases": [dict(VALID_CASE, match="fuzzy")]},
     "'match'"),
    ({"name": "x", "cases": [dict(VALID_CASE, require="mostly")]},
     "'require'"),
    ({"name": "x", "cases": [dict(VALID_CASE, ignore_case="yes")]},
     "'ignore_case'"),
    ({"name": "x", "cases": [dict(VALID_CASE, description=7)]},
     "'description'"),
    ({"name": "x", "cases": [dict(VALID_CASE, match="regex", expected="(")]},
     "regex inválida"),
    ({"name": "x", "cases": [VALID_CASE, VALID_CASE]}, "duplicado"),
])
def test_golden_set_rejects_invalid_payload(payload, message):
    with pytest.raises(GoldenSetError, match=message):
        GoldenSet.from_dict(payload)


def test_golden_set_load_reports_missing_file(tmp_path):
    with pytest.raises(GoldenSetError, match="No se pudo leer"):
        GoldenSet.load(tmp_path / "missing.json")


def test_golden_set_load_reports_invalid_json(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{no es json", encoding="utf-8")
    with pytest.raises(GoldenSetError, match="JSON inválido"):
        GoldenSet.load(path)


@pytest.mark.parametrize("case_kwargs, answer, passed, reason", [
    ({}, "La capital es París.", True, "coincide"),
    ({"expected": ["París", "Sena"]}, "La capital es París.", False,
     "no coincide"),
    ({"expected": ["París", "Lyon"], "require": "any"}, "Es Lyon.", True,
     "coincide"),
    ({"expected": ["París", "Lyon"], "require": "any"}, "Es Roma.", False,
     "no coincide"),
    ({"expected": "python"}, "Se escribe PYTHON.", True, "coincide"),
    ({"expected": "python", "ignore_case": False}, "Se escribe PYTHON.",
     False, "no coincide"),
    ({"match": "exact"}, "  París  ", True, "exactamente"),
    ({"match": "exact"}, "París!", False, "exactamente"),
    ({"match": "regex", "expected": r"\bS/4HANA\b"}, "Usamos SAP S/4HANA.",
     True, "coincide"),
    ({"match": "regex", "expected": r"\bS/4HANA\b"}, "Usamos SAP.",
     False, "no coincide"),
])
def test_check_answer_matches_expected(case_kwargs, answer, passed, reason):
    case = GoldenCase.from_dict({**VALID_CASE, **case_kwargs})
    result = check_answer(case, answer)

    assert isinstance(result, CaseResult)
    assert result.passed is passed
    assert reason in result.reason
    assert result.answer == answer
    assert result.case_id == case.id


def test_check_answer_folds_accents_for_contains():
    case = GoldenCase.from_dict(dict(VALID_CASE, expected="Paris"))
    assert check_answer(case, "La capital es París.").passed is True


def test_check_answer_handles_empty_answer():
    case = GoldenCase.from_dict(VALID_CASE)
    result = check_answer(case, "")
    assert result.passed is False
    assert "París" in result.reason


def test_check_answer_with_invalid_regex_at_runtime():
    case = GoldenCase(
        id="roto", question="q", expected=("(",), match="regex")
    with pytest.raises(Exception):
        check_answer(case, "texto")


@pytest.mark.asyncio
async def test_run_evaluation_reports_passes_and_failures(tmp_path):
    golden = GoldenSet.load(_golden(tmp_path, [
        VALID_CASE,
        {"id": "suma", "question": "2+2", "expected": "4"},
        {"id": "color", "question": "¿color del cielo?", "expected": "azul"},
    ]))
    answers = {
        "¿Cuál es la capital de Francia?": "París",
        "2+2": "son 5",
        "¿color del cielo?": "Azul",
    }

    async def responder(question):
        return answers[question]

    report = await run_evaluation(golden, responder)

    assert isinstance(report, EvaluationReport)
    assert report.name == "smoke"
    assert report.total == 3
    assert report.passed == 2
    assert report.failed == 1
    assert report.pass_rate == pytest.approx(2 / 3)
    assert report.ok is False
    assert [r.case_id for r in report.results] == [
        "capital-francia", "suma", "color"]


@pytest.mark.asyncio
async def test_run_evaluation_survives_responder_errors(tmp_path):
    golden = GoldenSet.load(_golden(tmp_path, [
        VALID_CASE,
        {"id": "suma", "question": "2+2", "expected": "4"},
    ]))

    async def responder(question):
        if question == VALID_CASE["question"]:
            raise RuntimeError("LLM caído")
        return None

    report = await run_evaluation(golden, responder)

    assert report.passed == 0
    assert report.failed == 2
    assert "LLM caído" in report.results[0].reason
    assert report.results[1].answer == ""


def test_report_render_and_to_dict(tmp_path):
    golden = GoldenSet.load(_golden(tmp_path, [
        VALID_CASE,
        {"id": "suma", "question": "2+2", "expected": "4"},
    ]))
    results = (
        CaseResult(
            case_id="capital-francia", question="¿Cuál es la capital de Francia?",
            expected=("París",), match="contains", answer="París",
            passed=True, reason="coincide"),
        CaseResult(
            case_id="suma", question="2+2", expected=("4",), match="contains",
            answer="5", passed=False, reason="no coincide: '4'"),
    )

    report = EvaluationReport(name=golden.name, results=results)
    rendered = report.render()
    data = report.to_dict()

    assert "Golden set: smoke" in rendered
    assert "[1/2] PASS capital-francia" in rendered
    assert "[2/2] FAIL suma" in rendered
    assert "Resultado: 1/2 (50.0%)" in rendered
    assert data["name"] == "smoke"
    assert data["total"] == 2
    assert data["passed"] == 1
    assert data["failed"] == 1
    assert data["pass_rate"] == pytest.approx(0.5)
    assert data["results"][1]["reason"] == "no coincide: '4'"


def test_empty_report():
    report = EvaluationReport(name="vacío", results=())
    assert report.total == 0
    assert report.pass_rate == 0.0
    assert report.ok is True
    assert "Resultado: 0/0 (0.0%)" in report.render()
