from datetime import date

from .fixtures import POLICIES
from .models import Difference, PolicyCitation, ProcurementCase, Severity, ToolTrace

SEVERITY_WEIGHT = {
    Severity.LOW: 4,
    Severity.MEDIUM: 16,
    Severity.HIGH: 30,
    Severity.CRITICAL: 55,
}


def compare_invoice(case: ProcurementCase) -> tuple[list[Difference], ToolTrace]:
    po = case.purchase_order
    invoice = case.invoice
    differences: list[Difference] = []

    price_delta = invoice.unit_price - po.unit_price
    price_delta_pct = price_delta / po.unit_price
    total_delta = price_delta * invoice.quantity
    if abs(price_delta_pct) > 0.02 or abs(total_delta) > 250:
        severity = Severity.HIGH if abs(price_delta_pct) >= 0.05 else Severity.MEDIUM
        differences.append(
            Difference(
                code="PRICE_VARIANCE",
                label="Unit-price variance",
                severity=severity,
                expected=f"{po.unit_price:.2f} {po.currency}",
                actual=f"{invoice.unit_price:.2f} {invoice.currency}",
                delta=f"{price_delta_pct:+.1%} / {total_delta:+,.2f} {po.currency}",
            )
        )

    if invoice.quantity > po.quantity:
        differences.append(
            Difference(
                code="QUANTITY_OVER_PO",
                label="Invoice exceeds ordered quantity",
                severity=Severity.HIGH,
                expected=str(po.quantity),
                actual=str(invoice.quantity),
                delta=f"+{invoice.quantity - po.quantity} units",
            )
        )

    if invoice.quantity > case.delivery.quantity_received:
        differences.append(
            Difference(
                code="QUANTITY_OVER_RECEIPT",
                label="Invoice exceeds received quantity",
                severity=Severity.MEDIUM,
                expected=str(case.delivery.quantity_received),
                actual=str(invoice.quantity),
                delta=f"+{invoice.quantity - case.delivery.quantity_received} units",
            )
        )

    if invoice.currency != po.currency:
        differences.append(
            Difference(
                code="CURRENCY_MISMATCH",
                label="Currency mismatch",
                severity=Severity.CRITICAL,
                expected=po.currency,
                actual=invoice.currency,
            )
        )

    trace = ToolTrace(
        tool="compare_invoice_to_order",
        purpose="Validate price, quantity and currency against the approved order",
        status="success",
        duration_ms=4,
        output_summary=f"{len(differences)} invoice/order exception(s) found",
    )
    return differences, trace


def verify_supplier(case: ProcurementCase) -> tuple[list[Difference], ToolTrace]:
    po = case.purchase_order
    invoice = case.invoice
    differences: list[Difference] = []
    if invoice.bank_account.replace(" ", "") != po.approved_bank_account.replace(" ", ""):
        differences.append(
            Difference(
                code="BANK_ACCOUNT_CHANGED",
                label="Unverified payment account",
                severity=Severity.CRITICAL,
                expected=po.approved_bank_account,
                actual=invoice.bank_account,
                delta="Manual verification required",
            )
        )
    return differences, ToolTrace(
        tool="verify_supplier_master_data",
        purpose="Compare payment details with approved supplier master data",
        status="blocked" if differences else "success",
        duration_ms=3,
        output_summary=(
            "Payment blocked pending independent verification"
            if differences
            else "Supplier payment details match"
        ),
    )


def check_delivery(case: ProcurementCase) -> tuple[list[Difference], ToolTrace]:
    po = case.purchase_order
    delivery = case.delivery
    differences: list[Difference] = []
    if delivery.received_date:
        delay = (delivery.received_date - po.expected_delivery_date).days
        if delay > 7:
            differences.append(
                Difference(
                    code="DELIVERY_LATE",
                    label="Delivery exceeded tolerance",
                    severity=Severity.MEDIUM,
                    expected=po.expected_delivery_date.isoformat(),
                    actual=delivery.received_date.isoformat(),
                    delta=f"+{delay} days",
                )
            )
    elif date.today() > po.expected_delivery_date:
        delay = (date.today() - po.expected_delivery_date).days
        if delay > 7:
            differences.append(
                Difference(
                    code="DELIVERY_LATE",
                    label="Delivery overdue",
                    severity=Severity.MEDIUM,
                    expected=po.expected_delivery_date.isoformat(),
                    actual="Not received",
                    delta=f"+{delay} days",
                )
            )

    return differences, ToolTrace(
        tool="check_goods_receipt",
        purpose="Validate received quantity and delivery timing",
        status="success",
        duration_ms=2,
        output_summary=(
            f"{delivery.quantity_received}/{po.quantity} units received; "
            f"{len(differences)} timing exception(s)"
        ),
    )


def retrieve_policies(differences: list[Difference]) -> tuple[list[PolicyCitation], ToolTrace]:
    codes = [difference.code for difference in differences] or ["CLEAN_MATCH"]
    citations: list[PolicyCitation] = []
    for code in codes:
        policy = POLICIES.get(code)
        if policy and policy["id"] not in {citation.id for citation in citations}:
            citations.append(PolicyCitation(**policy))
    return citations, ToolTrace(
        tool="retrieve_procurement_policy",
        purpose="Ground the recommendation in approved procurement controls",
        status="success",
        duration_ms=8,
        output_summary=f"Retrieved {len(citations)} policy section(s)",
    )


def risk_score(differences: list[Difference]) -> int:
    return min(99, sum(SEVERITY_WEIGHT[item.severity] for item in differences))


def recommendation(differences: list[Difference]) -> str:
    severities = {item.severity for item in differences}
    if Severity.CRITICAL in severities:
        return "block"
    if Severity.HIGH in severities:
        return "escalate"
    if Severity.MEDIUM in severities:
        return "hold"
    return "approve"
