from datetime import UTC, datetime

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .config import Settings, get_settings
from .fixtures import POLICIES
from .metrics import DECISIONS_TOTAL, OPEN_CASES
from .models import (
    CaseDetail,
    CaseStatus,
    CaseSummary,
    DecisionRequest,
    DecisionResponse,
    EvaluationResult,
    OperationsSummary,
    RecentRun,
    Severity,
)
from .repository import (
    FINAL_CASE_STATUSES,
    AnalysisRequiredError,
    CaseFinalizedError,
    DecisionNotAllowedError,
    Repository,
)
from .rules import risk_score
from .security import SecurityMiddleware
from .workflow import WorkflowEngine


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or get_settings()
    repository = Repository(config.database_file)
    engine = WorkflowEngine(repository, config)

    app = FastAPI(
        title=config.app_name,
        version="0.1.0",
        description=(
            "Governed procurement exception analysis with deterministic controls "
            "and Nebius explanations."
        ),
    )
    app.state.settings = config
    app.state.repository = repository
    app.state.engine = engine
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Actor", "X-Request-ID"],
    )
    app.add_middleware(
        SecurityMiddleware,
        rate_limit=config.rate_limit_per_minute,
        max_request_bytes=config.max_request_bytes,
    )

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "service": config.app_name,
            "environment": config.environment,
            "nebius_configured": engine.narrative.configured,
        }

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/cases", response_model=list[CaseSummary])
    def list_cases(status: CaseStatus | None = None):
        summaries: list[CaseSummary] = []
        for case in repository.list_cases():
            if status and case.status != status:
                continue
            differences = engine.preview(case)
            score = risk_score(differences)
            highest = None
            for severity in (Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW):
                if any(item.severity == severity for item in differences):
                    highest = severity
                    break
            summaries.append(
                CaseSummary(
                    id=case.id,
                    title=case.title,
                    supplier_name=case.purchase_order.supplier_name,
                    invoice_id=case.invoice.id,
                    amount=case.invoice.quantity * case.invoice.unit_price,
                    currency=case.invoice.currency,
                    status=case.status,
                    risk_score=score,
                    issue_count=len(differences),
                    highest_severity=highest,
                    updated_at=case.updated_at,
                )
            )
        summaries.sort(
            key=lambda item: (
                item.status not in {CaseStatus.NEW, CaseStatus.ANALYZED},
                -item.risk_score,
                item.id,
            )
        )
        OPEN_CASES.set(
            sum(item.status in {CaseStatus.NEW, CaseStatus.ANALYZED} for item in summaries)
        )
        return summaries

    @app.get("/api/cases/{case_id}", response_model=CaseDetail)
    def get_case(case_id: str):
        case = repository.get_case(case_id)
        if not case:
            raise HTTPException(status_code=404, detail="Case not found")
        return CaseDetail(
            **case.model_dump(),
            preview_differences=engine.preview(case),
            latest_analysis=repository.latest_analysis(case_id),
            audit=repository.audit_events(case_id),
        )

    @app.post("/api/cases/{case_id}/analyze")
    def analyze_case(case_id: str, x_actor: str = Header(default="demo.analyst")):
        case = repository.get_case(case_id)
        if not case:
            raise HTTPException(status_code=404, detail="Case not found")
        if case.status in FINAL_CASE_STATUSES:
            raise HTTPException(status_code=409, detail="A finalized case cannot be re-analyzed")
        try:
            return engine.analyze(case, actor=x_actor[:80])
        except CaseFinalizedError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/cases/{case_id}/decision", response_model=DecisionResponse)
    def decide_case(
        case_id: str,
        request: DecisionRequest,
        x_actor: str = Header(default="demo.analyst"),
    ):
        case = repository.get_case(case_id)
        if not case:
            raise HTTPException(status_code=404, detail="Case not found")
        if case.status in FINAL_CASE_STATUSES:
            raise HTTPException(
                status_code=409, detail="A final human decision is already recorded"
            )
        try:
            status, decided_at = repository.record_decision(
                case_id, request.decision, x_actor[:80], request.comment
            )
        except (AnalysisRequiredError, CaseFinalizedError, DecisionNotAllowedError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        DECISIONS_TOTAL.labels(decision=request.decision).inc()
        return DecisionResponse(
            case_id=case_id,
            status=status,
            actor=x_actor[:80],
            comment=request.comment,
            decided_at=decided_at,
        )

    @app.get("/api/policies")
    def policies():
        unique = {item["id"]: item for item in POLICIES.values()}
        return list(unique.values())

    @app.get("/api/operations", response_model=OperationsSummary)
    def operations():
        cases = repository.list_cases()
        analyses = repository.list_latest_analyses()
        decisions, approvals = repository.decision_stats()
        scores = [item.risk_score for item in analyses]
        return OperationsSummary(
            total_cases=len(cases),
            open_cases=sum(case.status in {CaseStatus.NEW, CaseStatus.ANALYZED} for case in cases),
            high_risk_cases=sum(item.risk_score >= 30 for item in analyses),
            analyzed_cases=len(analyses),
            decisions_recorded=decisions,
            average_risk_score=round(sum(scores) / len(scores), 1) if scores else 0,
            approval_rate=round(approvals / decisions, 3) if decisions else 0,
            nebius_configured=engine.narrative.configured,
            model=config.nebius_model,
            recent_runs=[
                RecentRun(
                    analysis_id=item.id,
                    case_id=item.case_id,
                    created_at=item.created_at,
                    risk_score=item.risk_score,
                    recommendation=item.recommendation,
                    provider=item.provider,
                )
                for item in analyses[:6]
            ],
        )

    @app.post("/api/evaluation/run", response_model=EvaluationResult)
    def run_evaluation(x_actor: str = Header(default="demo.analyst")):
        result = engine.evaluate()
        repository.append_audit(
            "PO-1042",
            "evaluation_run",
            x_actor[:80],
            {"pass_rate": result.pass_rate, "passed": result.passed, "total": result.total},
        )
        return result

    @app.post("/api/system/reset")
    def reset_demo():
        if config.environment == "production":
            raise HTTPException(status_code=403, detail="Demo reset is disabled in production")
        repository.reset_demo_data()
        return {"status": "reset", "at": datetime.now(UTC)}

    return app


app = create_app()
