from datetime import UTC, date, datetime

from .models import DeliveryRecord, Invoice, ProcurementCase, PurchaseOrder


def _case(
    case_id: str,
    title: str,
    supplier_id: str,
    supplier_name: str,
    category: str,
    po_quantity: int,
    invoice_quantity: int,
    received_quantity: int,
    po_price: float,
    invoice_price: float,
    approved_bank: str,
    invoice_bank: str,
    expected_date: date,
    received_date: date | None,
    delivery_status: str,
) -> ProcurementCase:
    timestamp = datetime(2026, 7, 15, 9, 0, tzinfo=UTC)
    return ProcurementCase(
        id=case_id,
        title=title,
        created_at=timestamp,
        updated_at=timestamp,
        purchase_order=PurchaseOrder(
            id=case_id,
            supplier_id=supplier_id,
            supplier_name=supplier_name,
            category=category,
            quantity=po_quantity,
            unit_price=po_price,
            expected_delivery_date=expected_date,
            approved_bank_account=approved_bank,
        ),
        invoice=Invoice(
            id=f"INV-{case_id.split('-')[1]}",
            po_id=case_id,
            quantity=invoice_quantity,
            unit_price=invoice_price,
            invoice_date=date(2026, 7, 14),
            bank_account=invoice_bank,
        ),
        delivery=DeliveryRecord(
            quantity_received=received_quantity,
            received_date=received_date,
            status=delivery_status,
        ),
    )


def seed_cases() -> list[ProcurementCase]:
    return [
        _case(
            "PO-1042",
            "Unit-price variance on precision bearings",
            "SUP-014",
            "Alpine Motion GmbH",
            "Mechanical components",
            100,
            100,
            100,
            108.0,
            124.0,
            "AT61 1904 3002 3457 3201",
            "AT61 1904 3002 3457 3201",
            date(2026, 7, 10),
            date(2026, 7, 10),
            "received",
        ),
        _case(
            "PO-1077",
            "Invoice quantity exceeds goods receipt",
            "SUP-022",
            "Danube Controls AG",
            "Control electronics",
            50,
            50,
            48,
            286.0,
            286.0,
            "AT10 2011 1000 0004 9902",
            "AT10 2011 1000 0004 9902",
            date(2026, 7, 8),
            date(2026, 7, 9),
            "received",
        ),
        _case(
            "PO-1091",
            "Clean three-way match",
            "SUP-031",
            "Vienna Industrial Textiles",
            "Protective materials",
            240,
            240,
            240,
            19.5,
            19.5,
            "AT18 1400 0001 2345 6701",
            "AT18 1400 0001 2345 6701",
            date(2026, 7, 11),
            date(2026, 7, 11),
            "received",
        ),
        _case(
            "PO-1114",
            "Unverified supplier bank-account change",
            "SUP-008",
            "NordWerk Metals GmbH",
            "Raw materials",
            80,
            80,
            80,
            242.0,
            242.0,
            "DE18 5001 0517 5407 3249 31",
            "DE55 5001 0517 9910 2400 02",
            date(2026, 7, 12),
            date(2026, 7, 12),
            "received",
        ),
        _case(
            "PO-1138",
            "Partial delivery with full invoice",
            "SUP-043",
            "Brno Sensor Systems s.r.o.",
            "Sensors",
            120,
            120,
            72,
            67.0,
            67.0,
            "CZ65 0800 0000 1920 0014 5399",
            "CZ65 0800 0000 1920 0014 5399",
            date(2026, 7, 9),
            date(2026, 7, 15),
            "partial",
        ),
        _case(
            "PO-1150",
            "Late delivery requiring buyer review",
            "SUP-057",
            "Adriatic Packaging d.o.o.",
            "Packaging",
            400,
            400,
            400,
            8.4,
            8.4,
            "SI56 1910 0000 0123 438",
            "SI56 1910 0000 0123 438",
            date(2026, 7, 1),
            date(2026, 7, 13),
            "received",
        ),
    ]


POLICIES = {
    "PRICE_VARIANCE": {
        "id": "PROC-4.2",
        "title": "Invoice price tolerance",
        "section": "4.2 Price controls",
        "excerpt": (
            "Price variance up to 2% and EUR 250 may be approved automatically. "
            "Larger variances require category-manager review."
        ),
    },
    "QUANTITY_OVER_PO": {
        "id": "PROC-5.1",
        "title": "Ordered quantity control",
        "section": "5.1 Quantity validation",
        "excerpt": (
            "An invoice must not exceed the approved purchase-order quantity without "
            "an amended order."
        ),
    },
    "QUANTITY_OVER_RECEIPT": {
        "id": "PROC-5.3",
        "title": "Three-way matching",
        "section": "5.3 Goods receipt",
        "excerpt": (
            "Payment is limited to the quantity recorded as received. Partial delivery "
            "requires invoice hold or partial settlement."
        ),
    },
    "BANK_ACCOUNT_CHANGED": {
        "id": "SEC-2.4",
        "title": "Supplier master-data protection",
        "section": "2.4 Payment-detail changes",
        "excerpt": (
            "A changed beneficiary account must be independently verified with the "
            "approved supplier contact before payment."
        ),
    },
    "DELIVERY_LATE": {
        "id": "PROC-6.2",
        "title": "Delivery exception handling",
        "section": "6.2 Delays",
        "excerpt": (
            "Delivery delays above seven calendar days require buyer review and "
            "documented supplier follow-up."
        ),
    },
    "CLEAN_MATCH": {
        "id": "PROC-3.1",
        "title": "Straight-through approval",
        "section": "3.1 Low-risk invoices",
        "excerpt": (
            "Invoices with matching order, receipt, currency and supplier payment "
            "details may proceed to approval."
        ),
    },
}


EXPECTED_RECOMMENDATIONS = {
    "PO-1042": "escalate",
    "PO-1077": "hold",
    "PO-1091": "approve",
    "PO-1114": "block",
    "PO-1138": "hold",
    "PO-1150": "hold",
}
