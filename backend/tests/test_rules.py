from pathlib import Path

from app.config import Settings
from app.fixtures import EXPECTED_RECOMMENDATIONS
from app.repository import Repository
from app.rules import recommendation
from app.workflow import WorkflowEngine


def build_engine(database_path: Path) -> WorkflowEngine:
    settings = Settings(database_path=str(database_path), nebius_api_key=None)
    return WorkflowEngine(Repository(settings.database_file), settings)


def test_golden_cases_match_expected_recommendations(tmp_path):
    engine = build_engine(tmp_path / "golden.db")
    cases = {case.id: case for case in engine.repository.list_cases()}

    actual = {
        case_id: recommendation(engine.preview(cases[case_id]))
        for case_id in EXPECTED_RECOMMENDATIONS
    }

    assert actual == EXPECTED_RECOMMENDATIONS


def test_bank_account_change_fails_closed(tmp_path):
    engine = build_engine(tmp_path / "bank.db")
    case = engine.repository.get_case("PO-1114")
    assert case is not None

    differences = engine.preview(case)

    assert recommendation(differences) == "block"
    assert any(item.code == "BANK_ACCOUNT_CHANGED" for item in differences)


def test_evaluation_has_full_pass_rate(tmp_path):
    engine = build_engine(tmp_path / "eval.db")
    result = engine.evaluate()

    assert result.pass_rate == 1.0
    assert result.failures == []
