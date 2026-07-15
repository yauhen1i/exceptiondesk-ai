from datetime import date, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class CaseStatus(StrEnum):
    NEW = "new"
    ANALYZED = "analyzed"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PurchaseOrder(BaseModel):
    id: str
    supplier_id: str
    supplier_name: str
    category: str
    quantity: int = Field(gt=0)
    unit_price: float = Field(gt=0)
    currency: str = "EUR"
    expected_delivery_date: date
    approved_bank_account: str


class Invoice(BaseModel):
    id: str
    po_id: str
    quantity: int = Field(gt=0)
    unit_price: float = Field(gt=0)
    currency: str = "EUR"
    invoice_date: date
    bank_account: str


class DeliveryRecord(BaseModel):
    quantity_received: int = Field(ge=0)
    received_date: date | None = None
    status: Literal["received", "partial", "pending"]


class ProcurementCase(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    status: CaseStatus = CaseStatus.NEW
    purchase_order: PurchaseOrder
    invoice: Invoice
    delivery: DeliveryRecord


class Difference(BaseModel):
    code: str
    label: str
    severity: Severity
    expected: str
    actual: str
    delta: str | None = None


class PolicyCitation(BaseModel):
    id: str
    title: str
    section: str
    excerpt: str


class ToolTrace(BaseModel):
    tool: str
    purpose: str
    status: Literal["success", "blocked", "failed"]
    duration_ms: int
    output_summary: str


class AnalysisResult(BaseModel):
    id: str
    case_id: str
    created_at: datetime
    risk_score: int = Field(ge=0, le=100)
    recommendation: Literal["approve", "hold", "escalate", "block"]
    confidence: float = Field(ge=0, le=1)
    executive_summary: str
    rationale: list[str]
    differences: list[Difference]
    citations: list[PolicyCitation]
    trace: list[ToolTrace]
    provider: Literal["nebius", "rules"]
    model: str
    prompt_version: str = "procurement-analysis-v1"


class AuditEvent(BaseModel):
    id: int
    case_id: str
    event_type: str
    actor: str
    created_at: datetime
    payload: dict[str, Any]


class CaseSummary(BaseModel):
    id: str
    title: str
    supplier_name: str
    invoice_id: str
    amount: float
    currency: str
    status: CaseStatus
    risk_score: int
    issue_count: int
    highest_severity: Severity | None
    updated_at: datetime


class CaseDetail(ProcurementCase):
    preview_differences: list[Difference]
    latest_analysis: AnalysisResult | None = None
    audit: list[AuditEvent] = []


class DecisionRequest(BaseModel):
    decision: Literal["approve", "reject", "escalate"]
    comment: str = Field(min_length=3, max_length=500)

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError(
                "Decision comment must contain at least three non-whitespace characters"
            )
        return normalized


class DecisionResponse(BaseModel):
    case_id: str
    status: CaseStatus
    actor: str
    comment: str
    decided_at: datetime


class RecentRun(BaseModel):
    analysis_id: str
    case_id: str
    created_at: datetime
    risk_score: int
    recommendation: str
    provider: str


class OperationsSummary(BaseModel):
    total_cases: int
    open_cases: int
    high_risk_cases: int
    analyzed_cases: int
    decisions_recorded: int
    average_risk_score: float
    approval_rate: float
    nebius_configured: bool
    model: str
    recent_runs: list[RecentRun]


class EvaluationResult(BaseModel):
    total: int
    passed: int
    pass_rate: float
    failures: list[dict[str, str]]
