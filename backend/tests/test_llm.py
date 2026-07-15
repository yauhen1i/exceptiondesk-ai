from types import SimpleNamespace

from app.config import Settings
from app.fixtures import seed_cases
from app.llm import NarrativeGenerator
from app.rules import recommendation, retrieve_policies, verify_supplier


class FakeCompletions:
    def __init__(self, *, content: str | None = None, error: Exception | None = None):
        self.content = content
        self.error = error

    def create(self, **_kwargs):
        if self.error:
            raise self.error
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def generator_with(completions: FakeCompletions) -> NarrativeGenerator:
    settings = Settings(nebius_api_key="test-key")
    generator = NarrativeGenerator(settings)
    generator._client = SimpleNamespace(
        chat=SimpleNamespace(completions=completions),
    )
    return generator


def blocked_case_inputs():
    case = next(case for case in seed_cases() if case.id == "PO-1114")
    differences, _ = verify_supplier(case)
    citations, _ = retrieve_policies(differences)
    return case, differences, citations, recommendation(differences)


def test_valid_nebius_json_is_used_only_for_the_narrative():
    case, differences, citations, governed_recommendation = blocked_case_inputs()
    generator = generator_with(
        FakeCompletions(
            content=(
                '{"executive_summary":"Independent verification is required.",'
                '"rationale":["The beneficiary account differs from the approved master data."]}'
            )
        )
    )

    narrative = generator.generate(case, differences, citations, governed_recommendation)

    assert governed_recommendation == "block"
    assert narrative.provider == "nebius"
    assert narrative.executive_summary == "Independent verification is required."


def test_provider_failure_falls_back_to_deterministic_narrative():
    case, differences, citations, governed_recommendation = blocked_case_inputs()
    generator = generator_with(FakeCompletions(error=TimeoutError("provider unavailable")))

    narrative = generator.generate(case, differences, citations, governed_recommendation)

    assert narrative.provider == "rules"
    assert narrative.model == "deterministic-controls-v1"
    assert "requires block" in narrative.executive_summary
