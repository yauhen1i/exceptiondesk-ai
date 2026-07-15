import time
from datetime import UTC, datetime
from uuid import uuid4

from .config import Settings
from .fixtures import EXPECTED_RECOMMENDATIONS
from .llm import NarrativeGenerator
from .metrics import ANALYSIS_DURATION, ANALYSIS_TOTAL
from .models import AnalysisResult, EvaluationResult, ProcurementCase, ToolTrace
from .repository import Repository
from .rules import (
    check_delivery,
    compare_invoice,
    recommendation,
    retrieve_policies,
    risk_score,
    verify_supplier,
)


class WorkflowEngine:
    def __init__(self, repository: Repository, settings: Settings):
        self.repository = repository
        self.settings = settings
        self.narrative = NarrativeGenerator(settings)

    def preview(self, case: ProcurementCase):
        differences, _, _ = self._run_controls(case)
        return differences

    def _run_controls(self, case: ProcurementCase):
        invoice_differences, invoice_trace = compare_invoice(case)
        supplier_differences, supplier_trace = verify_supplier(case)
        delivery_differences, delivery_trace = check_delivery(case)
        differences = invoice_differences + supplier_differences + delivery_differences
        citations, policy_trace = retrieve_policies(differences)
        traces: list[ToolTrace] = [
            ToolTrace(
                tool="get_purchase_order",
                purpose="Read approved order data through the ERP adapter",
                status="success",
                duration_ms=2,
                output_summary=(
                    f"Loaded {case.purchase_order.id} for {case.purchase_order.supplier_name}"
                ),
            ),
            invoice_trace,
            supplier_trace,
            delivery_trace,
            policy_trace,
        ]
        return differences, citations, traces

    def analyze(self, case: ProcurementCase, actor: str) -> AnalysisResult:
        started = time.perf_counter()
        differences, citations, traces = self._run_controls(case)
        governed_recommendation = recommendation(differences)
        narrative = self.narrative.generate(case, differences, citations, governed_recommendation)
        traces.append(
            ToolTrace(
                tool="generate_governed_explanation",
                purpose="Explain deterministic findings without changing the control decision",
                status="success",
                duration_ms=max(1, int((time.perf_counter() - started) * 1000)),
                output_summary=f"Explanation produced by {narrative.provider}",
            )
        )
        result = AnalysisResult(
            id=f"AN-{uuid4().hex[:10].upper()}",
            case_id=case.id,
            created_at=datetime.now(UTC),
            risk_score=risk_score(differences),
            recommendation=governed_recommendation,
            confidence=0.98 if not differences else max(0.84, 0.97 - len(differences) * 0.025),
            executive_summary=narrative.executive_summary,
            rationale=narrative.rationale,
            differences=differences,
            citations=citations,
            trace=traces,
            provider=narrative.provider,
            model=narrative.model,
        )
        self.repository.save_analysis(result, actor)
        ANALYSIS_TOTAL.labels(provider=result.provider, recommendation=result.recommendation).inc()
        ANALYSIS_DURATION.observe(time.perf_counter() - started)
        return result

    def evaluate(self) -> EvaluationResult:
        failures: list[dict[str, str]] = []
        cases = {case.id: case for case in self.repository.list_cases()}
        for case_id, expected in EXPECTED_RECOMMENDATIONS.items():
            case = cases[case_id]
            differences, _, _ = self._run_controls(case)
            actual = recommendation(differences)
            if actual != expected:
                failures.append({"case_id": case_id, "expected": expected, "actual": actual})
        total = len(EXPECTED_RECOMMENDATIONS)
        passed = total - len(failures)
        return EvaluationResult(
            total=total,
            passed=passed,
            pass_rate=passed / total if total else 0,
            failures=failures,
        )
