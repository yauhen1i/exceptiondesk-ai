import json
import logging
from dataclasses import dataclass
from typing import Any

from openai import OpenAI

from .config import Settings
from .models import Difference, PolicyCitation, ProcurementCase

logger = logging.getLogger(__name__)


@dataclass
class Narrative:
    executive_summary: str
    rationale: list[str]
    provider: str
    model: str


class NarrativeGenerator:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client = None
        if settings.nebius_api_key:
            self._client = OpenAI(
                base_url=settings.nebius_base_url,
                api_key=settings.nebius_api_key,
                timeout=20,
                max_retries=1,
            )

    @property
    def configured(self) -> bool:
        return self._client is not None

    def generate(
        self,
        case: ProcurementCase,
        differences: list[Difference],
        citations: list[PolicyCitation],
        governed_recommendation: str,
    ) -> Narrative:
        fallback = self._fallback(case, differences, citations, governed_recommendation)
        if not self._client:
            return fallback

        payload: dict[str, Any] = {
            "case": {
                "id": case.id,
                "supplier": case.purchase_order.supplier_name,
                "invoice": case.invoice.id,
                "ordered_total": case.purchase_order.quantity * case.purchase_order.unit_price,
                "invoiced_total": case.invoice.quantity * case.invoice.unit_price,
                "currency": case.invoice.currency,
            },
            "exceptions": [item.model_dump(mode="json") for item in differences],
            "policy_citations": [item.model_dump(mode="json") for item in citations],
            "governed_recommendation": governed_recommendation,
        }
        system_prompt = (
            "You are an enterprise procurement exception analyst. The deterministic controls have "
            "already made the governed recommendation; you must not change it. Explain the result "
            "concisely, use only facts in the supplied JSON, and never invent a policy. "
            "Return strict "
            "JSON with keys executive_summary (string) and rationale (array of 2-4 strings)."
        )
        try:
            response = self._client.chat.completions.create(
                model=self.settings.nebius_model,
                temperature=0.2,
                max_tokens=500,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(payload)},
                ],
            )
            content = response.choices[0].message.content or "{}"
            parsed = json.loads(content)
            summary = str(parsed.get("executive_summary", "")).strip()
            rationale = [
                str(item).strip() for item in parsed.get("rationale", []) if str(item).strip()
            ]
            if not summary or not rationale:
                raise ValueError("Nebius response did not contain the required fields")
            return Narrative(
                executive_summary=summary[:700],
                rationale=rationale[:4],
                provider="nebius",
                model=self.settings.nebius_model,
            )
        except Exception as exc:  # fail closed to deterministic explanation
            logger.warning("Nebius narrative generation failed; using rules fallback: %s", exc)
            return fallback

    def _fallback(
        self,
        case: ProcurementCase,
        differences: list[Difference],
        citations: list[PolicyCitation],
        governed_recommendation: str,
    ) -> Narrative:
        if differences:
            issue_labels = ", ".join(item.label.lower() for item in differences)
            summary = (
                f"{case.invoice.id} requires {governed_recommendation} because the controlled "
                f"three-way match identified {issue_labels}. No ERP write action has been executed."
            )
            rationale = [
                f"{item.label}: expected {item.expected}; observed {item.actual}."
                for item in differences[:3]
            ]
        else:
            summary = (
                f"{case.invoice.id} matches the purchase order, goods receipt, currency and "
                "approved supplier payment details. It is ready for human approval."
            )
            rationale = [
                "Ordered, invoiced and received quantities match.",
                "No price, currency or supplier-master exception was detected.",
            ]
        if citations:
            rationale.append(f"Control basis: {', '.join(item.id for item in citations)}.")
        return Narrative(
            executive_summary=summary,
            rationale=rationale,
            provider="rules",
            model="deterministic-controls-v1",
        )
